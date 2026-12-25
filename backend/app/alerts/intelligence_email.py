"""Regulatory-to-SOP-to-Email Intelligence Automation Engine for LexGOV AI.

Connects real acquired government documents, human-verified provisions,
company applicability assessments, and workspace SOP retrieval with
Resend-powered executive email alerts.

Strict integrity rules (Phase 6):
- Demo / sample data (``is_sample=1``) is NEVER sent to real company recipients.
- False positives are suppressed.
- Extraction errors never generate legal conclusion emails.
- Unverified legal provisions are explicitly labeled PRELIMINARY — never confirmed violations.
- Workspace isolation is strictly enforced: Company A never receives Company B data.
- Delivery lifecycle tracks QUEUED -> SENDING -> SENT -> DELIVERED (never fakes DELIVERED).
"""

from __future__ import annotations

import html
import logging
import os
from datetime import timedelta
from typing import Any

from ..db import Database, utcnow
from ..impact_center import build_regulatory_intelligence_item, build_verified_provision_intelligence
from .channels.email import EmailChannelAdapter, mask_email_address

logger = logging.getLogger("complianceos.alerts.intelligence_email")

MAX_RETRY_ATTEMPTS = 3


# ---------------------------------------------------------------------------
# Phase 6 — Honest Alert Classification
# ---------------------------------------------------------------------------

def classify_notification_eligibility(
    *,
    is_sample: bool = False,
    change_status: str | None = None,
    fetch_status: str | None = None,
    extraction_status: str | None = None,
    review_status: str | None = None,
    finding_statuses: list[str] | None = None,
    applicability_status: str | None = None,
) -> dict[str, Any]:
    """Determines whether a regulatory event is eligible for email dispatch and how it must be labeled."""
    if is_sample:
        return {
            "eligible": False,
            "classification": "DEMO_DATA_BLOCKED",
            "reason": "Demo/hypothetical records are never emailed to real company recipients.",
            "category": None,
            "severity": "info",
            "preliminary": True,
        }

    ch_up = str(change_status or "").upper()
    ex_up = str(extraction_status or "").upper()
    fe_up = str(fetch_status or "").upper()
    rv_up = str(review_status or "").upper()
    app_up = str(applicability_status or "").upper()
    findings_up = [str(s).upper() for s in (finding_statuses or [])]

    if ch_up == "FALSE_POSITIVE":
        return {
            "eligible": False,
            "classification": "FALSE_POSITIVE_SUPPRESSED",
            "reason": "Suppressed because change detection classified this as a non-substantive/false-positive change.",
            "category": None,
            "severity": "info",
            "preliminary": False,
        }

    if ex_up == "FAILED":
        return {
            "eligible": False,
            "classification": "EXTRACTION_ERROR_NO_LEGAL_CONCLUSION",
            "reason": "Document extraction failed; LexGOV AI will not send legal conclusions from unreadable text.",
            "category": None,
            "severity": "info",
            "preliminary": True,
        }

    if fe_up == "FAILED":
        return {
            "eligible": True,
            "classification": "MONITORING_FAILURE",
            "reason": "Official source could not be fetched; internal monitoring failure alert only.",
            "category": "monitoring_health",
            "severity": "high",
            "preliminary": False,
        }

    # Human-VERIFIED legal provision
    if rv_up == "VERIFIED":
        if any("CONFIRMED GAP" in s for s in findings_up):
            return {
                "eligible": True,
                "classification": "CONFIRMED_GAP_PRIORITY_ACTION",
                "reason": "Human-verified legal requirement has an evidence-backed compliance gap.",
                "category": "sop_gaps",
                "severity": "critical",
                "preliminary": False,
            }
        if any("POTENTIAL GAP" in s for s in findings_up):
            return {
                "eligible": True,
                "classification": "POTENTIAL_SOP_GAP_REVIEW",
                "reason": "Potential SOP gap detected against a verified provision; company review requested.",
                "category": "sop_gaps",
                "severity": "high",
                "preliminary": False,
            }
        if "INFORMATION REQUIRED" in app_up or any("INFORMATION REQUIRED" in s for s in findings_up):
            return {
                "eligible": True,
                "classification": "INFORMATION_REQUIRED",
                "reason": "Additional company profile information is needed to finalize applicability.",
                "category": "regulatory_updates",
                "severity": "medium",
                "preliminary": False,
            }
        return {
            "eligible": True,
            "classification": "VERIFIED_REGULATORY_CHANGE",
            "reason": "Human-verified legal provision connected to company applicability and SOP analysis.",
            "category": "regulatory_updates",
            "severity": "high",
            "preliminary": False,
        }

    # Real (non-sample) source change awaiting human legal verification
    return {
        "eligible": True,
        "classification": "PRELIMINARY_LEGAL_CHANGE",
        "reason": "Real regulatory change detected, but legal provision still requires human verification. Labeled PRELIMINARY.",
        "category": "regulatory_updates",
        "severity": "medium",
        "preliminary": True,
    }


# ---------------------------------------------------------------------------
# Phase 4 — Structured Company + SOP Email Brief Builder (Sections A–F)
# ---------------------------------------------------------------------------

def _load_workspace_company_and_sops(db: Database, workspace_id: str) -> tuple[dict[str, Any] | None, list[dict[str, Any]], str]:
    ws_row = db._fetchone("SELECT id, name FROM workspaces WHERE id = ?", (workspace_id,))
    ws_name = ws_row["name"] if (ws_row and ws_row.get("name")) else "LexGOV Workspace"
    company = db._fetchone(
        "SELECT * FROM company_profiles WHERE workspace_id = ? ORDER BY created_at DESC LIMIT 1",
        (workspace_id,),
    )
    docs = db._fetchall(
        "SELECT id, filename, text, created_at FROM documents WHERE workspace_id = ? ORDER BY created_at DESC LIMIT 20",
        (workspace_id,),
    )
    return company, docs, ws_name


def _safe_excerpt(text: str | None, limit: int = 260) -> str:
    """Produces a short, safe excerpt without leaking full confidential SOP documents."""
    if not text:
        return ""
    cleaned = " ".join(str(text).split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[:limit].rsplit(" ", 1)[0] + "..."


def build_regulatory_email_brief(
    db: Database,
    workspace_id: str,
    *,
    provision_id: str | None = None,
    source_id: str | None = None,
    change_summary: str | None = None,
) -> dict[str, Any]:
    """Builds a structured, workspace-isolated Sections A–F regulatory intelligence email brief."""
    company, docs, ws_name = _load_workspace_company_and_sops(db, workspace_id)
    company_name = (company.get("company_name") or company.get("name") if company else None) or ws_name

    # Path 1: Specific acquired provision (preferred Phase 14 path)
    if provision_id:
        prov = db.get_extracted_provision(provision_id)
        if not prov:
            return {"eligible": False, "classification": "NOT_FOUND", "reason": "Provision not found."}

        intel = build_verified_provision_intelligence(
            db=db,
            provision=prov,
            workspace_id=workspace_id,
            company=company,
            documents=docs,
            persist_actions=False,
        )
        is_verified = bool(intel.get("is_verified"))
        doc_title = str(prov.get("document_title") or "Official Government Document")
        sec_parts = [prov.get("section_number"), prov.get("subsection_number"), prov.get("clause_number")]
        exact_citation = " ".join(str(p).strip() for p in sec_parts if p).strip() or "Provision"
        source_url = str(prov.get("doc_final_url") or prov.get("source_url") or "")
        direct_url = str(prov.get("doc_direct_url") or prov.get("doc_final_url") or source_url)
        findings = intel.get("E_compliance_findings") or intel.get("compliance_findings") or intel.get("findings") or []
        finding_statuses = [f.get("finding_classification") or f.get("classification") or f.get("status") or "" for f in findings]
        app_info = intel.get("C_why_applies_to_company") or intel.get("company_applicability") or intel.get("applicability_assessment") or {}
        app_status = str(app_info.get("classification") or app_info.get("status") or "LEGAL VERIFICATION REQUIRED")
        sop_maps = intel.get("D_related_sops_and_controls") or intel.get("sop_mappings") or []
        actions = intel.get("F_recommended_corrective_action") or intel.get("corrective_actions") or []

        elig = classify_notification_eligibility(
            is_sample=False,
            review_status=prov.get("review_status"),
            finding_statuses=finding_statuses,
            applicability_status=app_status,
        )
        if not elig["eligible"]:
            return elig

        top_sop = sop_maps[0] if sop_maps else None
        top_action = actions[0] if actions else None
        top_finding = findings[0] if findings else None

        profile_facts: list[str] = []
        if company:
            for label, key in (
                ("Sector / Industry", "industry"),
                ("Manufacturing Activity", "manufacturing_activities"),
                ("Factory Location", "factory_location"),
                ("Employee Count", "employee_count"),
                ("Products & Processes", "products_and_processes"),
                ("TIN / BIN", "bin_number"),
                ("Environmental License", "env_license_status"),
                ("Operational Licenses", "operational_licenses"),
            ):
                val = company.get(key)
                if val not in (None, "", []):
                    profile_facts.append(f"{label}: {val}")

        top_sop_name = (
            (top_sop.get("sop_name") or top_sop.get("sop_title") or top_sop.get("document_title") or top_sop.get("filename"))
            if top_sop
            else None
        )
        management_decisions = [
            "Assign a responsible SME officer to review this provision."
        ]
        if top_sop_name:
            management_decisions.append(f"Approve review/update of SOP '{top_sop_name}'.")
        if not is_verified:
            management_decisions.append("Complete human legal verification before treating this change as a binding obligation.")
        elif any("GAP" in s.upper() for s in finding_statuses):
            management_decisions.append("Review missing evidence and decide whether to initiate corrective action or consult external legal counsel.")

        return {
            **elig,
            "workspace_id": workspace_id,
            "company_name": company_name,
            "related_regulation": f"{doc_title} — {exact_citation}",
            "related_company": company_name,
            "related_sop": top_sop_name or "No matching SOP identified",
            "dashboard_link": f"/monitoring/review/{provision_id}",
            "section_a_regulatory_update": {
                "document_title": doc_title,
                "document_number": prov.get("document_number") or "Not specified in extracted metadata",
                "exact_provision": exact_citation,
                "issuing_authority": prov.get("issuing_authority") or "Official Government Authority",
                "publication_date": prov.get("publication_date") or "Not stated",
                "effective_date": prov.get("effective_date") or "Requires verification",
                "verification_status": prov.get("review_status") or "EXTRACTED",
                "official_source_url": source_url,
                "direct_document_url": direct_url,
            },
            "section_b_what_changed": {
                "previous_requirement": change_summary or "Baseline version preserved in LexGOV AI document vault.",
                "new_requirement": _safe_excerpt(
                    prov.get("corrected_text") or prov.get("verbatim_text") or intel.get("B_plain_language_explanation"),
                    limit=340,
                ),
                "change_status": "Human-Verified Provision" if is_verified else "PRELIMINARY — Pending Human Legal Verification",
            },
            "section_c_company_relevance": {
                "company_name": company_name,
                "applicability_status": app_status,
                "rationale": app_info.get("rationale") or app_info.get("reason") or "Applicability requires reviewing company profile facts and official legal scope.",
                "profile_facts_used": profile_facts or ["Limited company profile details provided; complete your company profile for tailored assessment."],
            },
            "section_d_sop_comparison": {
                "matched_sop_name": top_sop_name,
                "sop_section": (top_sop.get("sop_section") or top_sop.get("section")) if top_sop else None,
                "existing_control_summary": _safe_excerpt(
                    (top_sop.get("existing_control") or top_sop.get("procedure_excerpt") or top_sop.get("excerpt") or top_sop.get("matched_text")),
                    limit=220,
                ) if top_sop else "No matching company SOP section was retrieved for this provision.",
                "identified_issue": (top_finding.get("title") or top_finding.get("description")) if top_finding else "No confirmed compliance violation identified.",
                "review_note": (
                    "Only a concise section summary is included for confidentiality. Open the LexGOV AI dashboard for full comparison."
                ),
            },
            "section_e_required_action": {
                "recommended_action": (top_action.get("required_action") or top_action.get("action")) if top_action else "Review the official document, verify applicability to current operations, and check whether internal SOP updates are needed.",
                "responsible_role": (top_action.get("responsible_role") or "Compliance Coordinator / Admin & HR Officer") if top_action else "Compliance Coordinator",
                "required_evidence": (top_action.get("required_evidence") or "Updated SOP record, management review log, or compliance register") if top_action else "Review note and applicability confirmation",
                "statutory_deadline": (top_action.get("statutory_deadline") if top_action else None) or "Not verified — verify against official source",
                "internal_target_deadline": (top_action.get("internal_deadline") if top_action else None) or "Recommended internal review within 7 business days",
                "legal_review_required": not is_verified or bool(top_finding and "LEGAL REVIEW" in str(top_finding.get("classification", "")).upper()),
            },
            "section_f_management_decision": management_decisions,
        }

    # Path 2: Monitored regulatory source
    if source_id:
        source = db.get_regulation_source(source_id)
        if not source:
            return {"eligible": False, "classification": "NOT_FOUND", "reason": "Regulatory source not found."}
        reg = db.get_regulation(source.get("regulation_id")) if source.get("regulation_id") else None
        intel_item = build_regulatory_intelligence_item(
            db=db,
            source=source,
            regulation=reg or {"id": source.get("regulation_id") or source["id"], "title": source.get("name") or "Monitored Source"},
            company=company,
            documents=docs,
        )
        is_sample = bool(intel_item.get("is_sample") or source.get("is_sample"))
        elig = classify_notification_eligibility(
            is_sample=is_sample,
            change_status=source.get("last_change_status"),
            fetch_status=source.get("last_fetch_status"),
            extraction_status=source.get("last_extraction_status"),
            review_status=None,
            applicability_status=(intel_item.get("applicability_assessment") or {}).get("status"),
        )
        if not elig["eligible"]:
            return elig

        src_title = str(source.get("name") or (reg or {}).get("title") or "Official Regulatory Source")
        src_url = str(source.get("url") or source.get("official_url") or "")
        return {
            **elig,
            "workspace_id": workspace_id,
            "company_name": company_name,
            "related_regulation": src_title,
            "related_company": company_name,
            "related_sop": "Pending provision-level human verification",
            "dashboard_link": "/monitoring",
            "section_a_regulatory_update": {
                "document_title": source.get("last_retrieved_title") or src_title,
                "document_number": source.get("last_document_number") or "Not yet extracted",
                "exact_provision": "Pending provision extraction & human legal review",
                "issuing_authority": source.get("authority") or "Official Government Authority",
                "publication_date": source.get("last_publication_date") or "Not stated",
                "effective_date": source.get("last_effective_date") or "Requires verification",
                "verification_status": "PRELIMINARY — Source Monitored",
                "official_source_url": src_url,
                "direct_document_url": src_url,
            },
            "section_b_what_changed": {
                "previous_requirement": "Previous snapshot stored in LexGOV AI monitoring vault.",
                "new_requirement": _safe_excerpt(change_summary or source.get("last_error") or "A source status or document update was detected by the regulatory monitor.", limit=320),
                "change_status": elig["classification"],
            },
            "section_c_company_relevance": {
                "company_name": company_name,
                "applicability_status": "POTENTIALLY APPLICABLE — FURTHER VERIFICATION REQUIRED",
                "rationale": "This alert reflects a source-level monitoring event. Open Monitoring to inspect the document and verify provision-level applicability.",
                "profile_facts_used": [f"Company: {company_name}"] + ([f"Industry: {company.get('industry')}"] if company and company.get("industry") else []),
            },
            "section_d_sop_comparison": {
                "matched_sop_name": None,
                "sop_section": None,
                "existing_control_summary": "SOP comparison runs automatically once a specific legal provision is extracted and verified.",
                "identified_issue": "No confirmed violation claimed from an unverified source-level change.",
                "review_note": "Verify the official source document before updating company procedures.",
            },
            "section_e_required_action": {
                "recommended_action": "Open the Regulatory Monitoring Center, inspect the official government link, and queue human legal review if the document contains substantive changes.",
                "responsible_role": "Compliance Coordinator",
                "required_evidence": "Source inspection record",
                "statutory_deadline": "Not verified",
                "internal_target_deadline": "Recommended internal review within 5 business days",
                "legal_review_required": True,
            },
            "section_f_management_decision": [
                "Inspect the official source update in LexGOV AI Monitoring.",
                "Assign legal review before making SOP or operational changes.",
            ],
        }

    return {"eligible": False, "classification": "MISSING_TARGET", "reason": "Either provision_id or source_id is required."}


# ---------------------------------------------------------------------------
# Phase 5 — Executive Responsive HTML + Plain-Text Email Renderer
# ---------------------------------------------------------------------------

def render_regulatory_intelligence_email(brief: dict[str, Any], locale: str = "en") -> dict[str, str]:
    """Renders an executive-ready Deep Teal / Soft Mint HTML + plain-text email."""
    is_bn = locale.lower() == "bn"
    base_url = os.getenv("APP_BASE_URL", "http://localhost:3000").rstrip("/")
    rel_link = str(brief.get("dashboard_link") or "/monitoring")
    dashboard_url = rel_link if rel_link.startswith("http") else f"{base_url}{rel_link if rel_link.startswith('/') else '/' + rel_link}"
    prefs_url = f"{base_url}/settings/notifications"

    sec_a = brief.get("section_a_regulatory_update") or {}
    sec_b = brief.get("section_b_what_changed") or {}
    sec_c = brief.get("section_c_company_relevance") or {}
    sec_d = brief.get("section_d_sop_comparison") or {}
    sec_e = brief.get("section_e_required_action") or {}
    sec_f = brief.get("section_f_management_decision") or []

    classification = str(brief.get("classification") or "PRELIMINARY_LEGAL_CHANGE")
    severity = str(brief.get("severity") or "medium").upper()
    company_name = str(brief.get("company_name") or "Your Company")
    doc_title = str(sec_a.get("document_title") or "Regulatory Update")
    is_prelim = bool(brief.get("preliminary"))

    if classification == "CONFIRMED_GAP_PRIORITY_ACTION" or severity == "CRITICAL":
        subject = f"[LexGOV AI] Critical Compliance Attention Required — {doc_title}"
        badge_bg, badge_fg, badge_border = "#FEE2E2", "#991B1B", "#FCA5A5"
    elif classification == "POTENTIAL_SOP_GAP_REVIEW":
        subject = "[LexGOV AI] Potential SOP Gap Identified — Management Review Required"
        badge_bg, badge_fg, badge_border = "#FEF3C7", "#92400E", "#FCD34D"
    elif classification == "VERIFIED_REGULATORY_CHANGE":
        subject = f"[LexGOV AI] Important Regulatory Change Affecting {company_name}"
        badge_bg, badge_fg, badge_border = "#E8F5F4", "#0D6E6E", "#99D1CE"
    elif classification == "MONITORING_FAILURE":
        subject = f"[LexGOV AI] Monitoring Source Unavailable — {doc_title}"
        badge_bg, badge_fg, badge_border = "#FEF3C7", "#92400E", "#FCD34D"
    else:
        subject = "[LexGOV AI] New Regulatory Publication — Review Recommended"
        badge_bg, badge_fg, badge_border = "#E8F5F4", "#0D6E6E", "#99D1CE"

    official_url = str(sec_a.get("official_source_url") or "")
    direct_url = str(sec_a.get("direct_document_url") or official_url)
    esc = html.escape

    prelim_banner = ""
    if is_prelim:
        prelim_banner = (
            '<div style="margin:0 0 16px;padding:12px 14px;background:#FEF3C7;border:1px solid #FCD34D;border-radius:8px;font-size:12px;color:#92400E;">'
            '<strong>PRELIMINARY NOTICE:</strong> This change has not yet completed human legal verification. Do not treat it as a confirmed violation or final statutory obligation.'
            '</div>'
        )

    facts_html = "".join(f'<li style="margin:0 0 4px;">{esc(str(f))}</li>' for f in (sec_c.get("profile_facts_used") or []))
    decisions_html = "".join(f'<li style="margin:0 0 4px;">{esc(str(d))}</li>' for d in sec_f)

    source_link_html = (
        f'<a href="{esc(official_url, quote=True)}" style="color:#0D6E6E;text-decoration:underline;">{esc(official_url)}</a>'
        if official_url
        else "Unavailable — verify directly with issuing authority"
    )
    direct_link_html = (
        f' &nbsp;|&nbsp; <a href="{esc(direct_url, quote=True)}" style="color:#0D6E6E;text-decoration:underline;">Direct Document</a>'
        if direct_url and direct_url != official_url
        else ""
    )

    sop_title_display = sec_d.get("matched_sop_name") or "No matching SOP retrieved"
    sop_sec_display = f" ({sec_d.get('sop_section')})" if sec_d.get("sop_section") else ""

    html_body = f"""<!DOCTYPE html>
<html lang="{'bn' if is_bn else 'en'}">
<body style="margin:0;padding:0;background-color:#F3F6F6;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif;color:#111827;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="padding:24px 12px;">
    <tr>
      <td align="center">
        <table role="presentation" width="640" cellspacing="0" cellpadding="0" style="max-width:640px;width:100%;background:#FFFFFF;border:1px solid #DCE5E4;border-radius:12px;overflow:hidden;">
          <tr>
            <td style="padding:20px 24px;background:#0D6E6E;color:#FFFFFF;">
              <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                <tr>
                  <td style="font-size:19px;font-weight:700;letter-spacing:-0.01em;">LexGOV AI <span style="font-weight:400;font-size:12px;opacity:0.9;">Regulatory Intelligence</span></td>
                  <td align="right"><span style="display:inline-block;padding:4px 10px;border-radius:9999px;font-size:11px;font-weight:700;background:{badge_bg};color:{badge_fg};border:1px solid {badge_border};">{esc(severity)}</span></td>
                </tr>
              </table>
            </td>
          </tr>
          <tr>
            <td style="padding:24px;">
              <p style="margin:0 0 6px;font-size:12px;color:#475569;">Prepared for: <strong style="color:#0F172A;">{esc(company_name)}</strong></p>
              <h1 style="margin:0 0 14px;font-size:18px;line-height:1.35;color:#0F172A;">{esc(doc_title)}</h1>
              {prelim_banner}

              <!-- Executive Summary (5 Quick Questions) -->
              <div style="background:#E8F5F4;border:1px solid #B6DFDC;border-radius:10px;padding:16px;margin-bottom:20px;">
                <p style="margin:0 0 8px;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.05em;color:#0D6E6E;">Executive Summary</p>
                <p style="margin:0 0 6px;font-size:13px;color:#134E4A;"><strong>What happened:</strong> {esc(str(sec_b.get('change_status', '')))} — {esc(str(sec_a.get('exact_provision', '')))}</p>
                <p style="margin:0 0 6px;font-size:13px;color:#134E4A;"><strong>Why it matters:</strong> {esc(str(sec_c.get('applicability_status', '')))}</p>
                <p style="margin:0 0 6px;font-size:13px;color:#134E4A;"><strong>Related SOP:</strong> {esc(str(sop_title_display))}{esc(str(sop_sec_display))}</p>
                <p style="margin:0 0 6px;font-size:13px;color:#134E4A;"><strong>Recommended action:</strong> {esc(str(sec_e.get('recommended_action', '')))}</p>
                <p style="margin:0;font-size:13px;color:#134E4A;"><strong>Official source:</strong> {source_link_html}{direct_link_html}</p>
              </div>

              <!-- A. Regulatory Update -->
              <div style="border:1px solid #E2E8F0;border-radius:8px;padding:14px 16px;margin-bottom:14px;">
                <h2 style="margin:0 0 8px;font-size:13px;font-weight:700;color:#0D6E6E;text-transform:uppercase;letter-spacing:0.04em;">A. Regulatory Update</h2>
                <p style="margin:0 0 4px;font-size:13px;color:#1E293B;"><strong>Document:</strong> {esc(doc_title)}</p>
                <p style="margin:0 0 4px;font-size:13px;color:#1E293B;"><strong>Number / SRO:</strong> {esc(str(sec_a.get('document_number', '')))} &nbsp;|&nbsp; <strong>Clause:</strong> {esc(str(sec_a.get('exact_provision', '')))}</p>
                <p style="margin:0 0 4px;font-size:13px;color:#1E293B;"><strong>Authority:</strong> {esc(str(sec_a.get('issuing_authority', '')))}</p>
                <p style="margin:0 0 4px;font-size:13px;color:#1E293B;"><strong>Published:</strong> {esc(str(sec_a.get('publication_date', '')))} &nbsp;|&nbsp; <strong>Effective:</strong> {esc(str(sec_a.get('effective_date', '')))}</p>
                <p style="margin:0;font-size:13px;color:#1E293B;"><strong>Verification Status:</strong> {esc(str(sec_a.get('verification_status', '')))}</p>
              </div>

              <!-- B. What Has Changed -->
              <div style="border:1px solid #E2E8F0;border-radius:8px;padding:14px 16px;margin-bottom:14px;">
                <h2 style="margin:0 0 8px;font-size:13px;font-weight:700;color:#0D6E6E;text-transform:uppercase;letter-spacing:0.04em;">B. What Has Changed?</h2>
                <p style="margin:0 0 6px;font-size:13px;color:#334155;"><strong>Previous:</strong> {esc(str(sec_b.get('previous_requirement', '')))}</p>
                <p style="margin:0;font-size:13px;color:#0F172A;"><strong>Current / Extracted:</strong> {esc(str(sec_b.get('new_requirement', '')))}</p>
              </div>

              <!-- C. Why This Matters -->
              <div style="border:1px solid #E2E8F0;border-radius:8px;padding:14px 16px;margin-bottom:14px;">
                <h2 style="margin:0 0 8px;font-size:13px;font-weight:700;color:#0D6E6E;text-transform:uppercase;letter-spacing:0.04em;">C. Why This Matters to {esc(company_name)}</h2>
                <p style="margin:0 0 6px;font-size:13px;color:#1E293B;"><strong>Applicability:</strong> {esc(str(sec_c.get('applicability_status', '')))}</p>
                <p style="margin:0 0 8px;font-size:13px;color:#334155;">{esc(str(sec_c.get('rationale', '')))}</p>
                <ul style="margin:0;padding-left:18px;font-size:12px;color:#475569;">{facts_html}</ul>
              </div>

              <!-- D. SOP Comparison -->
              <div style="border:1px solid #E2E8F0;border-radius:8px;padding:14px 16px;margin-bottom:14px;">
                <h2 style="margin:0 0 8px;font-size:13px;font-weight:700;color:#0D6E6E;text-transform:uppercase;letter-spacing:0.04em;">D. SOP Comparison</h2>
                <p style="margin:0 0 4px;font-size:13px;color:#1E293B;"><strong>Related SOP:</strong> {esc(str(sop_title_display))}{esc(str(sop_sec_display))}</p>
                <p style="margin:0 0 4px;font-size:13px;color:#334155;"><strong>Control Summary:</strong> {esc(str(sec_d.get('existing_control_summary', '')))}</p>
                <p style="margin:0 0 4px;font-size:13px;color:#334155;"><strong>Assessment:</strong> {esc(str(sec_d.get('identified_issue', '')))}</p>
                <p style="margin:0;font-size:11px;color:#64748B;">{esc(str(sec_d.get('review_note', '')))}</p>
              </div>

              <!-- E. Required Action -->
              <div style="border:1px solid #B6DFDC;background:#F8FCFC;border-radius:8px;padding:14px 16px;margin-bottom:14px;">
                <h2 style="margin:0 0 8px;font-size:13px;font-weight:700;color:#0D6E6E;text-transform:uppercase;letter-spacing:0.04em;">E. Required Company Action</h2>
                <p style="margin:0 0 4px;font-size:13px;color:#0F172A;"><strong>Action:</strong> {esc(str(sec_e.get('recommended_action', '')))}</p>
                <p style="margin:0 0 4px;font-size:13px;color:#334155;"><strong>Responsible Role:</strong> {esc(str(sec_e.get('responsible_role', '')))}</p>
                <p style="margin:0 0 4px;font-size:13px;color:#334155;"><strong>Evidence Needed:</strong> {esc(str(sec_e.get('required_evidence', '')))}</p>
                <p style="margin:0 0 4px;font-size:13px;color:#334155;"><strong>Statutory Deadline:</strong> {esc(str(sec_e.get('statutory_deadline', '')))}</p>
                <p style="margin:0 0 4px;font-size:13px;color:#334155;"><strong>Internal Target Deadline:</strong> {esc(str(sec_e.get('internal_target_deadline', '')))}</p>
                <p style="margin:0;font-size:13px;color:#334155;"><strong>Qualified Legal Review:</strong> {'Required' if sec_e.get('legal_review_required') else 'Recommended if operational impact is high'}</p>
              </div>

              <!-- F. Management Decision -->
              <div style="border:1px solid #E2E8F0;border-radius:8px;padding:14px 16px;margin-bottom:22px;">
                <h2 style="margin:0 0 8px;font-size:13px;font-weight:700;color:#0D6E6E;text-transform:uppercase;letter-spacing:0.04em;">F. Management Decision Required</h2>
                <ul style="margin:0;padding-left:18px;font-size:13px;color:#1E293B;">{decisions_html}</ul>
              </div>

              <a href="{esc(dashboard_url, quote=True)}" style="display:inline-block;background:#0D6E6E;color:#FFFFFF;padding:11px 20px;border-radius:8px;text-decoration:none;font-size:14px;font-weight:600;">Review Full Evidence in LexGOV AI</a>
            </td>
          </tr>
          <tr>
            <td style="padding:16px 24px;background:#F8FAFC;border-top:1px solid #E2E8F0;font-size:11px;line-height:1.5;color:#64748B;">
              Workspace: {esc(company_name)} &nbsp;|&nbsp; Automated regulatory intelligence assistance — not legal advice. Always verify statutory requirements against original government sources and qualified counsel.<br>
              <a href="{esc(prefs_url, quote=True)}" style="color:#0D6E6E;text-decoration:none;font-weight:600;">Manage Email Notification Preferences</a>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""

    plain_body = (
        f"{subject}\n"
        f"Prepared for: {company_name}\n"
        f"Severity: {severity} | Classification: {classification}\n"
        f"{'PRELIMINARY: Human legal verification still required.\n' if is_prelim else ''}\n"
        f"A. REGULATORY UPDATE\n"
        f"Document: {doc_title}\n"
        f"Number/SRO: {sec_a.get('document_number')} | Provision: {sec_a.get('exact_provision')}\n"
        f"Authority: {sec_a.get('issuing_authority')}\n"
        f"Published: {sec_a.get('publication_date')} | Effective: {sec_a.get('effective_date')}\n"
        f"Official Source: {official_url}\n\n"
        f"B. WHAT HAS CHANGED\n"
        f"Previous: {sec_b.get('previous_requirement')}\n"
        f"Current: {sec_b.get('new_requirement')}\n\n"
        f"C. WHY THIS MATTERS TO {company_name}\n"
        f"Applicability: {sec_c.get('applicability_status')}\n"
        f"{sec_c.get('rationale')}\n\n"
        f"D. SOP COMPARISON\n"
        f"Related SOP: {sop_title_display}{sop_sec_display}\n"
        f"Control Summary: {sec_d.get('existing_control_summary')}\n"
        f"Assessment: {sec_d.get('identified_issue')}\n\n"
        f"E. REQUIRED COMPANY ACTION\n"
        f"Action: {sec_e.get('recommended_action')}\n"
        f"Responsible Role: {sec_e.get('responsible_role')}\n"
        f"Evidence Needed: {sec_e.get('required_evidence')}\n"
        f"Statutory Deadline: {sec_e.get('statutory_deadline')}\n"
        f"Internal Target Deadline: {sec_e.get('internal_target_deadline')}\n\n"
        f"F. MANAGEMENT DECISION REQUIRED\n"
        + "\n".join(f"- {d}" for d in sec_f)
        + f"\n\nDashboard: {dashboard_url}\nPreferences: {prefs_url}\n"
    )

    return {
        "subject": subject,
        "body": plain_body,
        "html_body": html_body,
        "dashboard_url": dashboard_url,
    }


# ---------------------------------------------------------------------------
# Phase 7 — Workspace-Isolated Automatic Dispatch
# ---------------------------------------------------------------------------

def dispatch_regulatory_intelligence_alert(
    db: Database,
    workspace_id: str,
    *,
    provision_id: str | None = None,
    source_id: str | None = None,
    trigger_event: str = "regulatory_update",
    change_summary: str | None = None,
    version_hash: str | None = None,
    email_adapter: EmailChannelAdapter | None = None,
) -> dict[str, Any]:
    """Evaluates eligibility, builds company+SOP email brief, and sends to verified workspace recipients."""
    brief = build_regulatory_email_brief(
        db,
        workspace_id,
        provision_id=provision_id,
        source_id=source_id,
        change_summary=change_summary,
    )
    if not brief.get("eligible"):
        return {
            "dispatched": 0,
            "skipped": 0,
            "classification": brief.get("classification"),
            "reason": brief.get("reason"),
            "deliveries": [],
        }

    severity = str(brief.get("severity") or "medium").lower()
    is_critical = severity == "critical"
    category = brief.get("category")
    recipients = db.list_verified_workspace_recipients(
        workspace_id,
        category=category,
        is_critical=is_critical,
    )
    if not recipients:
        return {
            "dispatched": 0,
            "skipped": 0,
            "classification": brief.get("classification"),
            "reason": "No verified company email recipients registered for this category.",
            "deliveries": [],
        }

    adapter = email_adapter or EmailChannelAdapter()
    rendered = render_regulatory_intelligence_email(brief, locale="en")
    target_key = provision_id or source_id or "general"
    ver = version_hash or "v1"

    alert_event = db.create_alert_event(
        workspace_id=workspace_id,
        event_type=trigger_event,
        severity=severity,
        entity_type="provision" if provision_id else "regulation_source",
        entity_id=target_key,
        version_hash=ver,
        payload={
            "company_name": brief["company_name"],
            "classification": brief["classification"],
            "related_regulation": brief["related_regulation"],
            "related_sop": brief["related_sop"],
            "link": brief["dashboard_link"],
            "brief": brief,
        },
    )

    deliveries: list[dict[str, Any]] = []
    skipped = 0
    for rec in recipients:
        rec_id = rec["id"]
        rec_email = rec["email"]
        idem_key = f"reg_intel:{workspace_id}:{target_key}:{ver}:{rec_id}"

        existing = db.get_alert_by_idempotency_key(idem_key)
        if existing:
            skipped += 1
            continue

        # Ensure FK-safe recipient user_id (workspace owner/admin fallback for alert row)
        members = db.list_workspace_members(workspace_id)
        owner_uid = members[0]["user_id"] if members else (rec.get("created_by") or "system")

        alert_rec = db.create_alert(
            alert_event_id=alert_event["id"],
            workspace_id=workspace_id,
            recipient_user_id=owner_uid,
            status="pending",
            ack_required=is_critical,
            idempotency_key=idem_key,
        )

        # QUEUED -> SENDING -> SENT / FAILED
        del_row = db.create_alert_delivery(
            alert_id=alert_rec["id"],
            channel="email",
            provider=adapter.provider.provider_name if not adapter.use_mock else "mock_email",
            status="queued",
            attempt=1,
            recipient_email=rec_email,
            subject=rendered["subject"],
            related_regulation=brief["related_regulation"],
            related_company=brief["related_company"],
            related_sop=brief["related_sop"],
        )
        db.update_alert_delivery(del_row["id"], "sending")

        res = adapter.send(
            alert_id=alert_rec["id"],
            recipient_address=rec_email,
            subject=rendered["subject"],
            body=rendered["body"],
            metadata={
                "html_body": rendered["html_body"],
                "idempotency_key": idem_key,
                "workspace_id": workspace_id,
            },
        )
        res_status = str(res.get("status") or "failed")
        db.update_alert_delivery(
            del_row["id"],
            status=res_status,
            provider_message_id=res.get("provider_message_id"),
            error_code=res.get("error") or res.get("error_code"),
        )
        db.update_alert_status(
            alert_rec["id"],
            "sent" if res_status in ("sent", "smtp_accepted") else "failed",
        )

        db.log_legal_audit(
            event_type="regulatory_intelligence_email_" + res_status,
            entity_type="alert",
            entity_id=alert_rec["id"],
            workspace_id=workspace_id,
            actor_id=owner_uid,
            verification_status=res_status,
            details={
                "classification": brief["classification"],
                "provider": res.get("provider"),
                "provider_message_id": res.get("provider_message_id"),
                "masked_recipient": mask_email_address(rec_email),
                "related_regulation": brief["related_regulation"],
                "related_sop": brief["related_sop"],
                "error_code": res.get("error_code"),
                "retryable": bool(res.get("retryable")),
            },
        )

        if res_status == "failed" and res.get("retryable"):
            run_at = (db._fetchone("SELECT datetime('now', '+60 seconds') as ts") or {}).get("ts") or utcnow()
            db.enqueue_job(
                job_type="alert.deliver",
                payload={"alert_id": alert_rec["id"], "attempt": 2, "recipient_email": rec_email},
                run_at=run_at,
                idempotency_key=f"reg_intel_retry:{alert_rec['id']}:2",
            )

        deliveries.append({
            "alert_id": alert_rec["id"],
            "delivery_id": del_row["id"],
            "recipient_masked": mask_email_address(rec_email),
            "status": res_status,
            "provider": res.get("provider"),
            "provider_message_id": res.get("provider_message_id"),
            "error": res.get("error"),
            "error_code": res.get("error_code"),
            "subject": rendered["subject"],
            "classification": brief["classification"],
        })

    return {
        "dispatched": len(deliveries),
        "skipped": skipped,
        "classification": brief["classification"],
        "related_regulation": brief["related_regulation"],
        "related_sop": brief["related_sop"],
        "deliveries": deliveries,
    }
