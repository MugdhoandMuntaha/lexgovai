"""Automated verification suite for the Legal Intelligence Accuracy & Source Verification Engine.

Covers all 10 required adversarial test scenarios plus human legal review gates,
multi-dimensional confidence calibration, demo-regulation gating, audit logging,
and Compliance Audit Report rendering.
"""

from __future__ import annotations

from pathlib import Path

from app.db import Database
from app.legal_integrity import (
    CitationIntegrityValidator,
    SourceVerificationEngine,
    build_corrective_actions,
    build_source_verification_summary,
    classify_document_source,
    detect_evidence_gaps,
    detect_ownership_gaps,
    detect_requirement_conflicts,
    evaluate_review_gate,
    validate_sop_redline,
)
from app.regulations import load_regulation_pair
from app.report import render_markdown
from app.verification import SourceChunk


def _seed_test_statute(db: Database) -> dict:
    """Seeds an isolated test statute with official domain URL and structured sections."""
    law = db.create_law(
        canonical_title_en="Test Value Added Tax Act, 2099",
        canonical_title_bn=None,
        act_number="Act No. 99 of 2099",
        year=2099,
        law_type="act",
        issuing_body="National Parliament of Bangladesh",
        language_available="en",
        status="active",
        status_confidence=0.95,
        domain_tags=["tax"],
        summary_ai="Test statute for unit testing.",
        summary_verified=True,
        publish_state="published",
    )
    ver = db.create_law_version(
        law_id=law["id"],
        version_hash="testhash20990001",
        source_url="http://bdlaws.minlaw.gov.bd/act-test-2099.html",
        extraction_method="text",
        ocr_quality=None,
        is_current=True,
    )
    db.create_law_sections_bulk(
        ver["id"],
        law["id"],
        [
            {
                "level": "section",
                "number_label": "Section 10",
                "heading": "Return Filing Timeline",
                "text": "Every registered entity shall submit a monthly return within 20 calendar days following the tax period.",
                "order_index": 0,
            },
            {
                "level": "section",
                "number_label": "Section 12",
                "heading": "Late Filing Fee",
                "text": "Failure to file the monthly return on time shall attract a flat administrative fee of BDT 2,500.",
                "order_index": 1,
            },
        ],
    )
    return law


# ---------------------------------------------------------------------------
# TEST 1 — Fake SRO Detection
# ---------------------------------------------------------------------------


def test_1_fake_sro_detection(tmp_path: Path):
    db = Database(tmp_path / "t1.db")
    validator = CitationIntegrityValidator(db=db)

    res = validator.validate(
        claim_text="Companies must pay BDT 50,000 daily penalty under fictional NBR SRO 999/2098.",
        cited_instrument="NBR SRO No. 999/2098 (Fictional Tax Directive)",
        cited_section="Clause 9.9",
        cited_snippet="Companies must pay BDT 50,000 daily penalty.",
        official_source_url="https://random-blog.example.com/fake-sro",
        document_number="SRO 999/2098",
        issuing_authority="National Board of Revenue",
    )

    assert res.document_exists is False
    assert res.verification_status in ("UNVERIFIED", "LEGAL_VERIFICATION_REQUIRED")
    assert res.confidence_breakdown is not None
    assert res.confidence_breakdown.source_verification_confidence <= 0.25
    assert res.source_record is not None
    assert res.source_record.is_official_domain is False
    db.close()


# ---------------------------------------------------------------------------
# TEST 2 — Incorrect Clause Detection
# ---------------------------------------------------------------------------


def test_2_incorrect_clause_detection(tmp_path: Path):
    db = Database(tmp_path / "t2.db")
    _seed_test_statute(db)
    validator = CitationIntegrityValidator(db=db)

    res = validator.validate(
        claim_text="Monthly returns must be submitted within 20 calendar days.",
        cited_instrument="Test Value Added Tax Act, 2099",
        cited_section="Section 999",  # Does NOT exist in the seeded act
        cited_snippet="Every registered entity shall submit a monthly return within 20 calendar days.",
        official_source_url="http://bdlaws.minlaw.gov.bd/act-test-2099.html",
        document_number="Act No. 99 of 2099",
        publication_date="2099-01-01",
        effective_date="2099-07-01",
    )

    assert res.document_exists is True
    assert res.provision_exists is False
    assert res.verification_status == "CITATION_MISMATCH"
    assert "non_existent_clause" in res.issues_detected
    db.close()


# ---------------------------------------------------------------------------
# TEST 3 — Unsupported Deadline
# ---------------------------------------------------------------------------


def test_3_unsupported_deadline(tmp_path: Path):
    db = Database(tmp_path / "t3.db")
    _seed_test_statute(db)
    validator = CitationIntegrityValidator(db=db)

    res = validator.validate(
        claim_text="Filing deadline has been reduced from 30 days to 7 calendar days.",
        cited_instrument="Test Value Added Tax Act, 2099",
        cited_section="Section 10",
        cited_snippet="Every registered entity shall submit a monthly return within 20 calendar days following the tax period.",
        official_source_url="http://bdlaws.minlaw.gov.bd/act-test-2099.html",
        document_number="Act No. 99 of 2099",
        publication_date="2099-01-01",
        effective_date="2099-07-01",
    )

    assert res.document_exists is True
    assert res.provision_exists is True
    assert "unsupported_deadline" in res.issues_detected
    assert len(res.unsupported_deadlines) >= 1
    assert res.verification_status == "LEGAL_VERIFICATION_REQUIRED"
    assert res.claim_supported is False
    db.close()


# ---------------------------------------------------------------------------
# TEST 4 — Outdated Regulation
# ---------------------------------------------------------------------------


def test_4_outdated_regulation(tmp_path: Path):
    db = Database(tmp_path / "t4.db")
    validator = CitationIntegrityValidator(db=db)

    res = validator.validate(
        claim_text="Returns must be filed within 30 calendar days under the old order.",
        cited_instrument="Legacy Tax Order, 2010",
        cited_section="Section 4",
        cited_snippet="Returns must be filed within 30 calendar days.",
        source_chunks=[
            SourceChunk("Legacy Tax Order, 2010", "Section 4", "Returns must be filed within 30 calendar days.")
        ],
        effective_date="2010-07-01",
        repeal_supersession_status="superseded",
        outdated_compared_to="Test Value Added Tax Act, 2099 (effective 2099-07-01)",
    )

    assert res.outdated_reference_detected is True
    assert res.verification_status == "OUTDATED_REFERENCE"
    assert "outdated_reference" in res.issues_detected
    db.close()


# ---------------------------------------------------------------------------
# TEST 5 — Conflicting Requirements
# ---------------------------------------------------------------------------


def test_5_conflicting_requirements():
    requirements = [
        {
            "id": "REQ-OLD",
            "source": "Prior Directive (2022)",
            "effective_date": "2022-07-01",
            "text": "Registered entities shall submit monthly VAT return within 30 calendar days following the tax period.",
        },
        {
            "id": "REQ-NEW",
            "source": "Amended Directive (2025)",
            "effective_date": "2025-07-01",
            "text": "Registered entities shall submit monthly VAT return within 15 calendar days following the tax period.",
        },
    ]

    conflicts = detect_requirement_conflicts(requirements)
    assert len(conflicts) == 1
    assert conflicts[0].conflict_type == "deadline_mismatch"
    assert "2025-07-01" in conflicts[0].effective_date_comparison
    assert "2022-07-01" in conflicts[0].effective_date_comparison
    assert "Amended Directive (2025)" in conflicts[0].precedence_note


# ---------------------------------------------------------------------------
# TEST 6 — Internal Policy vs Law
# ---------------------------------------------------------------------------


def test_6_internal_policy_vs_law():
    policy_type = classify_document_source(
        title="Apex Logistics Standard Operating Procedure Handbook",
        text="Internal policy governing finance approvals and monthly employee checklist workflows.",
        is_sample=False,
        official_url=None,
    )
    law_type = classify_document_source(
        title="Value Added Tax and Supplementary Duty Act, 2012",
        text="Act No. 47 of 2012. Published in Bangladesh Gazette.",
        is_sample=False,
        official_url="http://bdlaws.minlaw.gov.bd/act-1093.html",
    )

    assert policy_type == "INTERNAL_POLICY"
    assert law_type == "STATUTORY_LAW"


# ---------------------------------------------------------------------------
# TEST 7 — Missing Evidence
# ---------------------------------------------------------------------------


def test_7_missing_evidence():
    gap = detect_evidence_gaps(
        {
            "obligation_id": "OBL-101",
            "description": "Appoint a certified compliance officer annually.",
            "supporting_evidence": "",
            "official_source_url": "",
            "source_document_reference": "",
        }
    )

    assert gap["has_evidence_gap"] is True
    assert gap["status"] == "EVIDENCE_GAP"
    assert "supporting_text_extract" in gap["missing_fields"]
    assert gap["human_review_required"] is True


# ---------------------------------------------------------------------------
# TEST 8 — Missing Ownership
# ---------------------------------------------------------------------------


def test_8_missing_ownership():
    gap = detect_ownership_gaps(
        {
            "obligation_id": "OBL-102",
            "responsible_department": "",
            "action_owner": "TBD",
        }
    )

    assert gap["has_ownership_gap"] is True
    assert gap["status"] == "OWNERSHIP_GAP"
    assert "responsible_department" in gap["missing_fields"]
    assert "action_owner" in gap["missing_fields"]


# ---------------------------------------------------------------------------
# TEST 9 — False Penalty
# ---------------------------------------------------------------------------


def test_9_false_penalty(tmp_path: Path):
    db = Database(tmp_path / "t9.db")
    _seed_test_statute(db)
    validator = CitationIntegrityValidator(db=db)

    res = validator.validate(
        claim_text="Late filing triggers an automatic penalty of BDT 10,000 per day.",
        cited_instrument="Test Value Added Tax Act, 2099",
        cited_section="Section 12",
        cited_snippet="Failure to file the monthly return on time shall attract a flat administrative fee of BDT 2,500.",
        official_source_url="http://bdlaws.minlaw.gov.bd/act-test-2099.html",
        document_number="Act No. 99 of 2099",
        publication_date="2099-01-01",
        effective_date="2099-07-01",
    )

    assert "unsupported_penalty" in res.issues_detected
    assert any("10,000" in p for p in res.unsupported_penalties)
    assert res.verification_status == "LEGAL_VERIFICATION_REQUIRED"
    assert res.claim_supported is False
    db.close()


# ---------------------------------------------------------------------------
# TEST 10 — Redline Contradiction
# ---------------------------------------------------------------------------


def test_10_redline_contradiction():
    existing_sop = [
        "Section 3.1: Monthly VAT returns must be filed within 15 calendar days and approved by the CFO.",
        "Section 4.2: Employees are prohibited from submitting external tax returns without written approval.",
    ]
    proposed = [
        "Section 3.2: Monthly VAT returns shall be filed within 30 calendar days and approved by the Operations Manager.",
        "Section 3.2: Monthly VAT returns shall be filed within 30 calendar days and approved by the Operations Manager.",
    ]

    amendments = validate_sop_redline(
        proposed,
        existing_sop,
        legal_source_ref="pending-verification",
        statutory_verified=False,
    )

    assert len(amendments) == 2
    # Never auto-approved!
    assert all(a.human_legal_review_status == "PENDING_LEGAL_REVIEW" for a in amendments)
    issue_types_first = {i.issue_type for i in amendments[0].semantic_issues}
    issue_types_second = {i.issue_type for i in amendments[1].semantic_issues}

    assert "inconsistent_deadline" in issue_types_first
    assert "conflicting_approval_authority" in issue_types_first
    assert "incorrect_numbering" in issue_types_second
    assert "duplicate_clause" in issue_types_second


# ---------------------------------------------------------------------------
# Additional Invariant, Gate, Demo Disclosure, Report & Audit Log Tests
# ---------------------------------------------------------------------------


def test_demo_regulation_never_marked_verified(tmp_path: Path):
    db = Database(tmp_path / "demo.db")
    reg_dir = Path(__file__).resolve().parent.parent / "data" / "regulations"
    pair = load_regulation_pair(reg_dir)
    assert pair.is_sample is True

    validator = CitationIntegrityValidator(db=db)
    res = validator.validate(
        claim_text="Monthly VAT return within 15 calendar days and BDT 10,000 per day penalty.",
        cited_instrument=pair.after_title,
        cited_section="1. Filing Deadlines",
        cited_snippet="within fifteen (15) calendar days following the conclusion of each monthly tax period.",
        source_chunks=[SourceChunk(pair.after_title, "1. Filing Deadlines", pair.after_text)],
        is_sample=pair.is_sample,
        official_source_url=pair.official_source_url,
    )
    assert res.verification_status == "LEGAL_VERIFICATION_REQUIRED"
    assert res.verification_status != "VERIFIED"
    db.close()


def test_human_legal_review_gates_and_no_zero_hallucination_claim(tmp_path: Path):
    gate = evaluate_review_gate(
        claim_text="File return to NBR and prepare litigation defense for board approval.",
        severity="high",
        verification_status="LEGAL_VERIFICATION_REQUIRED",
        has_proposed_amendment=True,
    )
    assert gate["review_required"] is True
    assert gate["review_status"] == "PENDING_LEGAL_REVIEW"
    assert len(gate["review_reasons"]) >= 4

    summary = build_source_verification_summary(
        [
            {"verification_status": "VERIFIED", "human_review_required": False, "source_verification": {}},
            {"verification_status": "CITATION_MISMATCH", "human_review_required": True, "source_verification": {}},
            {"verification_status": "LEGAL_VERIFICATION_REQUIRED", "human_review_required": True, "source_verification": {"source_classification": "DEMO_HYPOTHETICAL"}},
        ]
    )
    assert summary["total_legal_references"] == 3
    assert summary["verified_references"] == 1
    assert summary["citation_mismatches"] == 1
    assert summary["demo_or_hypothetical_references"] == 1
    assert summary["pending_legal_reviews"] == 2

    actions = build_corrective_actions(
        [
            {
                "id": "F-1",
                "issue": "Unverified filing claim",
                "explanation": "Verify statutory deadline",
                "severity": "high",
                "verification_status": "LEGAL_VERIFICATION_REQUIRED",
                "citation": {"section": "Section 1", "text_snippet": "15 days"},
                "human_review_required": True,
            }
        ],
        ["Configure monthly compliance calendar reminder"],
        document_name="SOP.pdf",
        default_sop_id="sop-1",
    )
    # Never fabricate statutory deadline on unverified claim!
    assert actions[0].deadline_type == "unspecified"
    assert actions[1].deadline_type == "internal_target"

    plan = {
        "id": "plan-1",
        "company": "Test Co",
        "regulation": "Demo Regulation",
        "change_summary": "Summary",
        "impact_score": 80,
        "urgency": "high",
        "findings": [],
        "policy_draft": [],
        "technical_fixes": [],
        "disclaimer": "No zero hallucination guarantee.",
        "document_name": "SOP.pdf",
        "regulation_version_hash": "abc123",
        "model": "test",
        "created_at": "2026-12-25T00:00:00+00:00",
        "is_demo_regulation": True,
        "legal_source_verification_summary": summary,
        "corrective_actions": [a.to_dict() for a in actions],
        "human_review_gate_summary": {"gate_status": "MANDATORY_LEGAL_REVIEW_PENDING", "pending_legal_reviews": 2},
    }
    md = render_markdown(plan)
    assert "LEGAL SOURCE VERIFICATION SUMMARY" in md
    assert "DEMO / HYPOTHETICAL SCENARIO NOTICE" in md
    assert "Zero hallucination risk" not in md

    # Audit log persistence
    db = Database(tmp_path / "audit.db")
    log = db.log_legal_audit(
        event_type="source_verification",
        entity_type="finding",
        entity_id="F-1",
        verification_status="LEGAL_VERIFICATION_REQUIRED",
        details={"reason": "unit_test"},
    )
    logs = db.list_legal_audit_logs(entity_type="finding", entity_id="F-1")
    assert len(logs) == 1 and logs[0]["id"] == log["id"]
    db.close()
