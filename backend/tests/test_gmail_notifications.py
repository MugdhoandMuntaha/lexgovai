"""Comprehensive unit and integration tests for Gmail-only notification integration."""

from __future__ import annotations

import smtplib
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.alerts.channels.email import EmailChannelAdapter, GmailSmtpProvider, sanitize_smtp_error
from app.alerts.events import AlertEvent, AlertSeverity, render_event_template
from app.alerts.router import AlertRouter
from app.alerts.verification import VerificationService
from app.db import Database
from tests.conftest import mint_test_jwt


class _BusinessDayClock:
    """Deterministic Tuesday 12:00 BST clock (outside BD quiet hours/weekends/holidays)."""

    def now(self) -> datetime:
        return datetime(2026, 12, 22, 6, 0, 0, tzinfo=timezone.utc)

    def today_dhaka(self) -> str:
        return "2026-12-22"


@pytest.fixture
def notif_db(tmp_path: Path) -> Database:
    db = Database(tmp_path / "test_gmail.db")
    yield db
    db.close()


# ---------------------------------------------------------------------------
# 1. Unconfigured Gmail SMTP must NEVER fake mock success
# ---------------------------------------------------------------------------

def test_unconfigured_gmail_returns_not_configured(monkeypatch: pytest.MonkeyPatch):
    for key in ("GMAIL_SMTP_USER", "GMAIL_APP_PASSWORD", "SMTP_USER", "SMTP_PASSWORD", "RESEND_API_KEY", "EMAIL_PROVIDER"):
        monkeypatch.delenv(key, raising=False)

    adapter = EmailChannelAdapter()
    status = adapter.get_status(probe=False)
    assert status["status"] == "not_configured"
    assert status["provider"] == "gmail_smtp"

    res = adapter.send(
        alert_id="a_unconf",
        recipient_address="user@company.com.bd",
        subject="Test",
        body="Body",
    )
    assert res["status"] == "not_configured"
    assert res["status"] != "delivered"
    assert res["status"] != "sent"


# ---------------------------------------------------------------------------
# 2. Gmail SMTP acceptance returns smtp_accepted (NEVER delivered)
# ---------------------------------------------------------------------------

def test_gmail_smtp_send_strips_spaces_and_returns_smtp_accepted():
    provider = GmailSmtpProvider(
        smtp_user="alerts@lexgov.example",
        app_password="abcd efgh ijkl mnop",
        smtp_host="smtp.gmail.com",
        smtp_port=587,
        from_name="LexGOV AI Compliance",
    )

    mock_smtp = MagicMock()
    mock_smtp.__enter__.return_value = mock_smtp
    mock_smtp.sendmail.return_value = {}

    with patch("smtplib.SMTP", return_value=mock_smtp) as smtp_cls:
        res = provider.send(
            to_email="owner@factory.com.bd",
            subject="Critical Compliance Alert",
            text_body="Plain summary",
            html_body="<p>HTML summary</p>",
        )

    smtp_cls.assert_called_once()
    mock_smtp.starttls.assert_called_once()
    mock_smtp.login.assert_called_once_with("alerts@lexgov.example", "abcdefghijklmnop")
    mock_smtp.sendmail.assert_called_once()
    assert res["status"] == "smtp_accepted"
    assert res["status"] != "delivered"
    assert res["provider"] == "gmail_smtp"
    assert res["provider_message_id"]
    assert res["retryable"] is False


# ---------------------------------------------------------------------------
# 3. Email Template contains company name, severity, summary, action, link
# ---------------------------------------------------------------------------

def test_email_template_contains_required_compliance_fields(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("APP_BASE_URL", "https://app.lexgov.example")
    rendered = render_event_template(
        event_type="high_risk_finding",
        channel="email",
        locale="en",
        payload={
            "company_name": "Dhaka Knitwear Ltd.",
            "severity": "critical",
            "finding_title": "Missing fire exit drill records",
            "summary": "No verified fire drill register found for Q3.",
            "action_required": "Schedule a drill and upload the signed register.",
            "link": "/alerts",
        },
    )
    assert "Dhaka Knitwear Ltd." in rendered["body"]
    assert "CRITICAL" in rendered["body"]
    assert "No verified fire drill register found for Q3." in rendered["body"]
    assert "Schedule a drill and upload the signed register." in rendered["body"]
    assert "https://app.lexgov.example/alerts" in rendered["body"]

    assert "Dhaka Knitwear Ltd." in rendered["html_body"]
    assert "CRITICAL" in rendered["html_body"]
    assert "https://app.lexgov.example/alerts" in rendered["html_body"]


# ---------------------------------------------------------------------------
# 4. Recipient email verification gate + Gmail-only skips SMS/WhatsApp
# ---------------------------------------------------------------------------

def test_recipient_email_verification_gate_and_gmail_only_channels(notif_db: Database):
    ws = notif_db.create_workspace("Apex Textile Ltd.")
    user = notif_db.create_user("compliance@apex.com.bd", "hash", "salt", "Compliance Lead")
    notif_db.create_membership(user["id"], ws["id"], "admin")

    mock_email = EmailChannelAdapter(use_mock=True)
    router = AlertRouter(
        db=notif_db,
        clock=_BusinessDayClock(),
        channels={"in_app": AlertRouter(notif_db).channels["in_app"], "email": mock_email},
    )

    # Before verification: email MUST NOT be selected even for CRITICAL alerts; SMS/WA skipped
    channels_before = router.select_channels_for_user(
        ws["id"], user["id"], "high_risk_finding", AlertSeverity.CRITICAL
    )
    assert "email" not in channels_before
    assert "sms" not in channels_before
    assert "whatsapp" not in channels_before
    assert "in_app" in channels_before

    # Request and confirm verification code
    vsvc = VerificationService(notif_db)
    req_res = vsvc.request_email_verification(
        user["id"], "compliance@apex.com.bd", email_adapter=mock_email, workspace_id=ws["id"]
    )
    assert req_res["status"] in ("smtp_accepted", "sent")
    dev_code = req_res["dev_code"]

    assert not vsvc.verify_email_code(user["id"], "compliance@apex.com.bd", "000000", workspace_id=ws["id"])
    assert vsvc.verify_email_code(user["id"], "compliance@apex.com.bd", dev_code, workspace_id=ws["id"])

    # After verification: email IS selected, SMS/WA still excluded
    channels_after = router.select_channels_for_user(
        ws["id"], user["id"], "high_risk_finding", AlertSeverity.CRITICAL
    )
    assert "email" in channels_after
    assert "in_app" in channels_after
    assert "sms" not in channels_after
    assert "whatsapp" not in channels_after

    # Dispatch critical alert
    mock_email.sent_messages.clear()
    alerts = router.dispatch_event(
        workspace_id=ws["id"],
        event_type="high_risk_finding",
        entity_type="finding",
        entity_id="f_live_1",
        payload={"finding_title": "Unverified Statutory Clause", "summary": "Needs legal review."},
        severity=AlertSeverity.CRITICAL,
        version_hash="v1",
    )
    assert len(alerts) == 1
    assert len(mock_email.sent_messages) == 1
    assert "Apex Textile Ltd." in mock_email.sent_messages[0]["body"]

    deliveries = notif_db.get_alert_deliveries(alerts[0]["id"])
    email_del = next(d for d in deliveries if d["channel"] == "email")
    assert email_del["status"] in ("smtp_accepted", "sent")

    # Stats must keep sent/smtp_accepted separate from delivered
    stats = notif_db.get_delivery_stats(ws["id"])
    assert (stats["email"]["smtp_accepted"] + stats["email"]["sent"]) == 1
    assert stats["email"]["delivered"] == 0


# ---------------------------------------------------------------------------
# 5. Deduplication & Retry on Transient SMTP Failures
# ---------------------------------------------------------------------------

def test_duplicate_events_do_not_send_duplicate_emails(notif_db: Database):
    ws = notif_db.create_workspace("Delta Foods Ltd.")
    user = notif_db.create_user("ops@delta.com.bd", "h", "s", "Ops Owner")
    notif_db.create_membership(user["id"], ws["id"], "admin")
    notif_db.set_user_channel(user["id"], "email", "ops@delta.com.bd")
    notif_db.verify_user_channel(user["id"], "email")

    mock_email = EmailChannelAdapter(use_mock=True)
    router = AlertRouter(
        db=notif_db,
        clock=_BusinessDayClock(),
        channels={"in_app": AlertRouter(notif_db).channels["in_app"], "email": mock_email},
    )

    ev = AlertEvent(
        workspace_id=ws["id"],
        event_type="regulation_change_detected",
        severity=AlertSeverity.HIGH,
        entity_type="regulation",
        entity_id="reg_100",
        version_hash="sha256_abc",
        payload={"law_title": "Bangladesh Labour Act, 2006", "summary": "Updated circular."},
    )

    first = router.route_event(ev)
    second = router.route_event(ev)
    assert len(first) == 1
    assert len(second) == 0
    assert len(mock_email.sent_messages) == 1

    # Even direct re-delivery of the same alert_id must skip duplicate email send
    router.deliver_alert(first[0]["id"], attempt=2)
    assert len(mock_email.sent_messages) == 1


def test_transient_smtp_failure_enqueues_retry_and_logs_audit(notif_db: Database):
    ws = notif_db.create_workspace("Beta Steel Ltd.")
    user = notif_db.create_user("hr@beta.com.bd", "h", "s", "HR Officer")
    notif_db.create_membership(user["id"], ws["id"], "admin")
    notif_db.set_user_channel(user["id"], "email", "hr@beta.com.bd")
    notif_db.verify_user_channel(user["id"], "email")

    failing_provider = GmailSmtpProvider(
        smtp_user="sender@lexgov.example",
        app_password="secret app pass word",
    )
    failing_adapter = EmailChannelAdapter(provider=failing_provider)
    router = AlertRouter(
        db=notif_db,
        clock=_BusinessDayClock(),
        channels={"in_app": AlertRouter(notif_db).channels["in_app"], "email": failing_adapter},
    )

    with patch("smtplib.SMTP", side_effect=smtplib.SMTPServerDisconnected("Connection reset secretapppassword")):
        alerts = router.dispatch_event(
            workspace_id=ws["id"],
            event_type="regulation_change_detected",
            entity_type="regulation",
            entity_id="reg_retry",
            payload={"law_title": "Income Tax Act 2023", "summary": "Amendment detected."},
            severity=AlertSeverity.HIGH,
            version_hash="v_retry",
        )

    assert len(alerts) == 1
    alert_id = alerts[0]["id"]
    deliveries = notif_db.get_alert_deliveries(alert_id)
    email_del = next(d for d in deliveries if d["channel"] == "email")
    assert email_del["status"] == "failed"
    assert "secretapppassword" not in (email_del["error_code"] or "")
    assert "secret app pass word" not in (email_del["error_code"] or "")

    # Retry job must be queued
    retry_job = notif_db._fetchone(
        "SELECT * FROM jobs WHERE type = 'alert.deliver' AND idempotency_key = ?",
        (f"alert_retry:{alert_id}:email:2",),
    )
    assert retry_job is not None

    # Audit log must exist and never contain secrets
    logs = notif_db.list_legal_audit_logs(entity_type="alert", entity_id=alert_id)
    assert any(l["event_type"] == "email_delivery_failed" for l in logs)
    assert all("secretapppassword" not in str(l) for l in logs)


# ---------------------------------------------------------------------------
# 6. Rate limiting
# ---------------------------------------------------------------------------

def test_email_rate_limit_blocks_excess_deliveries(notif_db: Database, monkeypatch: pytest.MonkeyPatch):
    import app.alerts.router as router_mod

    monkeypatch.setattr(router_mod, "EMAIL_RATE_LIMIT_PER_RECIPIENT_HOUR", 2)

    ws = notif_db.create_workspace("Gamma Pharma Ltd.")
    user = notif_db.create_user("qa@gamma.com.bd", "h", "s", "QA Lead")
    notif_db.create_membership(user["id"], ws["id"], "admin")
    notif_db.set_user_channel(user["id"], "email", "qa@gamma.com.bd")
    notif_db.verify_user_channel(user["id"], "email")

    mock_email = EmailChannelAdapter(use_mock=True)
    router = AlertRouter(
        db=notif_db,
        clock=_BusinessDayClock(),
        channels={"in_app": AlertRouter(notif_db).channels["in_app"], "email": mock_email},
    )

    for i in range(3):
        router.dispatch_event(
            workspace_id=ws["id"],
            event_type="regulation_change_detected",
            entity_type="regulation",
            entity_id=f"reg_rl_{i}",
            payload={"law_title": f"Law {i}", "summary": "Test"},
            severity=AlertSeverity.HIGH,
            version_hash=f"v{i}",
        )

    assert len(mock_email.sent_messages) == 2
    stats = notif_db.get_delivery_stats(ws["id"])
    assert (stats["email"]["smtp_accepted"] + stats["email"]["sent"]) == 2
    assert stats["email"]["rate_limited"] == 1


# ---------------------------------------------------------------------------
# 7. Secret redaction & API endpoints
# ---------------------------------------------------------------------------

def test_sanitize_smtp_error_redacts_secrets():
    raw = "Auth failed for user alerts@lexgov.example with pass abcd efgh ijkl mnop / abcdefghijklmnop"
    cleaned = sanitize_smtp_error(raw, ("abcdefghijklmnop", "alerts@lexgov.example"))
    assert "abcdefghijklmnop" not in cleaned
    assert "abcd efgh ijkl mnop" not in cleaned
    assert "alerts@lexgov.example" not in cleaned
    assert "[REDACTED]" in cleaned


def test_api_email_status_never_leaks_password_and_marks_sms_wa_coming_soon(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.setenv("EMAIL_PROVIDER", "gmail_smtp")
    secret = "zxcv bnmq wert yuiu"
    monkeypatch.setenv("GMAIL_SMTP_USER", "lexgov.bot@gmail.com")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", secret)

    db = client.app.state.services.db
    ws = db.create_workspace("API Status WS")
    user = db.create_user("admin_status@example.com", "h", "s", "Admin Status")
    db.create_membership(user["id"], ws["id"], "admin")
    jwt = mint_test_jwt(sub=user["id"], email="admin_status@example.com")

    res = client.get(
        "/api/alerts/email/status",
        headers={"Authorization": f"Bearer {jwt}"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "configured"
    assert body["channels_availability"]["sms"] == "coming_soon"
    assert body["channels_availability"]["whatsapp"] == "coming_soon"
    assert secret not in res.text
    assert secret.replace(" ", "") not in res.text

    ch_res = client.get(
        "/api/alerts/channels",
        headers={"Authorization": f"Bearer {jwt}"},
    )
    assert ch_res.status_code == 200
    ch_body = ch_res.json()
    assert ch_body["email"]["verified"] is False
    assert ch_body["sms"]["status"] == "coming_soon"
    assert ch_body["whatsapp"]["status"] == "coming_soon"
    assert secret not in ch_res.text

    # Unverified recipient must be blocked from sending test email
    test_res = client.post(
        "/api/alerts/email/test",
        headers={"Authorization": f"Bearer {jwt}"},
        json={"recipient_email": "admin_status@example.com"},
    )
    assert test_res.status_code == 400
    assert "verified" in test_res.json()["detail"].lower()

    # SMS / WhatsApp test-send returns coming_soon
    sms_res = client.post(
        "/api/alerts/test-send",
        headers={"Authorization": f"Bearer {jwt}"},
        json={
            "channel": "sms",
            "recipient_address": "+8801712345678",
            "subject": "Test",
            "body": "Test",
        },
    )
    assert sms_res.status_code == 200
    assert sms_res.json()["result"]["status"] == "coming_soon"
