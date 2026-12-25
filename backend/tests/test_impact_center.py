"""Mandatory regression tests for Regulatory Intelligence Card Accuracy & Provenance Validation.

NOTE: Any non-seeded statutory records created inside tests are CONTROLLED TEST FIXTURES
used strictly to verify validation logic — never represented as live government data.
"""

from __future__ import annotations

from pathlib import Path

from app.db import Database
from app.impact_center import (
    UNVERIFIED_REQUIREMENT_MSG,
    build_regulatory_intelligence_item,
    filter_cross_source_text,
    validate_source_relationships,
)


def _make_verified_fixture(db: Database, ws_id: str) -> tuple[dict, dict, dict]:
    """Creates a controlled non-sample, VERIFIED/IN_FORCE fixture for Test 10."""
    company = db.create_company(
        "Padma Foods Ltd.",
        "Food Manufacturing & Packaging",
        "Bangladesh",
        "Dhaka factory with permanent workers.",
        workspace_id=ws_id,
    )
    doc = db.create_document(
        company["id"],
        "Padma_HR_SOP.txt",
        "Section 2.1: Working Hours & Overtime\nAdult workers shall work 8 hours per day and receive overtime approval from Production Manager.\n\n"
        "Section 3.2: Attendance Register\nHR Officer maintains signed daily attendance records and approves overtime logs.",
        2,
        "doc-padma-verified",
        workspace_id=ws_id,
    )
    reg_id = "fixture-verified-labour-hours"
    with db._lock:
        db._conn.execute(
            "INSERT INTO regulations (id, title, sector, country, description, created_at) VALUES (?, ?, ?, ?, ?, datetime('now'))",
            (reg_id, "Fixture Labour Working Hours Statute", "Labour", "Bangladesh", "Controlled fixture for testing verified SOP mapping."),
        )
        db._conn.commit()
    db.create_regulation_version(
        regulation_id=reg_id,
        version_label="v2006-verified-fixture",
        text=(
            "Section 100. Daily hours. No adult worker shall ordinarily be required or allowed to work in an establishment for more than eight hours in any day. "
            "Employers shall maintain daily working hours and overtime registers reviewed by the HR Officer."
        ),
        effective_date="2006-10-11",
        status="published",
        is_sample=False,
    )
    with db._lock:
        db._conn.execute(
            "INSERT INTO regulation_sources (id, regulation_id, name, kind, url, enabled, poll_interval, official_authority, official_domain, "
            "source_fetch_status, extraction_result, document_authenticity_status, legal_status, retrieved_document_title, created_at) "
            "VALUES (?, ?, ?, 'url', ?, 1, 86400, ?, 'bdlaws.minlaw.gov.bd', 'SUCCESS', 'SUCCESS', 'VERIFIED', 'IN_FORCE', ?, datetime('now'))",
            (
                "mon-fixture-labour-verified",
                reg_id,
                "Fixture Bangladesh Labour Act (Section 100)",
                "https://bdlaws.minlaw.gov.bd/act-952.html",
                "Ministry of Law, Justice and Parliamentary Affairs",
                "বাংলাদেশ শ্রম আইন, ২০০৬",
            ),
        )
        db._conn.commit()
    return company, doc, db.get_regulation_source("mon-fixture-labour-verified")  # type: ignore[return-value]


def test_1_nbr_vat_source_with_hypothetical_benchmark(tmp_path: Path):
    """TEST 1: NBR VAT source with is_sample=1 must show DEMO / HYPOTHETICAL & block fake obligations."""
    db = Database(tmp_path / "t1.db")
    ws = db.create_workspace("VAT Demo SME")
    src = db.get_regulation_source("mon-nbr-vat")
    assert src is not None

    item = build_regulatory_intelligence_item(db=db, source=src, workspace_id=ws["id"], company=None, documents=[])
    assert item["is_demo_benchmark"] is True
    cs = item["card_sections"]
    assert cs["A_verified_legal_requirement"]["is_verified"] is False
    assert cs["A_verified_legal_requirement"]["text"] == UNVERIFIED_REQUIREMENT_MSG
    assert "15 days" not in cs["A_verified_legal_requirement"]["text"]
    assert "DEMO / HYPOTHETICAL" in cs["B_plain_language_explanation"]["text"]
    assert cs["F_recommended_corrective_action"]["verification_only"] is True
    assert all(a["action_type"] == "VERIFICATION_ONLY" for a in item["corrective_actions"])
    assert item["exact_legal_text"]["text"] == ""
    db.close()


def test_2_labour_act_no_unrelated_nbr_recommendation(tmp_path: Path):
    """TEST 2: Bangladesh Labour Act card must NEVER contain NBR VAT SRO verification instructions."""
    db = Database(tmp_path / "t2.db")
    ws = db.create_workspace("Labour Clean SME")
    src = db.get_regulation_source("mon-bdlaws-labour")
    assert src is not None

    item = build_regulatory_intelligence_item(db=db, source=src, workspace_id=ws["id"], company=None, documents=[])
    rec_blob = " ".join(
        [item["summary_7q"]["q7_recommended_next_action"]]
        + [v["recommended_action"] + " " + v["missing_evidence"] for v in item["vulnerabilities"]]
        + [a["required_action"] for a in item["corrective_actions"]]
    ).lower()
    assert "nbr.gov.bd" not in rec_blob
    assert "vat sro" not in rec_blob
    assert "mushak" not in rec_blob
    assert "sro number" not in rec_blob
    # Filter helper must explicitly reject injected foreign text
    safe, rejected = filter_cross_source_text("labour", "Confirm active SRO provisions on nbr.gov.bd")
    assert rejected is True
    assert "rejected" in safe.lower()
    db.close()


def test_3_portal_index_without_specific_legal_document(tmp_path: Path):
    """TEST 3: Portal index URL must NEVER be presented as a specific Act, SRO, or Gazette document."""
    db = Database(tmp_path / "t3.db")
    ws = db.create_workspace("Portal Index SME")
    src = db.get_regulation_source("mon-bdlaws-tax")
    assert src is not None

    item = build_regulatory_intelligence_item(db=db, source=src, workspace_id=ws["id"], company=None, documents=[])
    assert item["is_portal_index"] is True
    assert item["document_identity"]["is_portal_index"] is True
    assert item["document_identity"]["specific_legal_document"] is None
    assert any("PORTAL INDEX" in v["finding_classification"] for v in item["vulnerabilities"])
    assert item["card_sections"]["A_verified_legal_requirement"]["is_verified"] is False
    db.close()


def test_4_missing_section_citation_returns_unverified(tmp_path: Path):
    """TEST 4: Missing section/rule/clause citation must trigger unverified message."""
    db = Database(tmp_path / "t4.db")
    ws = db.create_workspace("No Citation SME")
    with db._lock:
        db._conn.execute(
            "INSERT INTO regulations (id, title, sector, country, description, created_at) VALUES ('reg-no-cit', 'Sample Policy Notice', 'General', 'Bangladesh', 'General notice without section.', datetime('now'))"
        )
        db._conn.execute(
            "INSERT INTO regulation_sources (id, regulation_id, name, kind, url, enabled, poll_interval, official_authority, official_domain, "
            "source_fetch_status, extraction_result, document_authenticity_status, legal_status, created_at) "
            "VALUES ('mon-no-cit', 'reg-no-cit', 'General Notice', 'url', 'https://bdlaws.minlaw.gov.bd/notice.html', 1, 86400, 'Ministry of Law', 'bdlaws.minlaw.gov.bd', 'SUCCESS', 'SUCCESS', 'VERIFIED', 'IN_FORCE', datetime('now'))"
        )
        db._conn.commit()
    db.create_regulation_version(
        regulation_id="reg-no-cit",
        version_label="v1",
        text="General obligation applies to establishments without citing any section number or rule.",
        effective_date="2025-01-01",
        status="published",
        is_sample=False,
    )

    src = db.get_regulation_source("mon-no-cit")
    item = build_regulatory_intelligence_item(db=db, source=src, workspace_id=ws["id"], company=None, documents=[])
    sec_a = item["card_sections"]["A_verified_legal_requirement"]
    assert sec_a["is_verified"] is False
    assert sec_a["text"] == UNVERIFIED_REQUIREMENT_MSG
    assert any("Section / rule / clause" in f for f in sec_a["missing_fields"])
    db.close()


def test_5_unverified_maternity_benefit_claim_quarantined(tmp_path: Path):
    """TEST 5: Unverified sample 120-day maternity claim must NEVER appear as a verified statutory requirement."""
    db = Database(tmp_path / "t5.db")
    ws = db.create_workspace("Maternity Check SME")
    src = db.get_regulation_source("mon-bdlaws-labour")
    item = build_regulatory_intelligence_item(db=db, source=src, workspace_id=ws["id"], company=None, documents=[])

    assert item["is_demo_benchmark"] is True
    assert "120" not in item["card_sections"]["A_verified_legal_requirement"]["text"]
    assert "120" not in " ".join(item["explanation"]["C_what_company_must_do"])
    assert item["card_sections"]["A_verified_legal_requirement"]["text"] == UNVERIFIED_REQUIREMENT_MSG
    db.close()


def test_6_unverified_statutory_deadline_never_fabricated(tmp_path: Path):
    """TEST 6: Unverified or sample records must NOT display invented statutory deadlines."""
    db = Database(tmp_path / "t6.db")
    ws = db.create_workspace("Deadline Check SME")
    for sid in ("mon-nbr-vat", "mon-bdlaws-labour", "mon-bdlaws-tax"):
        src = db.get_regulation_source(sid)
        item = build_regulatory_intelligence_item(db=db, source=src, workspace_id=ws["id"], company=None, documents=[])
        assert item["original_source"]["stated_deadlines_unverified"] == []
        for act in item["corrective_actions"]:
            assert act["statutory_deadline"] is None
    db.close()


def test_7_cross_source_obligation_contamination_detected(tmp_path: Path):
    """TEST 7: validate_source_relationships must detect mismatched IDs and cross-source obligations."""
    res = validate_source_relationships(
        source={"id": "mon-bdlaws-labour", "regulation_id": "bangladesh-labor-act-2023", "name": "Bangladesh Labour Act"},
        regulation={"id": "bangladesh-labor-act-2023", "title": "Bangladesh Labour Act", "sector": "Labour"},
        latest_ver={"regulation_id": "nbr-vat-sro-4.2"},
        latest_change={"regulation_id": "income-tax-act-2023"},
        matched_law={"id": "law-vat", "canonical_title_en": "VAT SRO 2025", "canonical_title_bn": ""},
        candidate_texts=["Confirm VAT filing officer designation on nbr.gov.bd"],
    )
    assert res["valid"] is False
    assert "nbr.gov.bd" in res["contaminated_terms"]
    assert len(res["issues"]) >= 4


def test_8_finding_without_supporting_evidence_not_confirmed_gap(tmp_path: Path):
    """TEST 8: Missing SOP / missing evidence must NEVER produce a CONFIRMED GAP."""
    db = Database(tmp_path / "t8.db")
    ws = db.create_workspace("Evidence Gap SME")
    src = db.get_regulation_source("mon-bdlaws-tax")
    item = build_regulatory_intelligence_item(db=db, source=src, workspace_id=ws["id"], company=None, documents=[])

    findings = item["card_sections"]["E_compliance_findings"]["items"]
    assert len(findings) == item["summary_7q"]["q6_vulnerabilities_detected"]
    for f in findings:
        assert f["finding_id"]
        assert f["severity_rationale"]
        assert f["affected_provision"]
        assert f["responsible_role"]
        assert "CONFIRMED GAP" not in f["status"]
    db.close()


def test_9_sample_obligation_cannot_generate_real_corrective_action(tmp_path: Path):
    """TEST 9: is_sample=1 records must ONLY emit VERIFICATION_ONLY actions — never REMEDIATION_DRAFT."""
    db = Database(tmp_path / "t9.db")
    ws = db.create_workspace("Sample Action Guard SME")
    company = db.create_company("Test Co", "Manufacturing", "Bangladesh", "Dhaka", workspace_id=ws["id"])
    doc = db.create_document(company["id"], "HR.txt", "Section 1: Leave\nEmployees follow HR leave rules.", 1, "doc-s9", workspace_id=ws["id"])
    src = db.get_regulation_source("mon-bdlaws-labour")

    item = build_regulatory_intelligence_item(db=db, source=src, workspace_id=ws["id"], company=company, documents=[doc])
    assert item["is_demo_benchmark"] is True
    assert item["sop_mappings"] == []
    assert all(a["action_type"] == "VERIFICATION_ONLY" for a in item["corrective_actions"])
    assert all("NOT A COMPLIANCE ORDER" in a["status"] for a in item["corrective_actions"])
    db.close()


def test_10_verified_legal_provision_mapped_to_related_sop(tmp_path: Path):
    """TEST 10 (controlled fixture): Fully verified provision maps to exact SOP section & populates A–F."""
    db = Database(tmp_path / "t10.db")
    ws = db.create_workspace("Verified Mapping SME")
    company, doc, src = _make_verified_fixture(db, ws["id"])

    item = build_regulatory_intelligence_item(
        db=db,
        source=src,
        workspace_id=ws["id"],
        company=company,
        documents=[doc],
        include_full_text=True,
    )
    cs = item["card_sections"]
    assert item["is_demo_benchmark"] is False
    assert item["relationship_validation"]["valid"] is True
    assert cs["A_verified_legal_requirement"]["is_verified"] is True
    assert "Section 100" in cs["A_verified_legal_requirement"]["section_citation"]
    assert cs["statuses"]["source_verification"] == "VERIFIED"
    assert cs["statuses"]["legal_verification"] == "VERIFIED"
    assert cs["D_related_sops_and_controls"]["count"] >= 1
    assert cs["D_related_sops_and_controls"]["items"][0]["sop_name"] == "Padma_HR_SOP.txt"
    mapped_sections = " ".join(m["sop_section"] for m in cs["D_related_sops_and_controls"]["items"])
    assert "Working Hours" in mapped_sections or "Attendance Register" in mapped_sections
    assert "zero hallucination risk" not in str(item).lower()
    assert "100% legally compliant" not in str(item).lower()
    db.close()


def test_mismatch_blocks_applicability_and_flags_vulnerability(tmp_path: Path):
    db = Database(tmp_path / "t_mis.db")
    ws = db.create_workspace("Mismatch SME")
    src = dict(db.get_regulation_source("mon-bdlaws-labour") or {})
    src["last_error"] = "CRITICAL SOURCE-DOCUMENT MISMATCH: resolved to Constitution."
    src["retrieved_document_title"] = "গণপ্রজাতন্ত্রী বাংলাদেশের সংবিধান"

    item = build_regulatory_intelligence_item(db=db, source=src, workspace_id=ws["id"], company=None, documents=[])
    assert item["applicability_assessment"]["classification"] == "LEGAL VERIFICATION REQUIRED"
    assert any("mismatch" in v["title"].lower() for v in item["vulnerabilities"])
    assert item["priority_assessment"]["priority"] == "HIGH"
    db.close()
