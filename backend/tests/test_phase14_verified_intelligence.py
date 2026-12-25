"""Phase 14 Mandatory End-to-End Acceptance Test (isolated temp DB — NEVER alters live verified counts!).

Uses the REAL preserved Bangladesh Labour Act, 2006 (act-952) Section 46 HTML bytes when
available locally, demonstrating all 8 required Phase 14 steps with a clearly labeled
test reviewer ('test-reviewer@example.test'):
1. Original legal document
2. Exact verified provision (+ amendment/effective-date intelligence & extraction correction)
3. Company applicability assessment (APPLICABLE / POTENTIALLY APPLICABLE / NOT APPLICABLE)
4. Relevant SOP mapping (bilingual Bangla <-> English)
5. Evidence assessment (5 statuses; missing upload != violation)
6. Compliance finding
7. Persistent corrective action lifecycle (OPEN -> IN_PROGRESS -> CLOSED)
8. Full 10-step traceability chain & complete audit trail
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from app.config import get_settings
from app.db import Database
from app.gov_connectors import extract_document_pages
from app.impact_center import build_verified_provision_intelligence
from app.provision_engine import extract_provisions_from_document


def test_phase14_labour_act_section46_full_acceptance(tmp_path: Path):
    live_db = Database(get_settings().storage_dir / "compliance.db")
    live_sec46 = next(
        (p for p in live_db.list_extracted_provisions(limit=100) if p.get("section_number") == "Section 46" and "শ্রম আইন" in (p.get("document_title") or "")),
        None,
    )
    live_doc = live_db.get_acquired_document(live_sec46["document_id"]) if live_sec46 else None
    live_db.close()
    if not live_sec46 or not live_doc or not Path(live_doc["local_file_path"]).exists():
        pytest.skip("Real preserved Bangladesh Labour Act Section 46 HTML not available locally.")

    raw = Path(live_doc["local_file_path"]).read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    local_copy = tmp_path / f"{sha[:24]}.html"
    local_copy.write_bytes(raw)

    db = Database(tmp_path / "phase14.db")
    assert db.get_schema_version() == 13
    ws = db.create_workspace("Phase 14 Acceptance SME")
    company = db.create_company(
        "Meghna Consumer Manufacturing Ltd.",
        "Consumer Goods Manufacturing",
        "Bangladesh",
        "Gazipur manufacturing unit",
        workspace_id=ws["id"],
    )
    # 1. Original legal document preserved
    ext = extract_document_pages(raw, "text/html; charset=utf-8", "html")
    doc, _ = db.save_acquired_document(
        {
            "connector_id": "bdlaws",
            "source_url": live_doc["source_url"],
            "final_url": live_doc["final_url"],
            "local_file_path": str(local_copy),
            "http_status": 200,
            "content_type": "text/html; charset=utf-8",
            "file_size": len(raw),
            "sha256_hash": sha,
            "document_title": ext["title"],
            "issuing_authority": "Ministry of Law, Justice and Parliamentary Affairs",
            "language": ext["language"],
            "file_format": "html",
            "page_count": ext["page_count"],
            "extraction_method": ext["extraction_method"],
            "fetch_status": "SUCCESS",
            "extraction_status": ext["extraction_status"],
            "identity_status": "PARTIALLY_VERIFIED",
            "provision_verification_status": "LEGAL_VERIFICATION_REQUIRED",
            "legal_status": "UNKNOWN",
        },
        ext["pages"],
    )
    assert Path(doc["local_file_path"]).read_bytes() == raw

    # 2. Extract provision + set amendment/effective-date metadata + verify via 3-check gate
    provs = extract_provisions_from_document(db, doc["id"])
    assert len(provs) == 1
    p = provs[0]
    assert p["section_number"] == "Section 46"

    p = db.update_provision_amendment_metadata(
        p["id"],
        reviewer="test-reviewer@example.test",
        note="Verified Act 42 of 2006 effective date and amendment status (test fixture).",
        amendment_status="AMENDED",
        in_force_status="IN_FORCE",
        effective_date="2006-10-11",
        applicable_from_date="2006-10-11",
        subsection_number="(1)",
    )
    verified = db.review_extracted_provision(
        p["id"],
        new_status="VERIFIED",
        reviewer="test-reviewer@example.test",
        note="Compared side-by-side against preserved BDLaws act-952 Section 46 HTML (test fixture).",
        document_identity_verified=True,
        provision_number_verified=True,
        extraction_confirmed=True,
    )
    assert verified["review_status"] == "VERIFIED"

    # 3a. Missing rich company profile -> POTENTIALLY APPLICABLE with explicit missing inputs
    intel_sparse = build_verified_provision_intelligence(
        db=db, provision=verified, workspace_id=ws["id"], company=company, documents=[], as_of_date="2026-12-25"
    )
    assert intel_sparse["C_why_applies_to_company"]["classification"] == "POTENTIALLY APPLICABLE"
    assert "Employee headcount" in intel_sparse["C_why_applies_to_company"]["missing_company_inputs"]
    assert "Female employee count" in intel_sparse["C_why_applies_to_company"]["missing_company_inputs"]
    # Missing SOP upload must produce EVIDENCE REQUIRED — never a legal violation!
    assert intel_sparse["E_compliance_findings"][0]["evidence_status"] == "EVIDENCE REQUIRED"

    # 3b. Enriched company profile with female workers -> APPLICABLE
    company_full = db.update_company_applicability_profile(
        company["id"],
        ws["id"],
        {
            "manufacturing_activities": "Packaged consumer goods",
            "factory_location": "Gazipur, Dhaka",
            "factory_category": "Medium Manufacturing",
            "employee_count": 180,
            "female_employee_count": 65,
            "products_and_processes": "Packaging & assembly",
            "tin_number": "123456789012",
            "bin_number": "001234567-0101",
            "env_license_status": "Valid ECC",
            "operational_licenses": "Trade License, Fire License, DIFE Factory Registration",
        },
    )
    sop = db.create_document(
        company["id"],
        "Meghna_HR_Policy.txt",
        "Section 3.4: Maternity Leave & Benefit Procedure\n"
        "HR Officer shall approve paid maternity leave applications, verify medical certificates, and retain disbursement registers.",
        1,
        "sop-p14-1",
        workspace_id=ws["id"],
    )

    # 4–6. Full Intelligence + Bilingual SOP Mapping + 10-Step Traceability Chain + Persistent Actions
    intel = build_verified_provision_intelligence(
        db=db,
        provision=verified,
        workspace_id=ws["id"],
        company=company_full,
        documents=[sop],
        as_of_date="2026-12-25",
        persist_actions=True,
    )
    assert intel["amendment_intelligence"]["in_force_status"] == "IN_FORCE"
    assert intel["amendment_intelligence"]["applies_on_date"] is True
    assert intel["C_why_applies_to_company"]["classification"] == "APPLICABLE"
    assert len(intel["D_related_sops_and_controls"]) >= 1
    assert "Maternity" in intel["D_related_sops_and_controls"][0]["sop_section"]
    assert len(intel["traceability_chain"]) == 10
    assert [s["stage"] for s in intel["traceability_chain"]] == [
        "Official Document",
        "Verified Provision",
        "Legal Obligation",
        "Company Applicability",
        "SOP",
        "SOP Section",
        "Control",
        "Required Evidence",
        "Compliance Finding",
        "Corrective Action",
    ]

    # 6. Human assesses evidence -> CONTROL VERIFIED
    f_id = intel["E_compliance_findings"][0]["finding_id"]
    ev = db.upsert_compliance_evidence(
        workspace_id=ws["id"],
        provision_id=verified["id"],
        finding_id=f_id,
        evidence_status="CONTROL VERIFIED",
        evidence_note="Reviewed signed maternity leave register & disbursement vouchers.",
        reviewer="test-reviewer@example.test",
    )
    assert ev["evidence_status"] == "CONTROL VERIFIED"

    # 7. Persistent corrective action lifecycle: OPEN -> IN_PROGRESS -> CLOSED with closure history
    actions = db.list_verified_corrective_actions(ws["id"], verified["id"])
    assert len(actions) >= 1
    ca_id = actions[0]["action_id"]
    ca_prog = db.update_verified_corrective_action(
        workspace_id=ws["id"], action_id=ca_id, status="IN_PROGRESS", reviewer="hr-officer@example.test", note="Updating register template."
    )
    assert ca_prog["status"] == "IN_PROGRESS"
    ca_closed = db.update_verified_corrective_action(
        workspace_id=ws["id"],
        action_id=ca_id,
        status="CLOSED",
        reviewer="test-reviewer@example.test",
        note="Control verified with signed HR register.",
        evidence_status="CONTROL VERIFIED",
    )
    assert ca_closed["status"] == "CLOSED"
    assert ca_closed["closed_at"] is not None
    assert len(ca_closed["history"]) == 3

    # 8. Full audit trail verified
    review_logs = db.list_provision_review_logs(verified["id"])
    audit_logs = db.list_legal_audit_logs(entity_type="extracted_provision", entity_id=verified["id"])
    ca_audit = db.list_legal_audit_logs(entity_type="verified_corrective_action", entity_id=ca_id)
    assert len(review_logs) == 1
    assert len(audit_logs) >= 3  # amendment update + verify + evidence assessment
    assert len(ca_audit) == 2  # IN_PROGRESS + CLOSED

    # Bonus check: Superseded provision reports NOT APPLICABLE & applies_on_date=False
    sup_prov = db.update_provision_amendment_metadata(
        verified["id"],
        reviewer="test-reviewer@example.test",
        note="Testing supersession handling.",
        amendment_status="SUPERSEDED",
        in_force_status="SUPERSEDED",
        superseded_by_provision_id="prov_future_amendment",
    )
    intel_sup = build_verified_provision_intelligence(
        db=db, provision=sup_prov, workspace_id=ws["id"], company=company_full, documents=[sop], as_of_date="2026-12-25"
    )
    assert intel_sup["amendment_intelligence"]["is_superseded"] is True
    assert intel_sup["amendment_intelligence"]["applies_on_date"] is False
    assert intel_sup["C_why_applies_to_company"]["classification"] == "NOT APPLICABLE — REASON DOCUMENTED"

    # Bonus check: 0 female workers -> NOT APPLICABLE
    company_no_female = db.update_company_applicability_profile(company["id"], ws["id"], {"female_employee_count": 0})
    p_back = db.update_provision_amendment_metadata(
        verified["id"], reviewer="test-reviewer@example.test", note="Restore IN_FORCE.", amendment_status="AMENDED", in_force_status="IN_FORCE", superseded_by_provision_id=""
    )
    intel_nf = build_verified_provision_intelligence(
        db=db, provision=p_back, workspace_id=ws["id"], company=company_no_female, documents=[sop], as_of_date="2026-12-25"
    )
    assert intel_nf["C_why_applies_to_company"]["classification"] == "NOT APPLICABLE — REASON DOCUMENTED"
    db.close()
