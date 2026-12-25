"""Comprehensive integration tests for Resend Email & Regulatory-to-SOP-to-Email Automation."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.alerts.channels.email import (
    EmailChannelAdapter,
    ResendEmailProvider,
    sanitize_email_error,
    sanitize_header_value,
)
from app.alerts.intelligence_email import (
    build_regulatory_email_brief,
    classify_notification_eligibility,
    dispatch_regulatory_intelligence_alert,
    render_regulatory_intelligence_email,
)
from app.alerts.verification import VerificationService
from app.db import Database
from tests.conftest import mint_test_jwt


@pytest.fixture
def resend_db(tmp_path: Path) -> Database:
    db = Database(tmp_path / "test_resend.db")
    yield db
    db.close()


def _mock_httpx_response(status_code: int, json_body: dict) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.content = b"{}"
    resp.text = str(json_body)
    resp.json.return_value = json_body
    return resp


# ---------------------------------------------------------------------------
# 1. Resend API Auth, Domain Verification, Error Handling & Redaction
# ---------------------------------------------------------------------------

def test_resend_auth_success_and_sandbox_domain():
    provider = ResendEmailProvider(
        api_key="re_test_secret_1234567890",
        from_email="LexGOV AI <onboarding@resend.dev>",
    )
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.get.return_value = _mock_httpx_response(200, {"object": "list", "data": []})

    with patch("httpx.Client", return_value=mock_client):
        st = provider.verify_connection()

    assert st["status"] == "configured"
    assert st["api_authenticated"] is True
    assert st["domain_verified"] is False
    assert st["domain_status"] == "sandbox_only"
    assert "re_test_secret_1234567890" not in str(st)


def test_resend_invalid_api_key_returns_clear_error():
    provider = ResendEmailProvider(
        api_key="re_invalid_key_99999999",
        from_email="LexGOV AI <alerts@verified.example>",
    )
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.get.return_value = _mock_httpx_response(401, {"message": "API key is invalid"})

    with patch("httpx.Client", return_value=mock_client):
        st = provider.verify_connection()

    assert st["status"] == "connection_error"
    assert st["api_authenticated"] is False
    assert "authentication failed" in st["error"].lower()
    assert "re_invalid_key_99999999" not in str(st)


def test_resend_unverified_domain_send_returns_domain_error():
    provider = ResendEmailProvider(
        api_key="re_valid_key_88888888",
        from_email="LexGOV AI <alerts@unverified.com.bd>",
    )
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = _mock_httpx_response(
        403,
        {"name": "validation_error", "message": "The unverified.com.bd domain is not verified."},
    )

    with patch("httpx.Client", return_value=mock_client):
        res = provider.send(
            to_email="owner@company.com.bd",
            subject="Test",
            text_body="Hello",
        )

    assert res["status"] == "failed"
    assert res["error_code"] == "RESEND_DOMAIN_UNVERIFIED"
    assert res["retryable"] is False


def test_resend_send_accepted_returns_sent_not_delivered():
    provider = ResendEmailProvider(
        api_key="re_valid_key_77777777",
        from_email="LexGOV AI <alerts@company.com.bd>",
    )
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = _mock_httpx_response(200, {"id": "re_msg_abc123"})

    with patch("httpx.Client", return_value=mock_client):
        res = provider.send(
            to_email="compliance@company.com.bd",
            subject="Injected\r\nBcc: evil@attacker.com",
            text_body="Summary",
            html_body="<p>Summary</p>",
            idempotency_key="idem_1",
        )

    assert res["status"] == "sent"
    assert res["status"] != "delivered"
    assert res["provider_message_id"] == "re_msg_abc123"
    # Verify CR/LF header injection stripped
    sent_json = mock_client.post.call_args.kwargs["json"]
    assert "\r" not in sent_json["subject"] and "\n" not in sent_json["subject"]


def test_sanitize_email_error_redacts_resend_key():
    raw = "Failed calling API with Bearer re_dummy_fake_test_key_0123456789 on endpoint"
    cleaned = sanitize_email_error(raw)
    assert "re_dummy_fake_test_key_0123456789" not in cleaned
    assert "[REDACTED_RESEND_KEY]" in cleaned
    assert sanitize_header_value("Hello\r\nX-Evil: 1") == "Hello  X-Evil: 1"


# ---------------------------------------------------------------------------
# 2. Honest Alert Classification (Phase 6)
# ---------------------------------------------------------------------------

def test_eligibility_classification_blocks_demo_false_positive_extraction_error():
    assert classify_notification_eligibility(is_sample=True)["eligible"] is False
    assert classify_notification_eligibility(is_sample=True)["classification"] == "DEMO_DATA_BLOCKED"

    fp = classify_notification_eligibility(change_status="FALSE_POSITIVE")
    assert fp["eligible"] is False
    assert fp["classification"] == "FALSE_POSITIVE_SUPPRESSED"

    ex = classify_notification_eligibility(extraction_status="FAILED")
    assert ex["eligible"] is False
    assert ex["classification"] == "EXTRACTION_ERROR_NO_LEGAL_CONCLUSION"

    # Unverified change MUST be labeled preliminary
    unv = classify_notification_eligibility(change_status="POTENTIAL_CHANGE", review_status="EXTRACTED")
    assert unv["eligible"] is True
    assert unv["preliminary"] is True
    assert unv["classification"] == "PRELIMINARY_LEGAL_CHANGE"


# ---------------------------------------------------------------------------
# 3. Full Regulatory -> Company -> SOP -> Email Automation + Isolation
# ---------------------------------------------------------------------------

def _seed_verified_provision(
    db: Database,
    *,
    section: str = "Section 46",
    text: str = "Every female worker shall be entitled to maternity benefit for sixteen weeks.",
) -> dict:
    db._execute(
        "INSERT OR IGNORE INTO gov_connectors (id, name, authority, base_url, access_method, created_at, updated_at) "
        "VALUES ('bdlaws', 'Laws of Bangladesh', 'Ministry of Law', 'https://bdlaws.minlaw.gov.bd/', 'html', datetime('now'), datetime('now'))"
    )
    doc_id = "doc_labour_test"
    db._execute(
        "INSERT OR REPLACE INTO acquired_documents "
        "(id, connector_id, source_url, final_url, local_file_path, downloaded_at, http_status, content_type, file_size, sha256_hash, "
        "document_title, document_number, issuing_authority, language, file_format, latest_version, created_at, updated_at) "
        "VALUES (?, 'bdlaws', 'https://bdlaws.minlaw.gov.bd/act-952.html', 'https://bdlaws.minlaw.gov.bd/act-952.html', "
        "'storage/test.html', datetime('now'), 200, 'text/html', 1200, 'hash_bla_1', "
        "'Bangladesh Labour Act, 2006', 'Act No. XLII of 2006', 'Ministry of Law', 'en', 'html', 1, datetime('now'), datetime('now'))",
        (doc_id,),
    )
    prov_id = "prov_bla_46"
    db._execute(
        "INSERT OR REPLACE INTO extracted_provisions "
        "(id, document_id, document_version, source_url, document_title, document_number, issuing_authority, "
        "section_number, heading, verbatim_text, language, page_number, extraction_method, extraction_confidence, "
        "review_status, verified_by, verified_at, created_at, updated_at) "
        "VALUES (?, ?, 1, 'https://bdlaws.minlaw.gov.bd/act-952.html', 'Bangladesh Labour Act, 2006', 'Act No. XLII of 2006', 'Ministry of Law', "
        "?, 'Right to maternity benefit', ?, 'en', 12, 'html_parser', 0.95, 'VERIFIED', 'legal@lexgov.test', datetime('now'), datetime('now'), datetime('now'))",
        (prov_id, doc_id, section, text),
    )
    return db.get_extracted_provision(prov_id)  # type: ignore[return-value]


def test_regulatory_to_sop_to_email_and_workspace_isolation(resend_db: Database):
    # Workspace A: Bengal Consumer Products Ltd. with SOP + verified recipient
    ws_a = resend_db.create_workspace("Bengal Consumer Products Ltd.")
    u_a = resend_db.create_user("admin@bengal.com.bd", "h", "s", "Admin A")
    resend_db.create_membership(u_a["id"], ws_a["id"], "owner")
    comp_a = resend_db.create_company(
        company_name="Bengal Consumer Products Ltd.",
        industry="FMCG Manufacturing",
        country="Bangladesh",
        description="Consumer products factory in Gazipur",
        workspace_id=ws_a["id"],
    )
    resend_db.create_document(
        company_profile_id=comp_a["id"],
        filename="HR_Maternity_Leave_SOP.txt",
        text="Section 3.2 Maternity Leave Policy\nFemale employees receive 12 weeks maternity leave upon written request to Admin & HR Officer.",
        chunk_count=1,
        doc_id="doc_hr_sop_a",
        workspace_id=ws_a["id"],
    )
    rec_a = resend_db.create_workspace_email_recipient(
        workspace_id=ws_a["id"],
        email="compliance@bengal.com.bd",
        label="Compliance Officer",
        recipient_type="primary",
        categories=["regulatory_updates", "sop_gaps", "critical_findings"],
        created_by=u_a["id"],
    )

    # Workspace B: Rival Textile Ltd. with its own verified recipient
    ws_b = resend_db.create_workspace("Rival Textile Ltd.")
    u_b = resend_db.create_user("admin@rival.com.bd", "h", "s", "Admin B")
    resend_db.create_membership(u_b["id"], ws_b["id"], "owner")
    rec_b = resend_db.create_workspace_email_recipient(
        workspace_id=ws_b["id"],
        email="legal@rival.com.bd",
        label="Rival Legal",
        recipient_type="primary",
        categories=["regulatory_updates", "sop_gaps", "critical_findings"],
        created_by=u_b["id"],
    )
    resend_db.mark_workspace_email_recipient_verified(ws_b["id"], rec_b["id"])

    mock_email = EmailChannelAdapter(use_mock=True)
    vsvc = VerificationService(resend_db)

    # Before verification, rec_a MUST NOT receive alerts
    prov = _seed_verified_provision(resend_db)
    pre_res = dispatch_regulatory_intelligence_alert(
        resend_db,
        ws_a["id"],
        provision_id=prov["id"],
        version_hash="v1",
        email_adapter=mock_email,
    )
    assert pre_res["dispatched"] == 0

    # Verify rec_a via 6-digit OTP
    ver_req = vsvc.request_workspace_recipient_verification(ws_a["id"], rec_a["id"], u_a["id"], email_adapter=mock_email)
    assert ver_req["status"] == "sent"
    assert vsvc.verify_workspace_recipient_code(ws_a["id"], rec_a["id"], ver_req["dev_code"], u_a["id"]) is not None

    # Now dispatch for Workspace A
    mock_email.sent_messages.clear()
    res = dispatch_regulatory_intelligence_alert(
        resend_db,
        ws_a["id"],
        provision_id=prov["id"],
        version_hash="v1",
        email_adapter=mock_email,
    )
    assert res["dispatched"] == 1
    assert len(mock_email.sent_messages) == 1
    sent_msg = mock_email.sent_messages[0]
    assert sent_msg["to"] == "compliance@bengal.com.bd"
    assert "legal@rival.com.bd" not in sent_msg["to"]
    assert "Bengal Consumer Products Ltd." in sent_msg["body"]
    assert "HR_Maternity_Leave_SOP" in sent_msg["body"]
    assert "https://bdlaws.minlaw.gov.bd/act-952.html" in sent_msg["body"]
    assert "A. REGULATORY UPDATE" in sent_msg["body"]
    assert "D. SOP COMPARISON" in sent_msg["body"]
    assert "F. MANAGEMENT DECISION REQUIRED" in sent_msg["body"]

    # Duplicate event suppression
    dup_res = dispatch_regulatory_intelligence_alert(
        resend_db,
        ws_a["id"],
        provision_id=prov["id"],
        version_hash="v1",
        email_adapter=mock_email,
    )
    assert dup_res["dispatched"] == 0
    assert dup_res["skipped"] == 1

    # Verify Workspace B history contains NO Workspace A emails
    hist_a = resend_db.list_email_delivery_history(ws_a["id"])
    hist_b = resend_db.list_email_delivery_history(ws_b["id"])
    assert len(hist_a) == 1
    assert len(hist_b) == 0


def test_api_recipients_crud_webhook_bounce_and_secret_redaction(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    secret_key = "re_super_secret_live_key_abcdef"
    monkeypatch.setenv("EMAIL_PROVIDER", "resend")
    monkeypatch.setenv("RESEND_API_KEY", secret_key)
    monkeypatch.setenv("RESEND_FROM_EMAIL", "LexGOV AI <onboarding@resend.dev>")

    db = client.app.state.services.db
    ws = db.create_workspace("API Resend WS")
    user = db.create_user("owner@resendws.com", "h", "s", "Owner")
    db.create_membership(user["id"], ws["id"], "owner")
    jwt = mint_test_jwt(sub=user["id"], email="owner@resendws.com")
    headers = {"Authorization": f"Bearer {jwt}"}

    # Status never leaks API key
    st_res = client.get("/api/alerts/email/status", headers=headers)
    assert st_res.status_code == 200
    assert st_res.json()["provider"] == "resend"
    assert secret_key not in st_res.text

    # Add -> Edit (resets verification) -> Delete
    add_res = client.post(
        "/api/alerts/recipients",
        headers=headers,
        json={"email": "compliance@resendws.com", "label": "Compliance", "recipient_type": "primary"},
    )
    assert add_res.status_code == 200
    rec_id = add_res.json()["recipient"]["id"]
    assert add_res.json()["recipient"]["verified"] is False

    # Mark verified, then change email -> MUST reset verified to False
    db.mark_workspace_email_recipient_verified(ws["id"], rec_id)
    edit_res = client.put(
        f"/api/alerts/recipients/{rec_id}",
        headers=headers,
        json={"email": "new-compliance@resendws.com"},
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["recipient"]["verified"] is False

    # Simulate Resend bounce webhook updating alert_deliveries
    ev = db.create_alert_event(ws["id"], "test_email", "medium", "test", "t1", payload={})
    alt = db.create_alert(ev["id"], ws["id"], user["id"])
    del_row = db.create_alert_delivery(
        alt["id"], "email", "resend", status="sent", provider_message_id="re_bounce_999"
    )
    wh_res = client.post(
        "/api/webhooks/alerts/resend",
        json={
            "type": "email.bounced",
            "data": {"email_id": "re_bounce_999", "bounce": {"message": "Mailbox does not exist"}},
        },
    )
    assert wh_res.status_code == 200
    assert wh_res.json()["matched"] is True
    updated_del = db._fetchone("SELECT * FROM alert_deliveries WHERE id = ?", (del_row["id"],))
    assert updated_del["status"] == "bounced"

    stats = db.get_delivery_stats(ws["id"])
    assert stats["email"]["bounced"] == 1

    # Delete recipient
    del_res = client.delete(f"/api/alerts/recipients/{rec_id}", headers=headers)
    assert del_res.status_code == 200
