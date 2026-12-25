"""Regulatory Intelligence & Compliance Impact Center Engine.

Reuses the existing source monitoring engine (`source_monitoring.py`), legal integrity
engine (`legal_integrity.py`), SQLite registries (`regulation_sources`, `regulation_versions`,
`regulatory_changes`, `laws`, `law_sections`, `company_profiles`, `documents`, `legal_audit_logs`)
to answer the 7 core compliance questions and assemble both the 6-section card model (A–F)
and the 15-section regulatory dossier.

Strict Accuracy, Provenance & Anti-Contamination Rules:
- Exact legal text is ALWAYS stored and returned separately from AI/plain-language explanations.
- Hypothetical/sample records (`is_sample=1`) MUST display DEMO / HYPOTHETICAL prominently and
  NEVER present sample wording as verified statutory requirements, NEVER produce confirmed
  findings, and NEVER generate real-world compliance corrective actions.
- Source-specific authority, portal URL, terminology, and recommendations strictly derive from
  each source's own record (`source_id`, `regulation_id`/`document_id`, `provision_id`, `obligation_id`).
  Cross-source contamination (e.g., NBR VAT SRO text inside a Labour Act card) is rejected.
- Distinguishes Official Source Portal, Specific Legal Document, Exact Legal Provision,
  Benchmark/Demo Reference, and Retrieved Document Title. Never treats a portal index as a
  specific Act, SRO, or Gazette document.
- Every displayed statutory requirement MUST carry exact document identity, section/rule/clause,
  official URL, supporting text, version, and legal verification status — otherwise returns:
  "Legal requirement not yet verified — professional review required."
- Never invents legal deadlines, penalties, entitlements, or "100% legally compliant" claims.
"""

from __future__ import annotations

import difflib
import json
import re
from typing import Any

from rapidfuzz import fuzz

from .documents import chunk_text
from .legal_integrity import extract_deadlines, extract_penalties, is_official_bd_url
from .source_monitoring import SOURCE_IDENTITY_RULES

UNVERIFIED_REQUIREMENT_MSG = "Legal requirement not yet verified — professional review required."

# Practical Bangladesh manufacturing SME roles (no bloated enterprise department assumptions).
SME_ROLES: dict[str, dict[str, str]] = {
    "tax_vat": {
        "responsible": "Accountant",
        "reviewer": "Compliance Coordinator",
        "approver": "Managing Director / Owner",
        "closure": "Managing Director / Owner + External Legal Counsel (for statutory filings)",
    },
    "labour_hr": {
        "responsible": "Admin & HR Officer",
        "reviewer": "Compliance Coordinator",
        "approver": "Managing Director / Owner",
        "closure": "Managing Director / Owner",
    },
    "production_safety": {
        "responsible": "Production Manager",
        "reviewer": "Quality Supervisor",
        "approver": "Managing Director / Owner",
        "closure": "Compliance Coordinator + Managing Director / Owner",
    },
    "warehouse_trade": {
        "responsible": "Warehouse Officer",
        "reviewer": "Sales & Procurement Officer",
        "approver": "Managing Director / Owner",
        "closure": "Compliance Coordinator",
    },
    "general": {
        "responsible": "Compliance Coordinator",
        "reviewer": "Admin & HR Officer",
        "approver": "Managing Director / Owner",
        "closure": "Managing Director / Owner + External Legal Counsel",
    },
}

# Domain concept clusters for semantic SOP mapping (beyond exact single-keyword matching).
_CONCEPT_CLUSTERS: dict[str, tuple[str, ...]] = {
    "vat_filing": (
        "vat", "mushak", "return", "filing", "invoice", "vds", "withholding", "tax period", "nbr", "sro", "taxable", "chalan", "challan",
        "মূসক", "ভ্যাট", "এস.আর.ও", "এসআরও", "সারচার্জ", "দাখিলপত্র", "চালান",
    ),
    "income_tax": (
        "income tax", "tds", "tax deduction", "disallowance", "banking channel", "mfs", "e-tax", "assessment", "books of accounts", "return", "audit", "retention",
        "আয়কর", "কর", "অধ্যাদেশ", "উৎসে কর",
    ),
    "labour_employment": (
        "labour", "labor", "worker", "employee", "overtime", "working hours", "maternity", "leave", "grievance", "appointment", "wage", "salary", "safety", "fire", "factory", "hr",
        "শ্রমিক", "নিয়োগপত্র", "পরিচয়পত্র", "প্রসূতি", "মাতৃত্ব", "অভিযোগ", "কর্মঘণ্টা", "দৈনিক", "অধিকাল", "সেফটি", "নিরাপত্তা", "মজুরী", "ছুটি", "চাকুরী", "প্রতিষ্ঠান",
    ),
    "company_governance": (
        "company", "director", "shareholder", "incorporation", "registration", "annual general meeting", "memorandum", "articles", "registrar", "companies act",
    ),
    "recordkeeping": (
        "record", "register", "retention", "books", "archive", "ledger", "years", "document control", "evidence",
        "রেজিস্টার", "সার্ভিস বহি", "হিসাব", "নথি", "সংরক্ষণ",
    ),
    "governance_approval": (
        "approval", "sign-off", "designated officer", "director", "board", "authority", "responsibility", "compliance officer", "owner",
        "মালিক", "অনুমোদন", "কর্তৃপক্ষ", "প্রজ্ঞাপন",
    ),
}

# Strict cross-source forbidden terms per source domain (prevents cross-source contamination).
_CROSS_SOURCE_FORBIDDEN_TERMS: dict[str, tuple[str, ...]] = {
    "labour": ("nbr.gov.bd", "vat sro", "mushak", "income tax act", "e-tax portal", "vat filing officer"),
    "income_tax": ("bdlaws.minlaw.gov.bd/act-952", "maternity benefit", "labour act", "labor act", "vat sro", "mushak"),
    "vat": ("bdlaws.minlaw.gov.bd/act-952", "maternity benefit", "labour act", "labor act", "income tax act 2023", "section 166"),
}

_CITATION_SECTION_RE = re.compile(
    r"\b(?:Section|Rule|Clause|Article|SRO|S\.R\.O\.|ধারা|বিধি)\s*[\d০-৯]+(?:\.[\d০-৯]+)*(?:\([a-zA-Z0-9]+\))*",
    re.IGNORECASE,
)


def _select_role_pack(domain_hint: str) -> dict[str, str]:
    low = (domain_hint or "").lower()
    if any(k in low for k in ("vat", "tax", "mushak", "income", "finance", "accounting")):
        return SME_ROLES["tax_vat"]
    if any(k in low for k in ("labour", "labor", "hr", "human resources", "worker", "maternity", "leave")):
        return SME_ROLES["labour_hr"]
    if any(k in low for k in ("safety", "fire", "environment", "factory", "production", "manufacturing")):
        return SME_ROLES["production_safety"]
    if any(k in low for k in ("customs", "import", "export", "warehouse", "logistics", "freight")):
        return SME_ROLES["warehouse_trade"]
    return SME_ROLES["general"]


def _detect_source_domain(source: dict[str, Any], regulation: dict[str, Any]) -> str:
    blob = f"{source.get('id', '')} {source.get('name', '')} {regulation.get('id', '')} {regulation.get('title', '')} {regulation.get('sector', '')}".lower()
    if any(k in blob for k in ("labour", "labor", "act-952", "maternity", "worker")):
        return "labour"
    if any(k in blob for k in ("income tax", "income-tax", "tax-act")):
        return "income_tax"
    if any(k in blob for k in ("vat", "mushak", "vat-sro")):
        return "vat"
    return "general"


def _source_doc_kind_label(domain: str, is_portal_index: bool) -> str:
    if is_portal_index:
        if domain == "vat":
            return "VAT SRO document on the official portal"
        if domain == "income_tax":
            return "Income Tax Act / amending enactment on the official portal"
        return "specific official statutory document on the portal"
    if domain == "labour":
        return "enacted Act / Gazette amendment text"
    if domain == "income_tax":
        return "enacted Income Tax Act / Finance Act text"
    if domain == "vat":
        return "official SRO / VAT & SD Act text"
    return "official statutory document"


def _detect_concepts(text: str) -> set[str]:
    low = (text or "").lower()
    hits: set[str] = set()
    for concept, terms in _CONCEPT_CLUSTERS.items():
        if any(t in low for t in terms):
            hits.add(concept)
    return hits


def _extract_citation_label(text: str) -> str | None:
    m = _CITATION_SECTION_RE.search(text or "")
    return m.group(0).strip() if m else None


def _has_cross_source_contamination(domain: str, text: str) -> list[str]:
    forbidden = _CROSS_SOURCE_FORBIDDEN_TERMS.get(domain, ())
    low = (text or "").lower()
    return [term for term in forbidden if term in low]


def validate_source_relationships(
    *,
    source: dict[str, Any],
    regulation: dict[str, Any],
    latest_ver: dict[str, Any] | None,
    latest_change: dict[str, Any] | None,
    matched_law: dict[str, Any] | None,
    candidate_texts: list[str],
) -> dict[str, Any]:
    """Strict source_id, document_id, provision_id, and obligation_id relationship validator.

    Detects and rejects unrelated cross-source recommendations or mismatched links.
    """
    issues: list[str] = []
    source_id = str(source.get("id") or "")
    source_reg_id = str(source.get("regulation_id") or "")
    reg_id = str(regulation.get("id") or "")
    domain = _detect_source_domain(source, regulation)

    if source_reg_id and reg_id and source_reg_id != reg_id:
        issues.append(
            f"source_id '{source_id}' points to regulation_id '{source_reg_id}', "
            f"which does not match linked record '{reg_id}'."
        )

    if latest_ver and latest_ver.get("regulation_id") and reg_id and str(latest_ver["regulation_id"]) != reg_id:
        issues.append(
            f"Version document_id '{latest_ver['regulation_id']}' does not match regulation_id '{reg_id}'."
        )

    if latest_change and latest_change.get("regulation_id") and reg_id and str(latest_change["regulation_id"]) != reg_id:
        issues.append(
            f"Regulatory change regulation_id '{latest_change['regulation_id']}' does not match '{reg_id}'."
        )

    if matched_law:
        law_blob = f"{matched_law.get('canonical_title_en', '')} {matched_law.get('canonical_title_bn', '')}"
        bad_law_terms = _has_cross_source_contamination(domain, law_blob)
        if bad_law_terms:
            issues.append(
                f"Matched law '{matched_law.get('canonical_title_en')}' rejected due to cross-source terms: {', '.join(bad_law_terms)}."
            )

    contaminated_terms: set[str] = set()
    for txt in candidate_texts:
        hits = _has_cross_source_contamination(domain, txt)
        if hits:
            contaminated_terms.update(hits)
    if contaminated_terms:
        issues.append(
            f"Cross-source intelligence contamination detected for domain '{domain}' "
            f"(foreign reference(s): {', '.join(sorted(contaminated_terms))})."
        )

    return {
        "valid": len(issues) == 0,
        "source_id": source_id,
        "document_id": reg_id or None,
        "matched_law_id": matched_law.get("id") if (matched_law and not any("Matched law" in i for i in issues)) else None,
        "domain": domain,
        "issues": issues,
        "contaminated_terms": sorted(contaminated_terms),
    }


def filter_cross_source_text(domain: str, text: str) -> tuple[str, bool]:
    """Strips/rejects text containing foreign source references; returns (safe_text, was_rejected)."""
    hits = _has_cross_source_contamination(domain, text)
    if hits:
        return (
            f"Cross-source reference rejected ({', '.join(hits)}) — verify directly against this source's official record.",
            True,
        )
    return text, False


def _extract_matching_law(db: Any, source: dict[str, Any], regulation: dict[str, Any]) -> tuple[dict[str, Any] | None, list[dict[str, Any]], str | None]:
    """Finds the best-matching statutory record in the local `laws` library, rejecting cross-source matches."""
    if db is None:
        return None, [], None
    try:
        laws = db.list_laws(limit=100)
    except Exception:
        return None, [], None

    domain = _detect_source_domain(source, regulation)
    target = f"{source.get('name', '')} {regulation.get('title', '')}".lower()
    best_law: dict[str, Any] | None = None
    best_score = 0.0
    for law in laws:
        title_en = str(law.get("canonical_title_en") or "").lower()
        title_bn = str(law.get("canonical_title_bn") or "").lower()
        if _has_cross_source_contamination(domain, f"{title_en} {title_bn}"):
            continue
        score = max(
            float(fuzz.token_set_ratio(target, title_en)) if title_en else 0.0,
            float(fuzz.partial_ratio(title_bn, target)) if title_bn else 0.0,
        )
        if score > best_score and score >= 65.0:
            best_score = score
            best_law = law

    if not best_law:
        return None, [], None

    try:
        cur_ver = db.get_current_law_version(best_law["id"])
        sections = db.list_law_sections(cur_ver["id"]) if cur_ver else []
        direct_url = cur_ver.get("source_url") if cur_ver else None
        return best_law, sections, direct_url
    except Exception:
        return best_law, [], None


def _compute_version_diff(prev_text: str, curr_text: str) -> list[dict[str, str]]:
    a = (prev_text or "").splitlines()
    b = (curr_text or "").splitlines()
    out: list[dict[str, str]] = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        for line in a[i1:i2]:
            if line.strip():
                out.append({"op": "removed", "text": line.strip()})
        for line in b[j1:j2]:
            if line.strip():
                out.append({"op": "added", "text": line.strip()})
    return out[:60]


def _extract_raw_obligations(latest_change: dict[str, Any] | None, version_text: str) -> list[str]:
    obs: list[str] = []
    if latest_change and latest_change.get("obligations"):
        raw = latest_change["obligations"]
        if isinstance(raw, list):
            obs = [str(o).strip() for o in raw if str(o).strip()]
        elif isinstance(raw, str):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    obs = [str(o).strip() for o in parsed if str(o).strip()]
            except Exception:
                obs = [raw.strip()] if raw.strip() else []

    if not obs and version_text:
        for line in version_text.splitlines():
            clean = line.strip()
            if len(clean) >= 25 and any(k in clean.lower() for k in ("shall ", "must ", "required", "mandatory", "entitled")):
                obs.append(clean[:240])
            if len(obs) >= 5:
                break
    return obs


def _verify_citation_backed_requirement(
    *,
    is_sample: bool,
    is_portal_index: bool,
    has_mismatch: bool,
    document_identity: str | None,
    section_citation: str | None,
    official_url: str | None,
    supporting_text: str,
    version_label: str | None,
    legal_status: str,
    auth_status: str,
) -> dict[str, Any]:
    """Determines whether a statutory requirement meets ALL 6 citation-backed proof checks."""
    missing_fields: list[str] = []
    if is_sample:
        missing_fields.append("Authoritative enacted record (currently DEMO / HYPOTHETICAL is_sample=1)")
    if is_portal_index and not document_identity:
        missing_fields.append("Specific legal document (source URL is a portal index, not an individual Act/SRO/Gazette)")
    if has_mismatch:
        missing_fields.append("Valid official URL matching the target legal instrument (mismatch detected)")
    if not document_identity:
        missing_fields.append("Exact document identity")
    if not section_citation:
        missing_fields.append("Section / rule / clause number")
    if not official_url or not is_official_bd_url(official_url):
        missing_fields.append("Original official Bangladesh government URL")
    if not supporting_text or len(supporting_text.strip()) < 20:
        missing_fields.append("Supporting legal text extract")
    if not version_label:
        missing_fields.append("Document / enactment version")
    if auth_status != "VERIFIED" or legal_status not in ("IN_FORCE", "AMENDED"):
        missing_fields.append(f"Verified legal status (authenticity={auth_status}, legal_status={legal_status})")

    verified = len(missing_fields) == 0
    return {
        "is_verified": verified,
        "display_text": supporting_text[:500] if verified else UNVERIFIED_REQUIREMENT_MSG,
        "status": "VERIFIED" if verified else "LEGAL_VERIFICATION_REQUIRED",
        "missing_fields": missing_fields,
        "document_identity": document_identity if not is_sample else None,
        "section_citation": section_citation if not is_sample else None,
        "official_url": official_url,
        "version": version_label if not is_sample else None,
    }


def _assess_applicability(
    company: dict[str, Any] | None,
    regulation: dict[str, Any],
    source: dict[str, Any],
    is_sample: bool,
    has_mismatch: bool,
    is_portal_index: bool,
    authority: str,
) -> dict[str, Any]:
    """Evaluates company-specific applicability strictly from the company profile & source's own domain."""
    if has_mismatch:
        return {
            "classification": "LEGAL VERIFICATION REQUIRED",
            "rationale": (
                "Source-document identity mismatch was detected during monitoring; applicability cannot be "
                "determined until the URL maps to the correct official legal instrument."
            ),
            "supporting_facts": [f"Mismatch error: {source.get('last_error')}"],
            "missing_company_inputs": ["Verified official legal instrument URL"],
        }

    if is_sample:
        reg_label = str(regulation.get("title") or source.get("name") or "this instrument")
        comp_label = f" for {company.get('company_name')}" if company and company.get("company_name") else ""
        return {
            "classification": "LEGAL VERIFICATION REQUIRED",
            "rationale": (
                f"DEMO / HYPOTHETICAL record: '{reg_label}' is seeded sample data (is_sample=1) and cannot "
                f"establish real statutory applicability{comp_label}. Verify directly with {authority} "
                f"at {source.get('url') or 'the official government portal'}."
            ),
            "supporting_facts": [
                "Seeded sample/hypothetical benchmark (is_sample=1) — not verified law.",
                f"Official authority: {authority}",
                f"Configured URL ({'portal index' if is_portal_index else 'document page'}): {source.get('url') or 'Unavailable'}",
                *(
                    [f"Company: {company.get('company_name')} ({company.get('industry') or 'Unspecified'})"]
                    if company
                    else []
                ),
            ],
            "missing_company_inputs": [
                "Verified specific official Act/SRO/Gazette document, provision & effective date",
                "Company registration, licenses & operational scope",
                "Employee headcount & sector classification",
            ],
        }

    if is_portal_index:
        return {
            "classification": "LEGAL VERIFICATION REQUIRED",
            "rationale": (
                f"'{source.get('url')}' is an official portal index page for {authority}, not a specific Act, SRO, or "
                "Gazette document. Select and verify a specific statutory instrument before assessing applicability."
            ),
            "supporting_facts": [f"Portal authority: {authority}", f"Portal URL: {source.get('url')}"],
            "missing_company_inputs": ["Specific statutory document & clause number from this portal"],
        }

    if not company:
        return {
            "classification": "POTENTIALLY APPLICABLE — FURTHER VERIFICATION REQUIRED",
            "rationale": (
                "No company profile is attached to this workspace yet. Create a company profile (industry, employee count, "
                "licenses, import/export activity) to compute tailored applicability."
            ),
            "supporting_facts": [f"Regulation sector scope: {regulation.get('sector') or 'General'}"],
            "missing_company_inputs": [
                "Business type & industry",
                "Employee count & workforce categories",
                "Factory/establishment locations",
                "Active licenses & import/export activities",
            ],
        }

    comp_name = str(company.get("company_name") or "Company")
    industry = str(company.get("industry") or "")
    country = str(company.get("country") or "Bangladesh")
    desc = str(company.get("description") or "")
    comp_blob = f"{industry} {desc}".lower()
    domain = _detect_source_domain(source, regulation)

    supporting: list[str] = [
        f"Company: {comp_name}",
        f"Industry: {industry or 'Unspecified'}",
        f"Jurisdiction: {country}",
    ]
    missing: list[str] = [
        "Verified employee count & worker classification",
        "Specific trade/factory/environmental licenses held",
        "Product category & import/export volume",
    ]

    if "bangladesh" not in country.lower():
        return {
            "classification": "NOT APPLICABLE — REASON DOCUMENTED",
            "rationale": (
                f"Workspace jurisdiction is '{country}', whereas this source monitors Bangladesh statutory instruments."
            ),
            "supporting_facts": supporting,
            "missing_company_inputs": [],
        }

    if domain in ("tax", "income_tax", "vat"):
        supporting.append(f"Corporate obligations under {authority} depend on registration, turnover, and transaction channels.")
        return {
            "classification": "POTENTIALLY APPLICABLE — FURTHER VERIFICATION REQUIRED",
            "rationale": (
                f"{comp_name} operates in '{industry or 'Bangladesh commercial sector'}' inside Bangladesh. "
                f"Statutory rules issued by {authority} may apply depending on registration and activities."
            ),
            "supporting_facts": supporting,
            "missing_company_inputs": missing + ["BIN / TIN registration status", "Annual turnover threshold"],
        }

    if domain == "labour":
        is_mfg_or_ops = any(k in comp_blob for k in ("manufactur", "factory", "consumer", "product", "logistics", "warehouse", "industrial", "trade"))
        supporting.append(
            "Sector profile aligns with commercial/industrial establishments covered by Bangladesh labour law."
            if is_mfg_or_ops
            else "Commercial establishments may fall under Bangladesh labour law depending on employee count and role."
        )
        return {
            "classification": "POTENTIALLY APPLICABLE — FURTHER VERIFICATION REQUIRED",
            "rationale": (
                f"{comp_name} ({industry}) operates in Bangladesh where Bangladesh Labour Act, 2006 generally applies "
                "to commercial/industrial establishments, subject to specific statutory exclusions and workforce size."
            ),
            "supporting_facts": supporting,
            "missing_company_inputs": missing + ["Exact permanent vs contractual worker headcount"],
        }

    return {
        "classification": "POTENTIALLY APPLICABLE — FURTHER VERIFICATION REQUIRED",
        "rationale": (
            f"Manual applicability verification is required to confirm whether this instrument governs {comp_name} ({industry})."
        ),
        "supporting_facts": supporting,
        "missing_company_inputs": missing,
    }


def _map_sops_to_obligations(
    obligations: list[dict[str, Any]],
    documents: list[dict[str, Any]],
    role_pack: dict[str, str],
    *,
    is_sample: bool,
) -> list[dict[str, Any]]:
    """Semantic + concept-cluster SOP mapping strictly tied to each obligation_id.

    Never presents mappings against `is_sample=1` obligations as statutory compliance findings.
    """
    if not documents or not obligations:
        return []

    mappings: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()

    for obl in obligations:
        ob_id = obl["obligation_id"]
        ob_text = obl["text"]
        ob_concepts = _detect_concepts(ob_text)
        best_hits: list[tuple[float, dict[str, Any], Any, list[str]]] = []

        for doc in documents:
            doc_text = str(doc.get("text") or "")
            for chunk in chunk_text(doc_text):
                c_text = f"{chunk.section}\n{chunk.text}"
                sim = float(fuzz.token_set_ratio(ob_text.lower(), c_text.lower()))
                ch_concepts = _detect_concepts(c_text)
                shared = sorted(ob_concepts & ch_concepts)
                combined_score = sim * 0.65 + (min(len(shared), 3) * 14.0)
                if combined_score >= 42.0 or len(shared) >= 2:
                    best_hits.append((combined_score, doc, chunk, shared))

        best_hits.sort(key=lambda x: x[0], reverse=True)
        for score, doc, chunk, shared in best_hits[:2]:
            key = (str(doc.get("id")), chunk.section, ob_id)
            if key in seen:
                continue
            seen.add(key)

            low_chunk = chunk.text.lower()
            has_control = any(k in low_chunk for k in ("shall ", "must ", "approve", "review", "verify", "submit", "register", "form ", "log ", "record"))
            reason_parts = []
            if shared:
                reason_parts.append(f"Shares compliance domain concept(s): {', '.join(shared).replace('_', ' ')}")
            reason_parts.append(f"Semantic text similarity score: {round(min(score, 99.0))}%")

            mappings.append({
                "mapping_id": f"MAP-{len(mappings) + 1:03d}",
                "obligation_id": ob_id,
                "provision_id": obl.get("provision_id"),
                "legal_requirement": UNVERIFIED_REQUIREMENT_MSG if is_sample else ob_text,
                "sop_id": doc.get("id"),
                "sop_name": doc.get("filename"),
                "sop_section": chunk.section,
                "procedure_excerpt": chunk.text[:320].strip(),
                "existing_control": (
                    f"Existing control language detected in '{chunk.section}' (requires verification against official provision)."
                    if has_control
                    else "Topic referenced, but explicit control procedure/owner wording was not detected."
                ),
                "required_action": (
                    f"Wait for official statutory verification before modifying '{chunk.section}' in {doc.get('filename')}."
                    if is_sample
                    else f"Compare '{chunk.section}' in {doc.get('filename')} line-by-line against {ob_id} and update procedure/evidence records if any gap is confirmed."
                ),
                "why_related": "; ".join(reason_parts) + ". Note: a related SOP does NOT automatically mean a violation exists.",
                "responsible_role": role_pack["responsible"],
                "mapping_confidence": round(min(score / 100.0, 0.95), 2),
                "has_explicit_control": has_control,
                "mapped_to_sample": is_sample,
            })

    return mappings[:12]


def _detect_vulnerabilities(
    *,
    source: dict[str, Any],
    regulation: dict[str, Any],
    obligations: list[dict[str, Any]],
    documents: list[dict[str, Any]],
    mappings: list[dict[str, Any]],
    role_pack: dict[str, str],
    domain: str,
    authority: str,
    is_sample: bool,
    is_portal_index: bool,
    has_mismatch: bool,
    relationship_check: dict[str, Any],
    req_verification: dict[str, Any],
) -> list[dict[str, Any]]:
    """Produces unique, evidence-backed finding records — strictly source-specific.

    - Never creates CONFIRMED GAP findings from hypothetical `is_sample=1` records.
    - Never references NBR/SRO inside Labour Act or Income Tax records.
    """
    vulns: list[dict[str, Any]] = []
    src_id = str(source.get("id") or "src")
    src_url = str(source.get("url") or "")
    reg_title = str(regulation.get("title") or source.get("name") or "Regulation")
    doc_kind_label = _source_doc_kind_label(domain, is_portal_index)

    def add_finding(
        *,
        title: str,
        description: str,
        category: str,
        severity: str,
        severity_rationale: str,
        finding_classification: str,
        status: str,
        why_identified: str,
        evidence_reviewed: str,
        missing_evidence: str,
        business_impact: str,
        legal_exposure: str,
        recommended_action: str,
        sop_id: str | None = None,
        sop_name: str | None = None,
        procedure_step: str | None = None,
        provision: str = "Not yet verified — section/clause required",
        is_verification_only: bool = False,
    ) -> None:
        fid = f"FND-{src_id[:12].upper()}-{len(vulns) + 1:03d}"
        sop_and_sec = f"{sop_name} — {procedure_step}" if (sop_name and procedure_step) else (procedure_step or "No SOP section mapped")
        vulns.append({
            "vulnerability_id": fid,
            "finding_id": fid,
            "source_id": src_id,
            "document_id": regulation.get("id"),
            "title": title,
            "description": description,
            "category": category,
            "severity": severity,
            "severity_rationale": severity_rationale,
            "finding_classification": finding_classification,
            "related_regulatory_source": f"{source.get('name')} ({src_url})" if src_url else str(source.get("name")),
            "affected_provision": provision,
            "related_legal_provision": provision,
            "related_sop_id": sop_id,
            "affected_sop_and_section": sop_and_sec,
            "related_procedure_step": procedure_step or "Not yet mapped",
            "evidence_reviewed": evidence_reviewed,
            "missing_evidence": missing_evidence,
            "why_identified": why_identified,
            "business_impact": business_impact,
            "legal_exposure": legal_exposure,
            "recommended_action": recommended_action,
            "responsible_role": role_pack["responsible"],
            "reviewer": role_pack["reviewer"],
            "deadline_type": "unspecified",
            "target_date": None,
            "verification_method": "Official document inspection & qualified legal counsel review",
            "status": status,
            "is_verification_only": is_verification_only,
        })

    if not relationship_check["valid"]:
        add_finding(
            title="Cross-source or relationship integrity error detected",
            description=" ".join(relationship_check["issues"]),
            category="Data integrity / provenance",
            severity="high",
            severity_rationale="Cross-source contamination can attribute rules from one authority/law to an unrelated statute.",
            finding_classification="DATA INTEGRITY DEFECT",
            status="LEGAL REVIEW REQUIRED",
            why_identified="Strict source_id/document_id/domain relationship validation flagged foreign references.",
            evidence_reviewed=f"Source '{src_id}' linked to '{regulation.get('id')}' ({domain}).",
            missing_evidence="Verified source-specific statutory text and recommendations free of foreign-law contamination.",
            business_impact="Staff could follow guidance intended for a completely different regulation.",
            legal_exposure="High risk of misdirected compliance efforts until contamination is cleared.",
            recommended_action=f"Remove foreign-source references and verify '{reg_title}' strictly against {authority} ({src_url}).",
            is_verification_only=True,
        )

    if has_mismatch:
        add_finding(
            title="Source-document URL mismatch blocks verification",
            description=str(source.get("last_error") or "Configured URL resolves to an unrelated document."),
            category="Incorrect applicability assessment",
            severity="high",
            severity_rationale="A mismatched URL means automated monitoring is watching the wrong government document.",
            finding_classification="SOURCE MISMATCH",
            status="LEGAL REVIEW REQUIRED",
            why_identified="Automated title/identity verification rejected the fetched government document.",
            evidence_reviewed=f"Retrieved title: {source.get('retrieved_document_title') or 'Unavailable'}",
            missing_evidence=f"Correct official URL on {authority} matching '{reg_title}'.",
            business_impact="Reliance on a mismatched URL can lead to incorrect compliance planning.",
            legal_exposure="Potential missed statutory obligation if wrong source is monitored.",
            recommended_action=f"Replace the configured URL with the verified official enactment from {authority} and re-poll.",
            is_verification_only=True,
        )

    if is_portal_index:
        add_finding(
            title="Configured URL is a portal index, not a specific legal document",
            description=(
                f"'{src_url}' lists multiple publications from {authority}; it cannot by itself verify a specific "
                "Act, SRO, Gazette notification, section, deadline, or penalty."
            ),
            category="Missing specific document",
            severity="medium",
            severity_rationale="Index pages confirm portal availability but do not prove the exact text of any single statutory rule.",
            finding_classification="PORTAL INDEX — DOCUMENT NOT SELECTED",
            status="LEGAL REVIEW REQUIRED",
            why_identified="Source identity metadata marks this URL as a portal index rather than an individual legal instrument.",
            evidence_reviewed=f"Portal URL: {src_url}",
            missing_evidence=f"Direct URL and document number of the specific {doc_kind_label}.",
            business_impact="Prevents confusing general portal listings with binding clause-level obligations.",
            legal_exposure="Individual obligations cannot be treated as verified until the exact PDF/enactment is linked.",
            recommended_action=f"Select the exact {doc_kind_label} from {src_url} and link its direct URL before compliance benchmarking.",
            is_verification_only=True,
        )

    if is_sample:
        add_finding(
            title=f"DEMO / HYPOTHETICAL benchmark text cannot verify '{reg_title}'",
            description=(
                f"The stored comparison text for '{reg_title}' carries is_sample=1 and is NOT verified official law "
                f"from {authority}. Hypothetical deadlines, penalties, and entitlements are quarantined."
            ),
            category="Unverified sample benchmark",
            severity="medium",
            severity_rationale="Using illustrative sample text as statutory law creates hallucination and misreporting risk; verification is required before action.",
            finding_classification="DEMO / HYPOTHETICAL — NOT A REAL GAP",
            status="LEGAL REVIEW REQUIRED",
            why_identified="Database version record is flagged is_sample=1 and lacks verified official publication metadata.",
            evidence_reviewed=f"Stored sample record linked to {source.get('name')} ({src_url or 'no URL'}).",
            missing_evidence=f"Official {doc_kind_label} from {authority} with exact number, publication date, effective date, and verbatim clause text.",
            business_impact="Do NOT alter SOPs, staffing, budgets, or payroll based solely on hypothetical sample benchmarks.",
            legal_exposure="Unassessed until actual statutory provisions from the issuing authority are verified.",
            recommended_action=f"Have {role_pack['reviewer']} / External Legal Counsel obtain and verify the actual enacted text directly from {authority} ({src_url or 'official portal'}).",
            provision="DEMO / HYPOTHETICAL — unverified provision",
            is_verification_only=True,
        )
        # Strict rule: NEVER generate compliance-gap findings or SOP-violation actions from is_sample=1 text!
        return vulns

    if not req_verification["is_verified"] and not has_mismatch and not is_portal_index:
        add_finding(
            title="Citation-backed legal verification incomplete",
            description=UNVERIFIED_REQUIREMENT_MSG + " Missing: " + "; ".join(req_verification["missing_fields"]),
            category="Missing legal citation",
            severity="medium",
            severity_rationale="Without complete citation metadata, statutory obligations cannot be reliably audited or enforced.",
            finding_classification="VERIFICATION REQUIRED",
            status="LEGAL REVIEW REQUIRED",
            why_identified="Citation-backed requirement validator found missing mandatory provenance fields.",
            evidence_reviewed=f"Source '{source.get('name')}' ({src_url or 'no URL'}).",
            missing_evidence="; ".join(req_verification["missing_fields"]),
            business_impact="Avoid relying on incomplete legal summaries for compliance sign-offs.",
            legal_exposure="Unverified legal requirements cannot establish statutory violations or compliance.",
            recommended_action=f"Complete citation verification (document number, section/clause, effective date, supporting text) from {authority}.",
            is_verification_only=True,
        )

    if not documents:
        add_finding(
            title="No company SOP uploaded for automated mapping",
            description="Cannot evaluate whether internal company procedures address these verified provisions because zero SOPs are uploaded.",
            category="Missing evidence",
            severity="medium",
            severity_rationale="Without SOP evidence, compliance status is unknown — not a confirmed violation.",
            finding_classification="INFORMATION REQUIRED",
            status="INFORMATION REQUIRED",
            why_identified="Workspace contains zero uploaded SOP documents.",
            evidence_reviewed="Workspace documents registry (0 documents).",
            missing_evidence="Current approved company SOP PDF/TXT, relevant forms, and registers.",
            business_impact="Control readiness remains unassessed until internal procedures are uploaded.",
            legal_exposure="Unassessed — do NOT treat missing upload as a confirmed statutory violation.",
            recommended_action="Upload current SOPs via /upload so semantic mapping can evaluate existing controls.",
            is_verification_only=True,
        )
        return vulns

    mapped_obl_ids = {m["obligation_id"] for m in mappings}
    for obl in obligations:
        obl_id = obl["obligation_id"]
        prov = obl.get("provision_id") or "Section/clause unverified"
        if not obl.get("has_supporting_evidence"):
            add_finding(
                title=f"Obligation {obl_id} lacks verified supporting evidence",
                description=f"No verified authoritative extract or section citation supports '{obl_id}'.",
                category="Missing evidence",
                severity="medium",
                severity_rationale="An obligation without supporting legal text cannot be confirmed as a binding requirement.",
                finding_classification="INFORMATION REQUIRED",
                status="LEGAL REVIEW REQUIRED",
                why_identified="Supporting legal extract or exact provision citation is absent.",
                evidence_reviewed=f"Source record: {source.get('name')}",
                missing_evidence="Exact statutory section text and official Gazette reference.",
                business_impact="Prevents unsupported compliance assertions.",
                legal_exposure="Unverified.",
                recommended_action=f"Verify exact section text from {authority} before drafting SOP changes.",
                provision=prov,
                is_verification_only=True,
            )
            continue

        if obl_id not in mapped_obl_ids:
            add_finding(
                title=f"No matching SOP procedure found for {obl_id}",
                description=f"Verified provision reference ({prov}): {obl['text']}",
                category="Missing SOP",
                severity="medium",
                severity_rationale="Applicable statutory requirements without mapped internal procedures risk inconsistent execution.",
                finding_classification="POTENTIAL GAP — FURTHER EVIDENCE REQUIRED",
                status="POTENTIAL GAP — FURTHER EVIDENCE REQUIRED",
                why_identified="Semantic comparison across uploaded SOP documents did not locate an aligned section.",
                evidence_reviewed=f"Reviewed {len(documents)} uploaded SOP document(s).",
                missing_evidence="Written procedure, form/register template, or training record covering this obligation.",
                business_impact="Staff may lack documented steps to meet this requirement consistently.",
                legal_exposure="Potential compliance gap if legal applicability is confirmed.",
                recommended_action=f"Confirm whether an offline policy exists; if applicable, draft a concise SME procedure covering {obl_id} ({prov}).",
                provision=prov,
            )
        else:
            rel_maps = [m for m in mappings if m["obligation_id"] == obl_id]
            if rel_maps and all(not m["has_explicit_control"] for m in rel_maps):
                m0 = rel_maps[0]
                add_finding(
                    title=f"Related SOP lacks explicit control/approval wording ({obl_id})",
                    description=f"'{m0['sop_name']}' ({m0['sop_section']}) mentions this topic but lacks clear control, approval, or record wording.",
                    category="Missing control",
                    severity="medium",
                    severity_rationale="Topic coverage without an owner, approval step, or register weakens audit evidence.",
                    finding_classification="POTENTIAL GAP — FURTHER EVIDENCE REQUIRED",
                    status="POTENTIAL GAP — FURTHER EVIDENCE REQUIRED",
                    why_identified="Semantic mapping matched topic terms without finding mandatory action/review/evidence clauses.",
                    evidence_reviewed=f"{m0['sop_name']} — {m0['sop_section']}",
                    missing_evidence="Explicit step owner, review/approval sign-off, and retained evidence register.",
                    business_impact="Informal execution increases audit failure and human-error risk.",
                    legal_exposure="Incomplete internal controls may fail statutory inspection evidence checks.",
                    recommended_action=f"Add clear owner ({role_pack['responsible']}), approval step, and record-keeping checklist to '{m0['sop_section']}'.",
                    sop_id=m0["sop_id"],
                    sop_name=m0["sop_name"],
                    procedure_step=m0["sop_section"],
                    provision=prov,
                )

    return vulns


def _assess_priority(
    applicability_cls: str,
    vulnerabilities: list[dict[str, Any]],
    is_sample: bool,
    has_mismatch: bool,
    authority: str,
) -> dict[str, Any]:
    """Transparent rule-based priority rating with source-specific written justification."""
    if has_mismatch:
        rating = "HIGH"
        justification = f"Official source mapping mismatch for {authority} undermines monitoring reliability and requires correction."
    elif is_sample:
        rating = "LOW"
        justification = f"Record is DEMO / HYPOTHETICAL (is_sample=1). Verify actual {authority} provisions before operational priority can be assessed."
    elif any(v["severity"] == "high" and "CONFIRMED" in v["status"] for v in vulnerabilities):
        rating = "CRITICAL"
        justification = "Confirmed high-severity compliance gap backed by verified source and SOP evidence requires urgent remediation."
    elif any(v["severity"] == "high" for v in vulnerabilities):
        rating = "HIGH"
        justification = "High-severity statutory or data-integrity issue requires prompt legal and management attention."
    elif "POTENTIALLY APPLICABLE" in applicability_cls and vulnerabilities:
        rating = "MEDIUM"
        justification = "Potentially applicable obligations have open verification or SOP-evidence items pending review."
    else:
        rating = "LOW"
        justification = "No urgent confirmed statutory violation detected; continue periodic monitoring and evidence collection."

    return {
        "priority": rating,
        "justification": justification,
        "factors": {
            "legal_significance": "Unconfirmed (DEMO / HYPOTHETICAL benchmark)" if is_sample else f"Bangladesh regulatory area ({authority})",
            "applicability": applicability_cls,
            "financial_impact": "Requires verification against verified statutory penalty text — no penalty figures fabricated.",
            "operational_impact": "Do not modify SOPs until legal requirement is verified." if is_sample else "May require SOP documentation, owner assignment, and register updates.",
            "employee_workplace_impact": "Evaluate workforce/safety impacts only after applicable official text is verified.",
            "license_or_permit_impact": "Confirm renewal/compliance conditions with issuing authority.",
            "product_impact": "Assess product-specific rules where applicable.",
            "deadline_sensitivity": "No verified statutory deadline established." if is_sample else "Verify official statutory dates before setting compliance deadlines.",
            "existing_control_weakness": f"{len(vulnerabilities)} accessible finding record(s) listed below.",
        },
    }


def _build_sme_corrective_actions(
    vulnerabilities: list[dict[str, Any]],
    role_pack: dict[str, str],
    *,
    is_sample: bool,
) -> list[dict[str, Any]]:
    """Generates corrective actions strictly from backed findings.

    Strict rule: `is_sample=1` obligations NEVER generate real-world SOP/operational
    corrective actions — only explicit verification-only tasks!
    """
    actions: list[dict[str, Any]] = []
    for idx, v in enumerate(vulnerabilities, 1):
        if is_sample and not v.get("is_verification_only"):
            continue
        is_ver_only = bool(v.get("is_verification_only")) or is_sample
        actions.append({
            "action_id": f"CA-{idx:03d}",
            "action_type": "VERIFICATION_ONLY" if is_ver_only else "REMEDIATION_DRAFT",
            "related_vulnerability_id": v["vulnerability_id"],
            "related_regulatory_obligation": v["affected_provision"],
            "related_sop": v.get("affected_sop_and_section") or "Not yet mapped",
            "required_action": v["recommended_action"],
            "why_necessary": v["why_identified"],
            "responsible_role": role_pack["reviewer"] if is_ver_only else role_pack["responsible"],
            "reviewer": role_pack["reviewer"],
            "approval_authority": role_pack["approver"],
            "statutory_deadline": None,  # Never fabricate statutory deadline without verified Gazette date
            "internal_target_deadline": "Set internally after official source verification." if is_ver_only else "Set internally after applicability & legal verification (e.g., within 14–30 days).",
            "required_evidence": v["missing_evidence"],
            "completion_criteria": (
                "Official statutory document URL, exact provision text, and reviewer sign-off attached."
                if is_ver_only
                else "Approved updated SOP/register attached, responsible SME role briefed, and legal reviewer sign-off recorded."
            ),
            "verification_method": v["verification_method"],
            "closure_authority": role_pack["closure"],
            "status": "VERIFICATION PENDING — NOT A COMPLIANCE ORDER" if is_ver_only else "OPEN — PENDING REVIEW",
        })
    return actions


def build_regulatory_intelligence_item(
    *,
    db: Any,
    source: dict[str, Any],
    workspace_id: str,
    company: dict[str, Any] | None = None,
    documents: list[dict[str, Any]] | None = None,
    include_full_text: bool = True,
) -> dict[str, Any]:
    """Builds the accurate, provenance-validated 6-section card (A–F) + 15-section dossier."""
    src_id = str(source.get("id") or "")
    reg_id = str(source.get("regulation_id") or "")
    regulation = db.get_regulation(reg_id) if reg_id else None
    regulation = regulation or {"id": reg_id, "title": source.get("name"), "sector": "General", "country": "Bangladesh", "description": ""}

    versions = db.list_regulation_versions(reg_id) if reg_id else []
    latest_ver = versions[0] if versions else None
    prev_ver = versions[1] if len(versions) >= 2 else None
    is_sample = bool(latest_ver.get("is_sample")) if latest_ver else (reg_id == "nbr-vat-sro-4.2")
    latest_change = db.get_latest_regulatory_change(reg_id) if (reg_id and hasattr(db, "get_latest_regulatory_change")) else None

    rule = SOURCE_IDENTITY_RULES.get(src_id, {})
    domain = _detect_source_domain(source, regulation)
    authority = str(source.get("official_authority") or rule.get("official_authority") or "Unknown Authority")
    official_url = source.get("url")
    is_portal_index = bool(rule.get("is_portal_index", False))
    has_mismatch = "MISMATCH" in str(source.get("last_error") or "").upper()
    role_pack = _select_role_pack(f"{domain} {regulation.get('sector', '')} {regulation.get('title', '')} {source.get('name', '')}")

    matched_law, law_sections, direct_law_url = _extract_matching_law(db, source, regulation)

    # Distinguish document identity cleanly (never treat portal index as a specific Act/SRO!)
    retrieved_title = source.get("retrieved_document_title")
    specific_doc_title = (
        matched_law.get("canonical_title_en") or matched_law.get("canonical_title_bn")
        if matched_law
        else (None if (is_portal_index or is_sample) else (retrieved_title or regulation.get("title")))
    )
    direct_doc_url = direct_law_url or (None if is_portal_index else official_url)
    document_identity_type = (
        "BENCHMARK_DEMO_REFERENCE" if is_sample
        else ("SPECIFIC_STATUTORY_DOCUMENT" if specific_doc_title and not is_portal_index else "PORTAL_INDEX")
    )

    # Exact legal text (never mixes sample text into verified statutory text!)
    exact_legal_text = ""
    section_citation: str | None = None
    if law_sections:
        exact_legal_text = "\n\n".join(
            f"{s.get('number_label', '')} {s.get('heading', '')}\n{s.get('text', '')}".strip()
            for s in law_sections[:8]
        )
        section_citation = f"{law_sections[0].get('number_label', '')} {law_sections[0].get('heading', '')}".strip() or None
    elif latest_ver and latest_ver.get("text"):
        exact_legal_text = str(latest_ver["text"]).strip()
        if not is_sample:
            section_citation = _extract_citation_label(exact_legal_text)

    # Extract obligations — quarantine raw text when is_sample=1 and validate cross-source cleanliness
    raw_obs = _extract_raw_obligations(latest_change, exact_legal_text if not is_sample else "")
    candidate_texts_for_validation = list(raw_obs)
    if latest_change and latest_change.get("summary"):
        candidate_texts_for_validation.append(str(latest_change["summary"]))
    if regulation.get("description"):
        candidate_texts_for_validation.append(str(regulation["description"]))

    relationship_check = validate_source_relationships(
        source=source,
        regulation=regulation,
        latest_ver=latest_ver,
        latest_change=latest_change,
        matched_law=matched_law,
        candidate_texts=candidate_texts_for_validation,
    )

    # Build structured obligations strictly tied to source_id, document_id, provision_id, obligation_id
    auth_st = str(source.get("document_authenticity_status") or "UNVERIFIED")
    legal_st = str(source.get("legal_status") or "UNKNOWN")
    version_label = latest_ver.get("version_label") if latest_ver else None

    req_verification = _verify_citation_backed_requirement(
        is_sample=is_sample,
        is_portal_index=is_portal_index,
        has_mismatch=has_mismatch,
        document_identity=specific_doc_title,
        section_citation=section_citation,
        official_url=direct_doc_url or official_url,
        supporting_text=exact_legal_text if not is_sample else "",
        version_label=version_label,
        legal_status=legal_st,
        auth_status=auth_st,
    )

    structured_obligations: list[dict[str, Any]] = []
    if is_sample:
        # Strict rule: do NOT promote hypothetical sample wording as verified obligations!
        structured_obligations = []
    else:
        for idx, ob_text in enumerate(raw_obs, 1):
            clean_ob, rejected = filter_cross_source_text(domain, ob_text)
            if rejected:
                continue
            prov_cit = _extract_citation_label(clean_ob) or section_citation
            structured_obligations.append({
                "obligation_id": f"OBL-{src_id[:10].upper()}-{idx:03d}",
                "source_id": src_id,
                "document_id": reg_id or None,
                "provision_id": prov_cit,
                "text": clean_ob,
                "has_supporting_evidence": bool(prov_cit and req_verification["is_verified"]),
                "verification_status": "VERIFIED" if (prov_cit and req_verification["is_verified"]) else "LEGAL_VERIFICATION_REQUIRED",
            })

    docs = documents if documents is not None else []
    applicability = _assess_applicability(company, regulation, source, is_sample, has_mismatch, is_portal_index, authority)
    sop_mappings = _map_sops_to_obligations(structured_obligations, docs, role_pack, is_sample=is_sample)
    vulnerabilities = _detect_vulnerabilities(
        source=source,
        regulation=regulation,
        obligations=structured_obligations,
        documents=docs,
        mappings=sop_mappings,
        role_pack=role_pack,
        domain=domain,
        authority=authority,
        is_sample=is_sample,
        is_portal_index=is_portal_index,
        has_mismatch=has_mismatch,
        relationship_check=relationship_check,
        req_verification=req_verification,
    )
    priority = _assess_priority(applicability["classification"], vulnerabilities, is_sample, has_mismatch, authority)
    corrective_actions = _build_sme_corrective_actions(vulnerabilities, role_pack, is_sample=is_sample)

    # Only extract deadlines/penalties from verified non-sample legal text!
    stated_deadlines = extract_deadlines(exact_legal_text) if (not is_sample and req_verification["is_verified"]) else []
    stated_penalties = extract_penalties(exact_legal_text) if (not is_sample and req_verification["is_verified"]) else []

    # Plain-language explanation — strictly source-specific & never presents sample data as statutory fact!
    raw_plain = str((latest_change.get("summary") if latest_change else None) or regulation.get("description") or "").strip()
    safe_plain, _ = filter_cross_source_text(domain, raw_plain) if raw_plain else ("", False)
    if is_sample:
        plain_language_text = (
            f"DEMO / HYPOTHETICAL benchmark entry linked to {authority}. "
            "No statutory requirement is stated here because the stored text is illustrative sample data (is_sample=1) "
            "and has NOT been verified against an official enacted instrument."
        )
    elif safe_plain:
        plain_language_text = safe_plain
    else:
        plain_language_text = f"Official source monitored under {authority}. Inspect the original government document before relying on summaries."

    explanation_10 = {
        "A_what_regulation_says": (
            UNVERIFIED_REQUIREMENT_MSG if (is_sample or not req_verification["is_verified"])
            else f"Based strictly on verified provision {section_citation} of '{specific_doc_title}'."
        ),
        "B_plain_language_explanation": plain_language_text,
        "C_what_company_must_do": (
            [UNVERIFIED_REQUIREMENT_MSG]
            if (is_sample or not structured_obligations)
            else [o["text"] for o in structured_obligations]
        ),
        "D_who_must_comply": (
            f"Entities within the verified statutory scope of {specific_doc_title or regulation.get('title')}. "
            f"Likely SME roles: {role_pack['responsible']} (owner), {role_pack['reviewer']} (reviewer), {role_pack['approver']} (approval)."
        ),
        "E_conditions_for_applicability": (
            "Applicability cannot be confirmed until official statutory text and company profile inputs are verified."
            if is_sample
            else "Applicability depends on legal registration, sector classification, employee headcount, turnover, and operational activities in Bangladesh."
        ),
        "F_why_lexgov_identified_it": (
            f"Source '{source.get('name')}' ({official_url}) is monitored under {authority} "
            f"(document identity type: {document_identity_type})."
        ),
        "G_why_it_matters_to_company": applicability["rationale"],
        "H_consequences_if_unfulfilled": (
            "No verified statutory penalty or entitlement is displayed because this requirement is not yet verified."
            if (is_sample or not stated_penalties)
            else f"Verified text mentions: {', '.join(p['raw'] for p in stated_penalties[:3])} (confirm latest amendments with counsel)."
        ),
        "I_information_still_missing": list(dict.fromkeys(
            applicability["missing_company_inputs"]
            + req_verification["missing_fields"]
            + (["Uploaded company SOP documents"] if not docs else [])
        )),
        "J_requires_professional_legal_verification": [
            f"Verify current in-force status, amendments, and effective dates directly from {authority}.",
            "Confirm exact legal applicability to this specific SME's license, headcount, and activities.",
            "Approve any proposed SOP amendment or regulatory submission before implementation.",
        ],
    }

    version_diff = (
        _compute_version_diff(prev_ver["text"] if prev_ver else "", latest_ver["text"] if latest_ver else "")
        if (prev_ver and latest_ver and not is_sample)
        else []
    )

    fetch_ok = (source.get("source_fetch_status") or "PENDING") == "SUCCESS"
    official_ok = is_official_bd_url(official_url)

    confidence_dimensions = {
        "source_authenticity": {
            "status": auth_st,
            "note": f"Official Bangladesh government domain ({authority})." if official_ok else "Domain not confirmed as official gov.bd.",
        },
        "document_extraction_accuracy": {
            "status": source.get("extraction_result") or "PENDING",
            "note": "Deterministic UTF-16/UTF-8 HTML/PDF extraction without LLM guessing.",
        },
        "citation_accuracy": {
            "status": req_verification["status"],
            "note": (
                "DEMO / HYPOTHETICAL record — lacks verified statutory citation."
                if is_sample
                else ("Complete citation metadata verified." if req_verification["is_verified"] else "Missing: " + "; ".join(req_verification["missing_fields"]))
            ),
        },
        "legal_status": {
            "status": legal_st,
            "note": "HTTP 200 fetch does NOT establish that an instrument is currently in force without amendment review.",
        },
        "applicability_assessment": {
            "status": applicability["classification"],
            "note": "Tailored to workspace company profile; incomplete inputs noted explicitly.",
        },
        "sop_mapping": {
            "status": "QUARANTINED_DEMO" if is_sample else ("MAPPED" if sop_mappings else ("NO_SOP_UPLOADED" if not docs else "NO_DIRECT_MATCH")),
            "note": (
                "SOP mapping suppressed for DEMO / HYPOTHETICAL record."
                if is_sample
                else f"{len(sop_mappings)} procedure mapping(s) across {len(docs)} uploaded SOP document(s)."
            ),
        },
        "evidence_completeness": {
            "status": "UNVERIFIED_SAMPLE" if is_sample else ("INCOMPLETE" if any(v["status"] in ("INFORMATION REQUIRED", "LEGAL REVIEW REQUIRED") for v in vulnerabilities) else "PARTIAL"),
            "note": "Approval sheets, training logs, and official government PDFs must be verified.",
        },
        "ai_interpretation": {
            "status": "ASSISTIVE_ONLY",
            "note": "Explanations and draft recommendations are assistive only — never legal verification.",
        },
    }

    review_history = []
    if hasattr(db, "list_legal_audit_logs"):
        try:
            review_history = db.list_legal_audit_logs(entity_type="regulation_source", entity_id=source["id"], limit=30)
        except Exception:
            review_history = []

    # Exact 6-Section Card Information Architecture (A–F) with strict provenance & zero hidden counts!
    card_sections = {
        "statuses": {
            "source_verification": auth_st,
            "legal_verification": req_verification["status"],
            "applicability": applicability["classification"],
        },
        "A_verified_legal_requirement": {
            "heading": "A. VERIFIED LEGAL REQUIREMENT",
            "is_verified": req_verification["is_verified"],
            "text": req_verification["display_text"],
            "document_identity": req_verification["document_identity"],
            "section_citation": req_verification["section_citation"],
            "official_url": req_verification["official_url"],
            "version": req_verification["version"],
            "missing_fields": req_verification["missing_fields"],
        },
        "B_plain_language_explanation": {
            "heading": "B. PLAIN-LANGUAGE EXPLANATION",
            "text": plain_language_text,
            "is_demo_disclaimer": is_sample,
        },
        "C_why_applies_to_company": {
            "heading": "C. WHY THIS APPLIES TO THE COMPANY",
            "classification": applicability["classification"],
            "rationale": applicability["rationale"],
            "supporting_facts": applicability["supporting_facts"],
            "missing_inputs": applicability["missing_company_inputs"],
        },
        "D_related_sops_and_controls": {
            "heading": "D. RELATED SOPs AND CONTROLS",
            "count": len(sop_mappings),
            "items": sop_mappings,
            "note": (
                "SOP mapping is disabled for DEMO / HYPOTHETICAL records until official law is verified."
                if is_sample
                else ("No SOP uploaded yet." if not docs else (f"{len(sop_mappings)} mapped procedure(s)." if sop_mappings else "No directly matched SOP procedure."))
            ),
        },
        "E_compliance_findings": {
            "heading": "E. COMPLIANCE FINDINGS",
            "count": len(vulnerabilities),
            "items": [
                {
                    "finding_id": v["finding_id"],
                    "title": v["title"],
                    "affected_provision": v["affected_provision"],
                    "affected_sop_and_section": v["affected_sop_and_section"],
                    "evidence_reviewed": v["evidence_reviewed"],
                    "missing_evidence": v["missing_evidence"],
                    "finding_classification": v["finding_classification"],
                    "severity": v["severity"],
                    "severity_rationale": v["severity_rationale"],
                    "responsible_role": v["responsible_role"],
                    "required_next_action": v["recommended_action"],
                    "status": v["status"],
                }
                for v in vulnerabilities
            ],
        },
        "F_recommended_corrective_action": {
            "heading": "F. RECOMMENDED CORRECTIVE ACTION",
            "count": len(corrective_actions),
            "items": corrective_actions,
            "verification_only": is_sample,
        },
    }

    summary_7q = {
        "q1_regulation_identified": regulation.get("title") or source.get("name"),
        "q2_original_source_url": official_url,
        "q3_what_it_requires": req_verification["display_text"],
        "q4_why_relevant": applicability["rationale"],
        "q5_related_sops": list(dict.fromkeys(m["sop_name"] for m in sop_mappings)),
        "q6_vulnerabilities_detected": len(vulnerabilities),
        "q7_recommended_next_action": corrective_actions[0]["required_action"] if corrective_actions else f"Verify directly with {authority}.",
    }

    return {
        "source_id": src_id,
        "regulation_id": reg_id,
        "source_domain": domain,
        "source_title": source.get("name") or regulation.get("title"),
        "benchmark_title": regulation.get("title"),
        "sector": regulation.get("sector") or "General",
        "jurisdiction": regulation.get("country") or "Bangladesh",
        "is_demo_benchmark": is_sample,
        "is_portal_index": is_portal_index,
        "relationship_validation": relationship_check,
        "document_identity": {
            "identity_type": document_identity_type,
            "official_source_portal": official_url if is_portal_index else f"https://{source.get('official_domain')}/" if source.get("official_domain") else None,
            "specific_legal_document": specific_doc_title,
            "exact_legal_provision": section_citation,
            "benchmark_demo_reference": regulation.get("title") if is_sample else None,
            "retrieved_document_title": retrieved_title,
            "is_portal_index": is_portal_index,
        },
        "card_sections": card_sections,
        "summary_7q": summary_7q,
        # Section 1: Regulatory Overview
        "overview": {
            "title": regulation.get("title") or source.get("name"),
            "description": plain_language_text,
            "sector": regulation.get("sector") or "General",
            "priority": priority["priority"],
            "applicability": applicability["classification"],
            "obligations_count": len(structured_obligations),
            "related_sops_count": len(set(m["sop_name"] for m in sop_mappings)),
            "vulnerabilities_count": len(vulnerabilities),
            "is_demo_benchmark": is_sample,
        },
        # Section 2: Original Government Source
        "original_source": {
            "official_source_authority": authority,
            "official_source_portal": official_url if is_portal_index else (f"https://{source.get('official_domain')}/" if source.get("official_domain") else None),
            "exact_legal_instrument_title": specific_doc_title or "No specific legal document linked yet",
            "retrieved_document_title": retrieved_title,
            "document_identity_type": document_identity_type,
            "is_portal_index": is_portal_index,
            "document_number": source.get("document_number") or rule.get("document_number") or "Not yet verified",
            "relevant_provision": section_citation or "Not yet verified — section/clause required",
            "official_source_url": official_url,
            "direct_document_url": direct_doc_url,
            "is_official_domain": official_ok,
            "publication_date": source.get("publication_date"),
            "effective_date": source.get("effective_date"),
            "amendment_status": "unknown" if is_sample else ("amended" if len(versions) > 1 else "unknown"),
            "current_legal_status": legal_st,
            "source_fetch_status": source.get("source_fetch_status") or "PENDING",
            "extraction_result": source.get("extraction_result") or "PENDING",
            "document_authenticity_status": auth_st,
            "change_status": source.get("change_status") or "NO_CHANGE",
            "http_response_status": source.get("http_response_status"),
            "verification_timestamp": source.get("last_successful_fetch") or source.get("last_attempted_fetch"),
            "last_attempted_fetch": source.get("last_attempted_fetch"),
            "last_successful_fetch": source.get("last_successful_fetch"),
            "last_successful_extraction": source.get("last_successful_extraction"),
            "last_confirmed_change": source.get("last_confirmed_change"),
            "supporting_extract": "" if is_sample else (exact_legal_text[:800] if exact_legal_text else ""),
            "document_version": None if is_sample else version_label,
            "content_hash": source.get("last_hash"),
            "error_details": source.get("last_error"),
            "source_accessible": fetch_ok and not source.get("last_error"),
            "stated_deadlines_unverified": [d["raw"] for d in stated_deadlines[:5]],
        },
        # Section 3: Exact Legal Text (strictly quarantined when is_sample=1!)
        "exact_legal_text": {
            "is_sample_demo_text": is_sample,
            "is_verified_legal_text": req_verification["is_verified"],
            "source_note": (
                f"DEMO / HYPOTHETICAL TEXT ONLY — NOT an actual statutory requirement from {authority}. Quarantined from compliance findings."
                if is_sample
                else (
                    f"Extracted from local statutory library entry ({matched_law.get('canonical_title_en')}). Cross-check against official URL."
                    if matched_law
                    else "Reference text from stored regulation version. Always inspect the official government link."
                )
            ),
            "text": (
                ""
                if is_sample
                else (exact_legal_text if include_full_text else exact_legal_text[:1000])
            ),
            "unverified_demo_preview": (
                exact_legal_text[:400] if (is_sample and include_full_text) else None
            ),
        },
        # Sections 4–6: Explanation A–J
        "explanation": explanation_10,
        # Section 7: Applicability Assessment
        "applicability_assessment": applicability,
        # Section 8: Related SOPs & Procedures
        "sop_mappings": sop_mappings,
        # Section 9: Existing Controls
        "existing_controls": [
            {
                "sop_name": m["sop_name"],
                "section": m["sop_section"],
                "control_summary": m["existing_control"],
                "verified": False,
            }
            for m in sop_mappings
        ],
        # Section 10: Compliance Findings (every finding has unique ID & full provenance)
        "vulnerabilities": vulnerabilities,
        # Section 11: Risk & Priority Assessment
        "priority_assessment": priority,
        # Section 12: Recommended Corrective Actions (verification-only for is_sample=1!)
        "corrective_actions": corrective_actions,
        # Section 13: Required Evidence
        "required_evidence": list(dict.fromkeys(
            [v["missing_evidence"] for v in vulnerabilities if v.get("missing_evidence")]
            + [f"Official {authority} publication PDF with publication & effective date"]
        )),
        # Section 14: Legal Verification Details (8-dimension separation)
        "verification_details": {
            "confidence_dimensions": confidence_dimensions,
            "limitations": [
                "Automated monitoring checks official URLs and text structure; it does NOT constitute legal advice.",
                "A visually populated card is not necessarily a legally verified card; verify all citations against official government publications.",
                "False positives and data issues can be challenged and logged in Review & Approval History below.",
            ],
        },
        # Section 15: Review & Approval History + Change Impact
        "change_impact": {
            "previous_version": None if is_sample else (prev_ver.get("version_label") if prev_ver else None),
            "current_version": None if is_sample else version_label,
            "changed_lines": version_diff,
            "affected_obligations": [o["text"] for o in structured_obligations],
            "affected_sops": list(dict.fromkeys(m["sop_name"] for m in sop_mappings)),
            "change_status": source.get("change_status") or "NO_CHANGE",
        },
        "review_history": review_history,
        "company_context": {
            "company_name": company.get("company_name") if company else None,
            "industry": company.get("industry") if company else None,
            "country": company.get("country") if company else "Bangladesh",
            "uploaded_sops_count": len(docs),
        },
    }


def _plain_language_for_verified_provision(prov: dict[str, Any]) -> str:
    """Produces a conservative, faithful plain-language summary strictly tied to a verified provision."""
    heading = str(prov.get("heading") or "").strip()
    sec = str(prov.get("section_number") or "this provision").strip()
    doc_title = str(prov.get("document_title") or "the official instrument").strip()
    auth = str(prov.get("issuing_authority") or "the issuing authority").strip()
    lang = str(prov.get("language") or "unknown")
    text = str(prov.get("corrected_text") or prov.get("verbatim_text") or "").strip()

    # Bilingual conservative explanation without fabricating deadlines or penalties
    topic_hints: list[str] = []
    low = f"{heading} {text[:800]}".lower()
    if any(k in low for k in ("প্রসূতি", "মাতৃত্ব", "maternity")):
        topic_hints.append("maternity welfare / benefit entitlements for female employees")
    if any(k in low for k in ("নিয়োগপত্র", "পরিচয়পত্র", "appointment")):
        topic_hints.append("issuance of written appointment letters and photo ID cards to workers")
    if any(k in low for k in ("অভিযোগ", "grievance")):
        topic_hints.append("formal worker grievance submission and employer investigation procedures")
    if any(k in low for k in ("কর্মঘণ্টা", "working hours", "দৈনিক", "hour")):
        topic_hints.append("daily working-hour limits and scheduling for adult workers")
    if any(k in low for k in ("অধিকাল", "overtime")):
        topic_hints.append("overtime limits, tracking, and compensation controls")
    if any(k in low for k in ("সেফটি", "safety", "স্বাস্থ্য", "নিরাপত্তা")):
        topic_hints.append("workplace health, safety committee, and protective arrangements")
    if any(k in low for k in ("মূসক", "এস.আর.ও", "সারচার্জ", "vat", "sro", "surcharge")):
        topic_hints.append("VAT / surcharge rules and statutory notification requirements")
    if any(k in low for k in ("company", "registration", "incorporation", "memorandum", "director")):
        topic_hints.append("corporate registration, statutory filings, and governance obligations")

    topic_phrase = f" covering {', '.join(topic_hints)}" if topic_hints else ""
    return (
        f"Human-verified statutory provision ({sec}) from '{doc_title}' issued by {auth}{topic_phrase}. "
        f"Language: {lang.upper()}. Refer strictly to the verbatim legal text above for binding terms — "
        "this plain-language summary is assistive only and does not replace legal advice."
    )


def evaluate_amendment_intelligence(provision: dict[str, Any], as_of_date: str | None = None) -> dict[str, Any]:
    """Determines amendment/in-force/supersession posture without assuming latest download = current law."""
    from datetime import date

    ref_date = as_of_date or date.today().isoformat()
    amend_st = str(provision.get("amendment_status") or "UNKNOWN").upper()
    force_st = str(provision.get("in_force_status") or "UNKNOWN").upper()
    sup_by = provision.get("superseded_by_provision_id")
    eff_date = provision.get("effective_date")
    app_from = provision.get("applicable_from_date") or eff_date
    app_until = provision.get("applicable_until_date")

    applies_on_date: bool | None = None
    if force_st in ("REPEALED", "SUPERSEDED") or amend_st in ("REPEALED", "SUPERSEDED"):
        applies_on_date = False
        summary = (
            f"Provision is {force_st if force_st in ('REPEALED', 'SUPERSEDED') else amend_st}"
            + (f" by '{sup_by}'." if sup_by else ".")
        )
    elif force_st == "NOT_YET_IN_FORCE":
        applies_on_date = False
        summary = f"Provision is not yet in force (effective date: {eff_date or 'unspecified'})."
    elif app_from and app_from[:10].replace("-", "").isdigit() and ref_date[:10].replace("-", "").isdigit():
        if ref_date[:10] < app_from[:10]:
            applies_on_date = False
            summary = f"Evaluated as of {ref_date}; provision applies from {app_from[:10]}."
        elif app_until and app_until[:10].replace("-", "").isdigit() and ref_date[:10] > app_until[:10]:
            applies_on_date = False
            summary = f"Evaluated as of {ref_date}; provision ceased applying on {app_until[:10]}."
        elif force_st == "IN_FORCE":
            applies_on_date = True
            summary = f"Verified IN_FORCE for {ref_date} (amendment status: {amend_st})."
        else:
            applies_on_date = None
            summary = "Amendment and in-force status require human legal verification — latest download is NOT assumed current."
    elif force_st == "IN_FORCE":
        applies_on_date = True
        summary = f"Marked IN_FORCE (amendment status: {amend_st}); confirm exact effective dates if historical compliance is audited."
    else:
        applies_on_date = None
        summary = "Amendment and in-force status are UNKNOWN — human reviewer must verify whether this provision was amended or superseded."

    return {
        "as_of_date": ref_date,
        "amendment_status": amend_st,
        "in_force_status": force_st,
        "is_amended": amend_st == "AMENDED",
        "is_superseded": force_st == "SUPERSEDED" or amend_st == "SUPERSEDED" or bool(sup_by),
        "superseded_by_provision_id": sup_by,
        "effective_date": eff_date,
        "applicable_from_date": app_from,
        "applicable_until_date": app_until,
        "applies_on_date": applies_on_date,
        "summary": summary,
    }


def evaluate_company_applicability_detailed(
    company: dict[str, Any] | None,
    *,
    doc_title: str,
    full_cit: str,
    authority: str,
    verbatim: str,
    amendment_info: dict[str, Any],
) -> dict[str, Any]:
    """Evidence-based company applicability using actual company_profiles fields.

    Classifications:
    - APPLICABLE
    - POTENTIALLY APPLICABLE
    - NOT APPLICABLE — REASON DOCUMENTED
    - LEGAL VERIFICATION REQUIRED
    """
    if amendment_info.get("is_superseded") or amendment_info.get("in_force_status") == "REPEALED":
        return {
            "classification": "NOT APPLICABLE — REASON DOCUMENTED",
            "rationale": f"Provision is {amendment_info['in_force_status']} and does not apply as a current obligation. {amendment_info['summary']}",
            "facts_used": [amendment_info["summary"]],
            "missing_company_inputs": [],
            "company_name": company.get("company_name") if company else None,
            "industry": company.get("industry") if company else None,
        }

    if not company:
        return {
            "classification": "LEGAL VERIFICATION REQUIRED",
            "rationale": "No company profile is registered in this workspace. Provide industry, factory location, employee count, products, tax/VAT registrations, and licenses to assess applicability.",
            "facts_used": [],
            "missing_company_inputs": [
                "Industry & manufacturing activities",
                "Factory location & category",
                "Employee headcount (total & female workers)",
                "Products & processes",
                "TIN & BIN tax/VAT registrations",
                "Environmental & operational licenses",
            ],
            "company_name": None,
            "industry": None,
        }

    comp_name = str(company.get("company_name") or "Company")
    industry = str(company.get("industry") or "")
    country = str(company.get("country") or "Bangladesh")
    mfg = company.get("manufacturing_activities")
    loc = company.get("factory_location")
    cat = company.get("factory_category")
    emp = company.get("employee_count")
    f_emp = company.get("female_employee_count")
    prods = company.get("products_and_processes")
    tin = company.get("tin_number")
    bin_no = company.get("bin_number")
    env_lic = company.get("env_license_status")
    ops_lic = company.get("operational_licenses")

    facts_used: list[str] = [f"Company: {comp_name}", f"Industry: {industry or 'Unspecified'}", f"Jurisdiction: {country}"]
    missing: list[str] = []
    for label, val in (
        ("Manufacturing activities", mfg),
        ("Factory location", loc),
        ("Factory category", cat),
        ("Employee headcount", emp),
        ("Female employee count", f_emp),
        ("Products & processes", prods),
        ("TIN registration", tin),
        ("BIN (VAT) registration", bin_no),
        ("Environmental license status", env_lic),
        ("Operational licenses", ops_lic),
    ):
        if val not in (None, ""):
            facts_used.append(f"{label}: {val}")
        else:
            missing.append(label)

    if "bangladesh" not in country.lower():
        return {
            "classification": "NOT APPLICABLE — REASON DOCUMENTED",
            "rationale": f"Workspace jurisdiction is '{country}', outside Bangladesh statutory scope of {doc_title}.",
            "facts_used": facts_used,
            "missing_company_inputs": [],
            "company_name": comp_name,
            "industry": industry,
        }

    blob = f"{doc_title} {full_cit} {verbatim[:600]}".lower()
    is_maternity = any(k in blob for k in ("প্রসূতি", "মাতৃত্ব", "maternity"))
    is_labour = any(k in blob for k in ("শ্রম", "labour", "labor", "worker", "শ্রমিক"))
    is_tax = any(k in blob for k in ("income tax", "আয়কর", "tin", "section 345"))
    is_vat = any(k in blob for k in ("vat", "মূসক", "মাসিক", "সুরচার্জ", "সারচার্জ"))

    # If the required substantive company facts are explicitly provided and establish applicability, return APPLICABLE!
    if is_maternity:
        if emp is not None and emp > 0 and f_emp is not None and f_emp > 0 and (mfg or loc or "manufactur" in industry.lower() or "consumer" in industry.lower()):
            return {
                "classification": "APPLICABLE",
                "rationale": (
                    f"{comp_name} operates in Bangladesh with {emp} total worker(s) including {f_emp} female worker(s)"
                    + (f" at {loc}" if loc else "")
                    + f". {doc_title} ({full_cit}) directly applies to establishments employing female workers."
                ),
                "facts_used": facts_used,
                "missing_company_inputs": missing,
                "company_name": comp_name,
                "industry": industry,
            }
        if f_emp == 0:
            return {
                "classification": "NOT APPLICABLE — REASON DOCUMENTED",
                "rationale": f"{comp_name} reports 0 female workers; maternity benefit entitlement provisions do not currently trigger.",
                "facts_used": facts_used,
                "missing_company_inputs": missing,
                "company_name": comp_name,
                "industry": industry,
            }
    elif is_labour and emp is not None and emp > 0 and (mfg or loc or "manufactur" in industry.lower() or "consumer" in industry.lower()):
        return {
            "classification": "APPLICABLE",
            "rationale": (
                f"{comp_name} ({industry}) operates an establishment in Bangladesh with {emp} worker(s)"
                + (f" ({cat})" if cat else "")
                + f", placing it within Bangladesh Labour Act ({full_cit}) scope subject to specific statutory exclusions."
            ),
            "facts_used": facts_used,
            "missing_company_inputs": missing,
            "company_name": comp_name,
            "industry": industry,
        }
    elif is_vat and bin_no:
        return {
            "classification": "APPLICABLE",
            "rationale": f"{comp_name} holds BIN registration '{bin_no}' in Bangladesh; verify transaction-level scope of {doc_title} ({full_cit}).",
            "facts_used": facts_used,
            "missing_company_inputs": missing,
            "company_name": comp_name,
            "industry": industry,
        }
    elif is_tax and tin:
        return {
            "classification": "APPLICABLE",
            "rationale": f"{comp_name} holds TIN registration '{tin}' in Bangladesh; {doc_title} ({full_cit}) applies to registered taxpayers.",
            "facts_used": facts_used,
            "missing_company_inputs": missing,
            "company_name": comp_name,
            "industry": industry,
        }

    return {
        "classification": "POTENTIALLY APPLICABLE",
        "rationale": (
            f"{comp_name} ({industry or 'Bangladesh entity'}) operates in Bangladesh. "
            f"Provide the missing profile inputs ({', '.join(missing[:5])}) to confirm exact applicability of '{doc_title}' ({full_cit})."
        ),
        "facts_used": facts_used,
        "missing_company_inputs": missing,
        "company_name": comp_name,
        "industry": industry,
    }


def build_verified_provision_intelligence(
    *,
    db: Any,
    provision: dict[str, Any],
    workspace_id: str,
    company: dict[str, Any] | None = None,
    documents: list[dict[str, Any]] | None = None,
    as_of_date: str | None = None,
    persist_actions: bool = False,
) -> dict[str, Any]:
    """Connects a human-VERIFIED real government provision directly to Phase 14 Intelligence.

    Delivers: Amendment Intelligence, Company Applicability, Bilingual SOP Mapping,
    10-Step Traceability Chain, Evidence-Based Compliance Assessment, and Corrective Action Management.
    """
    is_verified = str(provision.get("review_status") or "").upper() == "VERIFIED"
    doc_title = str(provision.get("document_title") or "Official Government Document")
    doc_number = provision.get("document_number")
    authority = str(provision.get("issuing_authority") or "Official Government Authority")
    sec_label = str(provision.get("section_number") or "Provision")
    sub_label = provision.get("subsection_number")
    clause_label = provision.get("clause_number")
    full_cit = " ".join(x for x in (sec_label, sub_label, clause_label) if x).strip()
    source_url = str(provision.get("doc_final_url") or provision.get("source_url") or "")
    verbatim = str(provision.get("corrected_text") or provision.get("verbatim_text") or "").strip()
    version_no = provision.get("document_version") or 1
    role_pack = _select_role_pack(f"{doc_title} {provision.get('heading', '')} {authority} {verbatim[:300]}")
    docs = documents if documents is not None else []
    amendment_info = evaluate_amendment_intelligence(provision, as_of_date=as_of_date)

    if not is_verified:
        return {
            "provision_id": provision["id"],
            "document_id": provision["document_id"],
            "is_verified": False,
            "review_status": provision.get("review_status"),
            "amendment_intelligence": amendment_info,
            "verified_legal_requirement": UNVERIFIED_REQUIREMENT_MSG,
            "message": "Provision must pass human legal review (identity, provision number, and extraction confirmed) before entering production verified intelligence.",
        }

    # Company applicability using rich company profile facts
    app_info = evaluate_company_applicability_detailed(
        company,
        doc_title=doc_title,
        full_cit=full_cit,
        authority=authority,
        verbatim=verbatim,
        amendment_info=amendment_info,
    )

    # Bilingual semantic SOP mapping (Bangla/English provision concepts <-> English/Bangla SOP sections)
    prov_query = f"{doc_title} {provision.get('heading', '')} {full_cit}\n{verbatim[:1500]}"
    prov_concepts = _detect_concepts(prov_query)
    cross_keywords: set[str] = set()
    p_low = prov_query.lower()
    if any(k in p_low for k in ("প্রসূতি", "মাতৃত্ব", "maternity")):
        cross_keywords.update(("maternity", "leave", "female", "pregnancy"))
    if any(k in p_low for k in ("নিয়োগপত্র", "পরিচয়পত্র", "appointment")):
        cross_keywords.update(("appointment", "offer letter", "onboarding", "id card", "identity card", "recruitment"))
    if any(k in p_low for k in ("অভিযোগ", "grievance")):
        cross_keywords.update(("grievance", "complaint", "disciplinary", "redressal", "investigation"))
    if any(k in p_low for k in ("কর্মঘণ্টা", "working hour", "দৈনিক")):
        cross_keywords.update(("working hours", "work hours", "shift", "attendance", "daily"))
    if any(k in p_low for k in ("অধিকাল", "overtime")):
        cross_keywords.update(("overtime", "ot ", "extra hours", "attendance"))
    if any(k in p_low for k in ("সেফটি", "safety", "নিরাপত্তা", "স্বাস্থ্য")):
        cross_keywords.update(("safety", "health", "committee", "ehs", "fire", "ppe", "hazard"))
    if any(k in p_low for k in ("মূসক", "vat", "sro", "সারচার্জ", "mushak")):
        cross_keywords.update(("vat", "mushak", "tax", "invoice", "filing", "nbr", "return", "surcharge"))
    if any(k in p_low for k in ("company", "companies act", "incorporation", "memorandum", "director", "registration")):
        cross_keywords.update(("company", "board", "director", "governance", "compliance", "registration", "agm", "secretarial"))

    sop_mappings: list[dict[str, Any]] = []
    for doc in docs:
        doc_text = str(doc.get("text") or "")
        hits: list[tuple[float, Any, list[str], list[str]]] = []
        for ch in chunk_text(doc_text):
            c_low = f"{ch.section}\n{ch.text}".lower()
            ch_concepts = _detect_concepts(c_low)
            shared_concepts = sorted(prov_concepts & ch_concepts)
            kw_hits = sorted(kw for kw in cross_keywords if kw in c_low)
            sim = float(fuzz.token_set_ratio(p_low[:600], c_low[:1200]))
            score = (len(kw_hits) * 22.0) + (len(shared_concepts) * 12.0) + (sim * 0.45)
            if kw_hits or (len(shared_concepts) >= 2 and sim >= 25.0):
                hits.append((score, ch, shared_concepts, kw_hits))
        hits.sort(key=lambda x: x[0], reverse=True)
        for score, ch, shared_concepts, kw_hits in hits[:2]:
            has_control = any(k in ch.text.lower() for k in ("shall ", "must ", "approve", "review", "register", "form", "log", "verify", "record", "submit", "maintain"))
            reasons = []
            if kw_hits:
                reasons.append(f"Matches domain terms: {', '.join(kw_hits[:5])}")
            if shared_concepts:
                reasons.append(f"Shared compliance concepts: {', '.join(shared_concepts)}")
            sop_mappings.append({
                "mapping_id": f"MAP-{provision['id'][-6:].upper()}-{len(sop_mappings) + 1:02d}",
                "provision_id": provision["id"],
                "document_id": provision["document_id"],
                "sop_id": doc.get("id"),
                "sop_name": doc.get("filename"),
                "sop_section": ch.section,
                "procedure_excerpt": ch.text[:320].strip(),
                "existing_control": (
                    f"Control wording found in '{ch.section}' (requires line-by-line review against verified provision)."
                    if has_control
                    else "Topic referenced without explicit mandatory control/approval language."
                ),
                "required_action": f"Compare '{ch.section}' in {doc.get('filename')} against verified {full_cit} of '{doc_title}' and retain compliance evidence.",
                "why_related": "; ".join(reasons) + ". Note: a related SOP does NOT automatically mean a violation exists.",
                "has_explicit_control": has_control,
                "responsible_role": role_pack["responsible"],
            })

    # Merge human-assessed evidence records if stored in Schema V13
    ev_by_finding: dict[str, dict[str, Any]] = {}
    if db is not None and hasattr(db, "list_compliance_evidence"):
        try:
            for ev in db.list_compliance_evidence(workspace_id, provision["id"]):
                ev_by_finding[str(ev["finding_id"])] = ev
        except Exception:
            pass

    # Evidence-based compliance assessment (exact 5 statuses; missing upload != violation!)
    findings: list[dict[str, Any]] = []
    if not docs:
        fid = f"FND-{provision['id'][-6:].upper()}-001"
        ev_override = ev_by_finding.get(fid)
        ev_status = ev_override["evidence_status"] if ev_override else "EVIDENCE REQUIRED"
        findings.append({
            "finding_id": fid,
            "title": "No company SOP uploaded to check against verified provision",
            "affected_provision": f"{doc_title} — {full_cit}",
            "affected_sop_and_section": "No SOP uploaded",
            "evidence_reviewed": ev_override["evidence_note"] if ev_override else "Workspace documents registry (0 uploaded SOPs).",
            "missing_evidence": "Approved company SOP PDF/TXT and operational registers.",
            "finding_classification": ev_status,
            "evidence_status": ev_status,
            "severity": "medium",
            "severity_rationale": "Missing SOP upload prevents control verification — this is NOT classified as a legal violation.",
            "responsible_role": role_pack["responsible"],
            "required_next_action": "Upload current SOPs on /upload to enable automated control mapping.",
            "status": ev_status,
        })
    elif not sop_mappings:
        fid = f"FND-{provision['id'][-6:].upper()}-001"
        ev_override = ev_by_finding.get(fid)
        ev_status = ev_override["evidence_status"] if ev_override else "POTENTIAL GAP"
        findings.append({
            "finding_id": fid,
            "title": f"No matching SOP procedure located for {full_cit}",
            "affected_provision": f"{doc_title} — {full_cit}",
            "affected_sop_and_section": "No matching SOP section",
            "evidence_reviewed": ev_override["evidence_note"] if ev_override else f"Scanned {len(docs)} uploaded SOP document(s).",
            "missing_evidence": f"Written procedure or register addressing {full_cit} ({doc_title}).",
            "finding_classification": ev_status,
            "evidence_status": ev_status,
            "severity": "medium",
            "severity_rationale": "Verified statutory provision has no directly matched SOP section; confirm whether an offline policy exists.",
            "responsible_role": role_pack["responsible"],
            "required_next_action": f"Confirm applicability and draft a short SME procedure covering {full_cit} of '{doc_title}' if required.",
            "status": ev_status,
        })
    else:
        for idx, m in enumerate(sop_mappings[:2], 1):
            fid = f"FND-{provision['id'][-6:].upper()}-{idx:03d}"
            ev_override = ev_by_finding.get(fid)
            default_ev_st = "LEGAL REVIEW REQUIRED" if m["has_explicit_control"] else "POTENTIAL GAP"
            ev_status = ev_override["evidence_status"] if ev_override else default_ev_st
            findings.append({
                "finding_id": fid,
                "title": (
                    f"Verify '{m['sop_section']}' aligns with {full_cit}"
                    if m["has_explicit_control"]
                    else f"'{m['sop_section']}' lacks explicit control wording for {full_cit}"
                ),
                "affected_provision": f"{doc_title} — {full_cit}",
                "affected_sop_and_section": f"{m['sop_name']} — {m['sop_section']}",
                "evidence_reviewed": (
                    ev_override["evidence_note"]
                    if ev_override
                    else f"{m['sop_name']} ({m['sop_section']}) vs verified {full_cit}."
                ),
                "missing_evidence": "Signed compliance verification & operational implementation record (register/approval/log).",
                "finding_classification": ev_status,
                "evidence_status": ev_status,
                "severity": "low" if ev_status == "CONTROL VERIFIED" else ("high" if "CONFIRMED GAP" in ev_status else "medium"),
                "severity_rationale": (
                    ev_override["evidence_note"]
                    if ev_override
                    else (
                        "Related SOP control text exists; confirm exact statutory alignment and execution records."
                        if m["has_explicit_control"]
                        else "Topic appears in SOP without explicit mandatory owner/approval/record wording."
                    )
                ),
                "responsible_role": role_pack["responsible"],
                "required_next_action": m["required_action"],
                "status": ev_status,
            })

    # Persistent Corrective Actions (Schema V13)
    legal_source_label = f"{doc_title} — {full_cit} ({doc_number or 'No doc number'})"
    corrective_actions: list[dict[str, Any]] = []
    for idx, f in enumerate(findings, 1):
        ca_id = f"CA-{provision['id'][-6:].upper()}-{idx:02d}"
        ca_payload = {
            "action_id": ca_id,
            "action_type": "REMEDIATION_DRAFT",
            "finding_id": f["finding_id"],
            "related_finding_id": f["finding_id"],
            "provision_id": provision["id"],
            "related_provision_id": provision["id"],
            "document_id": provision["document_id"],
            "related_document_id": provision["document_id"],
            "legal_source_label": legal_source_label,
            "affected_sop_and_section": f["affected_sop_and_section"],
            "risk_rationale": f["severity_rationale"],
            "responsible_role": role_pack["responsible"],
            "reviewer": role_pack["reviewer"],
            "approval_authority": role_pack["approver"],
            "required_action": f["required_next_action"],
            "internal_deadline": "Set internally after confirming applicability (e.g., 14–30 days).",
            "internal_target_deadline": "Set internally after confirming applicability (e.g., 14–30 days).",
            "statutory_deadline": None,  # Never fabricate statutory deadline!
            "required_evidence": f["missing_evidence"],
            "evidence_status": f["evidence_status"],
            "status": "OPEN",
            "history": [],
        }
        if persist_actions and db is not None and hasattr(db, "upsert_verified_corrective_action"):
            try:
                stored = db.upsert_verified_corrective_action(workspace_id=workspace_id, data=ca_payload)
                ca_payload.update(stored)
            except Exception:
                pass
        corrective_actions.append(ca_payload)

    # Full 10-Step Traceability Chain
    primary_map = sop_mappings[0] if sop_mappings else None
    primary_finding = findings[0] if findings else None
    primary_action = corrective_actions[0] if corrective_actions else None
    plain_exp = _plain_language_for_verified_provision(provision)
    traceability_chain = [
        {"step": 1, "stage": "Official Document", "value": f"{doc_title} ({doc_number or 'ID pending'})", "detail": source_url},
        {"step": 2, "stage": "Verified Provision", "value": full_cit, "detail": f"Verified by {provision.get('verified_by') or 'reviewer'} at {provision.get('verified_at') or '—'}"},
        {"step": 3, "stage": "Legal Obligation", "value": plain_exp, "detail": amendment_info["summary"]},
        {"step": 4, "stage": "Company Applicability", "value": app_info["classification"], "detail": app_info["rationale"]},
        {"step": 5, "stage": "SOP", "value": primary_map["sop_name"] if primary_map else "No SOP mapped yet", "detail": primary_map["why_related"] if primary_map else "Upload or draft SOP covering this provision."},
        {"step": 6, "stage": "SOP Section", "value": primary_map["sop_section"] if primary_map else "—", "detail": primary_map["procedure_excerpt"] if primary_map else ""},
        {"step": 7, "stage": "Control", "value": primary_map["existing_control"] if primary_map else "Not yet identified", "detail": "Human review required to confirm operational effectiveness."},
        {"step": 8, "stage": "Required Evidence", "value": primary_finding["missing_evidence"] if primary_finding else "Compliance execution record", "detail": f"Status: {primary_finding['evidence_status'] if primary_finding else 'EVIDENCE REQUIRED'}"},
        {"step": 9, "stage": "Compliance Finding", "value": f"{primary_finding['finding_id']}: {primary_finding['title']}" if primary_finding else "None", "detail": primary_finding["severity_rationale"] if primary_finding else ""},
        {"step": 10, "stage": "Corrective Action", "value": f"{primary_action['action_id']}: {primary_action['required_action']}" if primary_action else "None", "detail": f"Owner: {primary_action['responsible_role'] if primary_action else '—'} | Status: {primary_action['status'] if primary_action else '—'}"},
    ]

    return {
        "provision_id": provision["id"],
        "document_id": provision["document_id"],
        "is_verified": True,
        "is_demo_benchmark": False,
        "review_status": "VERIFIED",
        "verified_by": provision.get("verified_by"),
        "verified_at": provision.get("verified_at"),
        "amendment_intelligence": amendment_info,
        "citation": {
            "document_title": doc_title,
            "document_number": doc_number,
            "issuing_authority": authority,
            "section_citation": full_cit,
            "chapter_label": provision.get("chapter_label"),
            "publication_date": provision.get("publication_date"),
            "effective_date": provision.get("effective_date"),
            "document_version": version_no,
            "page_number": provision.get("page_number"),
            "language": provision.get("language"),
            "official_url": source_url,
            "sha256_hash": provision.get("sha256_hash"),
        },
        "traceability_chain": traceability_chain,
        "A_verified_legal_requirement": verbatim,
        "B_plain_language_explanation": plain_exp,
        "C_why_applies_to_company": app_info,
        "D_related_sops_and_controls": sop_mappings,
        "E_compliance_findings": findings,
        "F_recommended_corrective_action": corrective_actions,
        "required_evidence": list(dict.fromkeys([f["missing_evidence"] for f in findings])),
        "deadlines_extracted": [d["raw"] for d in extract_deadlines(verbatim)[:5]],
    }
