"""Legal Intelligence Integrity, Source Verification, Citation Validation,
Redline Semantic Validation, Corrective Action Planning, and Human Review Gates.

Design Principles:
- Zero LLM assumptions: every verification decision is deterministic and traceable.
- High text-similarity scores NEVER override missing or unverified legal source evidence.
- Demo / hypothetical regulations and internal company policies are explicitly classified
  and can never be marked as verified statutory law.
- Statutory deadlines and penalties must be backed by the extracted source text; otherwise
  claims are flagged as LEGAL_VERIFICATION_REQUIRED.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Literal
from urllib.parse import urlparse

from rapidfuzz import fuzz

from .verification import SourceChunk, normalise_text, verify_citation

# ---------------------------------------------------------------------------
# Enumerations / Literal Types
# ---------------------------------------------------------------------------

VerificationStatus = Literal[
    "VERIFIED",
    "PARTIALLY_VERIFIED",
    "UNVERIFIED",
    "CITATION_MISMATCH",
    "OUTDATED_REFERENCE",
    "LEGAL_VERIFICATION_REQUIRED",
]

SourceClassification = Literal[
    "STATUTORY_LAW",
    "REGULATION_SRO",
    "OFFICIAL_CIRCULAR",
    "INTERNAL_POLICY",
    "DEMO_HYPOTHETICAL",
    "UNVERIFIED_EXTERNAL",
]

DeadlineType = Literal["statutory", "internal_target", "unspecified"]

HumanReviewStatus = Literal[
    "PENDING_LEGAL_REVIEW",
    "NOT_REQUIRED",
    "APPROVED_BY_COUNSEL",
    "REJECTED_BY_COUNSEL",
]

# Official Bangladesh government domain suffixes / hosts prioritized for verification.
OFFICIAL_BD_DOMAINS: tuple[str, ...] = (
    "bdlaws.minlaw.gov.bd",
    "nbr.gov.bd",
    "dpp.gov.bd",
    "www.dpp.gov.bd",
    "bb.org.bd",
    "www.bb.org.bd",
    "sec.gov.bd",
    "www.sec.gov.bd",
    "roc.gov.bd",
    "www.roc.gov.bd",
    "dife.gov.bd",
    "www.dife.gov.bd",
    "gov.bd",
)

# Keywords that indicate a text is demo/sample/hypothetical rather than official law.
_DEMO_MARKERS: tuple[str, ...] = (
    "demo",
    "hypothetical",
    "fictional",
    "sample regulation",
    "illustrative only",
    "not an official",
    "placeholder",
)

# Keywords separating internal company policy from statutory law.
_INTERNAL_POLICY_MARKERS: tuple[str, ...] = (
    "standard operating procedure",
    "company policy",
    "internal policy",
    "employee handbook",
    "sop handbook",
    "corporate sop",
    "internal guideline",
    "internal procedure",
    "operations manual",
    "code of conduct",
)

_STATUTORY_MARKERS: tuple[str, ...] = (
    "act no.",
    "act, 19",
    "act, 20",
    "ordinance",
    "bangladesh gazette",
    "statutory regulatory order",
    "s.r.o.",
    "sro no",
    "gazette notification",
    "national board of revenue",
    "ministry of law",
)

# Triggers for mandatory human legal review gates.
_LITIGATION_KEYWORDS: tuple[str, ...] = (
    "litigation",
    "lawsuit",
    "court",
    "tribunal",
    "prosecution",
    "appeal",
    "dispute",
    "injunction",
    "arbitration",
    "summons",
)

_SUBMISSION_KEYWORDS: tuple[str, ...] = (
    "regulatory submission",
    "file return",
    "tax return",
    "mushak-9.1",
    "mushak 9.1",
    "submit to nbr",
    "submit to rjsc",
    "submit to dife",
    "gazette filing",
    "official filing",
    "disclosure to regulator",
    "annual return",
)

_MANAGEMENT_DECISION_KEYWORDS: tuple[str, ...] = (
    "board approval",
    "board of directors",
    "director liability",
    "shut down",
    "closure",
    "termination",
    "license revocation",
    "restructure",
    "merger",
    "fiduciary",
    "criminal liability",
    "personal liability",
)

_DEADLINE_RE = re.compile(
    r"\b(\d+)\s*(?:-\s*)?(?:calendar\s+|working\s+|business\s+|consecutive\s+)?(day|days|week|weeks|month|months|year|years)\b",
    re.IGNORECASE,
)

_PENALTY_RE = re.compile(
    r"(?:bdt|tk\.?|৳)\s*([\d,]+(?:\.\d+)?)\s*(per\s+day|daily|per\s+month|monthly|lakh|crore)?",
    re.IGNORECASE,
)

_PERCENT_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*%")

_CLAUSE_REF_RE = re.compile(
    r"\b(section|rule|clause|article|schedule|sub-?section)\s+(\d+(?:\.\d+)*(?:\([a-z0-9]+\))*)",
    re.IGNORECASE,
)

_NEGATION_TOKENS: tuple[str, ...] = (
    "not ",
    "no ",
    "never ",
    "prohibited",
    "forbidden",
    "shall not",
    "must not",
    "cannot",
    "exempt",
    "not required",
    "no longer",
    "not mandatory",
)

_MANDATORY_TOKENS: tuple[str, ...] = (
    "shall ",
    "must ",
    "mandatory",
    "required",
    "obligated",
    "compulsory",
)


def _utc_today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def is_official_bd_url(url: str | None) -> bool:
    """Returns True only if `url` is a well-formed HTTP(S) URL on an official Bangladesh government host."""
    if not url or not isinstance(url, str):
        return False
    try:
        parsed = urlparse(url.strip())
    except Exception:
        return False
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    return any(host == d or host.endswith("." + d) for d in OFFICIAL_BD_DOMAINS)


def _parse_iso_date(value: str | None) -> date | None:
    if not value:
        return None
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", str(value))
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def extract_deadlines(text: str) -> list[dict[str, Any]]:
    """Extracts normalized numeric deadlines (e.g. 15 days, 30 calendar days, 6 months)."""
    found: list[dict[str, Any]] = []
    for m in _DEADLINE_RE.finditer(text or ""):
        num = int(m.group(1))
        unit = m.group(2).lower().rstrip("s")
        found.append({"value": num, "unit": unit, "raw": m.group(0).strip()})
    return found


def extract_penalties(text: str) -> list[dict[str, Any]]:
    """Extracts normalized BDT monetary penalty amounts from text."""
    found: list[dict[str, Any]] = []
    for m in _PENALTY_RE.finditer(text or ""):
        raw_num = m.group(1).replace(",", "")
        try:
            amount = float(raw_num)
        except ValueError:
            continue
        modifier = (m.group(2) or "").strip().lower()
        if "lakh" in modifier:
            amount *= 100_000
        elif "crore" in modifier:
            amount *= 10_000_000
        found.append({"amount_bdt": amount, "modifier": modifier or None, "raw": m.group(0).strip()})
    return found


def extract_clause_refs(text: str) -> list[tuple[str, str]]:
    """Extracts (kind, number) tuples such as ('section', '64') or ('clause', '4.2')."""
    return [(m.group(1).lower(), m.group(2).lower()) for m in _CLAUSE_REF_RE.finditer(text or "")]


def extract_percentages(text: str) -> list[float]:
    return [float(m.group(1)) for m in _PERCENT_RE.finditer(text or "")]


def classify_document_source(
    title: str,
    text: str,
    *,
    is_sample: bool = False,
    official_url: str | None = None,
    declared_type: str | None = None,
) -> SourceClassification:
    """Distinguishes statutory laws / SROs from internal company policies and demo/hypothetical texts."""
    if declared_type in (
        "STATUTORY_LAW",
        "REGULATION_SRO",
        "OFFICIAL_CIRCULAR",
        "INTERNAL_POLICY",
        "DEMO_HYPOTHETICAL",
        "UNVERIFIED_EXTERNAL",
    ):
        return declared_type  # type: ignore[return-value]

    combined = f"{title}\n{text[:2000]}".lower()

    if is_sample or any(marker in combined for marker in _DEMO_MARKERS):
        return "DEMO_HYPOTHETICAL"

    has_internal = any(marker in combined for marker in _INTERNAL_POLICY_MARKERS)
    has_statutory = any(marker in combined for marker in _STATUTORY_MARKERS)
    official_host = is_official_bd_url(official_url)

    if has_internal and not official_host:
        return "INTERNAL_POLICY"

    if "sro" in combined or "s.r.o." in combined or "statutory regulatory order" in combined:
        return "REGULATION_SRO" if (official_host or has_statutory) else "UNVERIFIED_EXTERNAL"

    if "circular" in combined:
        return "OFFICIAL_CIRCULAR" if official_host else "UNVERIFIED_EXTERNAL"

    if has_statutory and official_host:
        return "STATUTORY_LAW"

    if has_internal:
        return "INTERNAL_POLICY"

    return "UNVERIFIED_EXTERNAL"


# ---------------------------------------------------------------------------
# Data Structures
# ---------------------------------------------------------------------------


@dataclass
class SourceRecord:
    """Full 15-field traceable legal source verification record."""

    source_id: str
    exact_legal_instrument_name: str
    issuing_authority: str
    official_source_url: str | None
    document_number: str | None
    section_rule_clause: str | None
    publication_date: str | None
    effective_date: str | None
    amendment_status: str  # e.g. 'active', 'amended', 'unknown'
    repeal_supersession_status: str  # e.g. 'in_force', 'repealed', 'superseded', 'unknown'
    verification_date: str
    verification_method: str
    verification_status: VerificationStatus
    supporting_text_extract: str
    source_document_reference: str
    source_classification: SourceClassification = "UNVERIFIED_EXTERNAL"
    is_official_domain: bool = False
    limitations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ConfidenceBreakdown:
    """Multi-dimensional confidence calibration. No single score represents legal truth."""

    source_verification_confidence: float
    citation_accuracy: float
    regulatory_applicability_confidence: float
    legal_interpretation_confidence: float
    evidence_completeness: float
    overall_status: VerificationStatus
    limitations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CitationIntegrityResult:
    """Result of the 7-step deterministic citation integrity validator."""

    document_exists: bool
    provision_exists: bool
    extracted_provision: str
    claim_supported: bool
    verification_status: VerificationStatus
    snippet_match_score: float
    issues_detected: list[str] = field(default_factory=list)
    unsupported_deadlines: list[str] = field(default_factory=list)
    unsupported_penalties: list[str] = field(default_factory=list)
    unsupported_percentages: list[str] = field(default_factory=list)
    outdated_reference_detected: bool = False
    mismatch_reasons: list[str] = field(default_factory=list)
    source_record: SourceRecord | None = None
    confidence_breakdown: ConfidenceBreakdown | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        if self.source_record is not None:
            data["source_record"] = self.source_record.to_dict()
        if self.confidence_breakdown is not None:
            data["confidence_breakdown"] = self.confidence_breakdown.to_dict()
        return data


@dataclass
class RequirementConflict:
    """Detected contradiction between two regulatory or policy requirements."""

    conflict_id: str
    topic: str
    conflict_type: str  # 'deadline_mismatch' | 'penalty_mismatch' | 'rate_mismatch' | 'obligation_polarity'
    requirement_a: dict[str, Any]
    requirement_b: dict[str, Any]
    effective_date_comparison: str
    precedence_note: str
    severity: Literal["low", "medium", "high"] = "high"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RedlineSemanticIssue:
    issue_type: Literal[
        "duplicate_clause",
        "contradictory_instruction",
        "incorrect_numbering",
        "missing_definition",
        "inconsistent_deadline",
        "conflicting_approval_authority",
        "new_compliance_risk",
    ]
    severity: Literal["low", "medium", "high"]
    description: str
    related_clause: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RedlineAmendment:
    amendment_id: str
    clause_reference: str
    original_wording: str
    proposed_wording: str
    exact_source: str
    reason_for_amendment: str
    legal_basis: str
    impacted_department: str
    affected_obligation_ids: list[str]
    affected_sop_ids: list[str]
    approval_requirement: str
    human_legal_review_status: HumanReviewStatus
    semantic_issues: list[RedlineSemanticIssue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["semantic_issues"] = [i.to_dict() for i in self.semantic_issues]
        return data


@dataclass
class CorrectiveAction:
    """17-field corrective action item separating statutory deadlines from internal target dates."""

    action_id: str
    related_finding_id: str
    related_obligation_id: str
    related_sop_id: str
    finding_description: str
    risk_level: Literal["low", "medium", "high"]
    recommended_action: str
    responsible_department: str
    action_owner: str
    approving_authority: str
    deadline_type: DeadlineType
    target_completion_date: str | None
    required_evidence: str
    verification_method: str
    verification_owner: str
    status: str
    closure_approval: str
    ownership_gap: bool = False
    deadline_note: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
# Source Verification Engine
# ---------------------------------------------------------------------------


def _match_authoritative_law(db: Any, instrument_name: str, document_number: str | None = None) -> dict[str, Any] | None:
    """Looks up an instrument strictly inside the local authoritative `laws` table."""
    if db is None:
        return None
    target_name = normalise_text(instrument_name).lower()
    target_doc = normalise_text(document_number or "").lower()
    if not target_name and not target_doc:
        return None

    try:
        rows = db.list_laws(limit=200)
    except Exception:
        return None

    best_row: dict[str, Any] | None = None
    best_score = 0.0
    for row in rows:
        title_en = normalise_text(str(row.get("canonical_title_en") or "")).lower()
        act_no = normalise_text(str(row.get("act_number") or "")).lower()

        if target_doc and act_no and target_doc in act_no:
            return row

        score = fuzz.token_set_ratio(target_name, title_en) if target_name and title_en else 0.0
        # Require strong title alignment AND year agreement if both mention a 4-digit year.
        claim_years = set(re.findall(r"\b(?:19|20)\d{2}\b", target_name))
        law_years = set(re.findall(r"\b(?:19|20)\d{2}\b", title_en))
        if row.get("year"):
            law_years.add(str(row["year"]))
        if claim_years and law_years and not (claim_years & law_years):
            continue

        if score > best_score and score >= 82.0:
            best_score = score
            best_row = row

    return best_row


def _is_provision_present(section_ref: str | None, text: str, sections: list[dict[str, Any]] | None = None) -> tuple[bool, str]:
    """Checks whether the cited section/rule/clause exists in structured sections or raw text.

    Returns (exists, extracted_provision_text).
    """
    if not section_ref or not section_ref.strip():
        return False, ""

    norm_ref = normalise_text(section_ref).lower()
    refs = extract_clause_refs(section_ref)

    # 1. Check structured law sections if available.
    if sections:
        for sec in sections:
            label = normalise_text(f"{sec.get('number_label') or ''} {sec.get('heading') or ''}").lower()
            sec_text = str(sec.get("text") or "").strip()
            if refs:
                kind, num = refs[0]
                if re.search(rf"\b{re.escape(num)}(?:\b|\.)", label):
                    return True, f"{sec.get('number_label', '')} {sec.get('heading', '')}\n{sec_text}".strip()
            elif norm_ref in label or fuzz.partial_ratio(norm_ref, label) >= 85:
                return True, f"{sec.get('number_label', '')} {sec.get('heading', '')}\n{sec_text}".strip()
        return False, ""

    # 2. Check raw document text using explicit section/clause/rule headers.
    haystack = text or ""
    if not haystack.strip():
        return False, ""

    if refs:
        kind, num = refs[0]
        # Match e.g. "Section 64.", "Clause 4.2:", "Rule 12 -" or numbered "2. Mandatory..."
        pattern = re.compile(
            rf"(?:^|\n)\s*(?:{re.escape(kind)}\s+{re.escape(num)}|{re.escape(num)}\.)(?:\s*[:.\-\s][^\n]*)?(?:\n(?!\s*(?:section|clause|rule|article|\d+\.)\s)[^\n]*){{0,6}}",
            re.IGNORECASE,
        )
        m = pattern.search(haystack)
        if m:
            return True, m.group(0).strip()
        # Also allow inline reference ONLY if formatted explicitly as "Section N" / "Clause N"
        inline_pattern = re.compile(rf"\b{re.escape(kind)}\s+{re.escape(num)}(?![\d.])", re.IGNORECASE)
        m2 = inline_pattern.search(haystack)
        if m2:
            start = max(0, m2.start() - 60)
            end = min(len(haystack), m2.end() + 220)
            return True, haystack[start:end].strip()
        return False, ""

    # Fallback: check exact/near-exact heading line match
    for block in re.split(r"\n{2,}", haystack):
        first_line = block.splitlines()[0].strip() if block.splitlines() else ""
        if first_line and (norm_ref in first_line.lower() or fuzz.partial_ratio(norm_ref, first_line.lower()) >= 85):
            return True, block.strip()
    return False, ""


class SourceVerificationEngine:
    """Verifies legal instruments against authoritative registry metadata and official gov.bd sources."""

    def __init__(self, db: Any = None):
        self.db = db

    def verify_source(
        self,
        *,
        source_id: str | None = None,
        instrument_name: str,
        issuing_authority: str = "Unknown Authority",
        official_source_url: str | None = None,
        document_number: str | None = None,
        section_rule_clause: str | None = None,
        publication_date: str | None = None,
        effective_date: str | None = None,
        amendment_status: str = "unknown",
        repeal_supersession_status: str = "unknown",
        supporting_text_extract: str = "",
        source_document_reference: str = "",
        is_sample: bool = False,
        declared_type: str | None = None,
        source_text: str = "",
    ) -> SourceRecord:
        today = _utc_today()
        limitations: list[str] = []

        # Attempt lookup in authoritative DB tables (laws + legal_sources)
        matched_law = _match_authoritative_law(self.db, instrument_name, document_number)
        resolved_source_id = source_id or ""
        resolved_url = official_source_url
        resolved_doc_no = document_number
        resolved_authority = issuing_authority
        resolved_pub = publication_date
        resolved_eff = effective_date
        resolved_amend = amendment_status
        resolved_repeal = repeal_supersession_status
        resolved_ref = source_document_reference or instrument_name

        if matched_law:
            resolved_source_id = resolved_source_id or matched_law.get("id", "")
            resolved_doc_no = resolved_doc_no or matched_law.get("act_number")
            resolved_authority = (
                resolved_authority
                if resolved_authority and resolved_authority != "Unknown Authority"
                else matched_law.get("issuing_body") or "Government of Bangladesh"
            )
            law_status = str(matched_law.get("status") or "unknown").lower()
            if law_status in ("repealed", "superseded"):
                resolved_repeal = law_status
            elif law_status in ("active", "in_force", "amended"):
                resolved_repeal = "in_force" if law_status != "amended" else "amended"
                resolved_amend = law_status

            if self.db is not None and not resolved_url:
                try:
                    cur_ver = self.db.get_current_law_version(matched_law["id"])
                    if cur_ver and cur_ver.get("source_url"):
                        resolved_url = cur_ver["source_url"]
                        resolved_ref = resolved_ref or f"{matched_law['id']}:{cur_ver['id']}"
                except Exception:
                    pass

        # Also check custom authoritative legal_sources registry if present
        if not matched_law and self.db is not None and hasattr(self.db, "find_legal_source"):
            try:
                reg_src = self.db.find_legal_source(instrument_name, document_number)
                if reg_src:
                    resolved_source_id = resolved_source_id or reg_src.get("source_id", "")
                    resolved_url = resolved_url or reg_src.get("official_source_url")
                    resolved_doc_no = resolved_doc_no or reg_src.get("document_number")
                    resolved_authority = reg_src.get("issuing_authority") or resolved_authority
                    resolved_pub = resolved_pub or reg_src.get("publication_date")
                    resolved_eff = resolved_eff or reg_src.get("effective_date")
                    resolved_amend = reg_src.get("amendment_status") or resolved_amend
                    resolved_repeal = reg_src.get("repeal_supersession_status") or resolved_repeal
                    resolved_ref = resolved_ref or reg_src.get("source_document_reference") or instrument_name
                    if reg_src.get("is_sample"):
                        is_sample = True
                    if not source_text and reg_src.get("supporting_text_extract"):
                        source_text = reg_src["supporting_text_extract"]
            except Exception:
                pass

        classification = classify_document_source(
            instrument_name,
            f"{source_text}\n{supporting_text_extract}",
            is_sample=is_sample,
            official_url=resolved_url,
            declared_type=declared_type,
        )
        official_ok = is_official_bd_url(resolved_url)

        # Determine strict verification status
        verification_method = "registry_and_domain_check"
        if classification == "DEMO_HYPOTHETICAL":
            status: VerificationStatus = "LEGAL_VERIFICATION_REQUIRED"
            verification_method = "sample_disclosure_gate"
            limitations.append(
                "Source is marked as demo/hypothetical sample data, not a verified official government instrument."
            )
        elif classification == "INTERNAL_POLICY":
            status = "PARTIALLY_VERIFIED" if supporting_text_extract.strip() else "UNVERIFIED"
            verification_method = "internal_document_classification"
            limitations.append(
                "Classified as internal company policy, not a statutory obligation enacted by government authority."
            )
        elif resolved_repeal in ("repealed", "superseded"):
            status = "OUTDATED_REFERENCE"
            verification_method = "temporal_supersession_check"
            limitations.append(
                f"Instrument status is '{resolved_repeal}'. Confirm the current amended or replacement statute."
            )
        elif not matched_law and not official_ok:
            status = "UNVERIFIED"
            limitations.append(
                "Legal instrument could not be matched in the authoritative registry and lacks an official government source URL."
            )
        elif not official_ok:
            status = "PARTIALLY_VERIFIED"
            limitations.append(
                "Instrument exists in local registry, but no verified official Bangladesh government URL (gov.bd) is attached."
            )
        elif matched_law and str(matched_law.get("publish_state") or "") != "published":
            status = "LEGAL_VERIFICATION_REQUIRED"
            limitations.append(
                f"Instrument publish state is '{matched_law.get('publish_state')}'; awaiting verification review."
            )
        elif not resolved_pub and not resolved_eff:
            status = "PARTIALLY_VERIFIED"
            limitations.append(
                "Publication date and effective date are missing; temporal validity cannot be fully confirmed."
            )
        elif not supporting_text_extract.strip():
            status = "LEGAL_VERIFICATION_REQUIRED"
            limitations.append("No verbatim supporting text extract was attached for independent verification.")
        else:
            status = "VERIFIED"

        return SourceRecord(
            source_id=resolved_source_id or f"src-unverified-{abs(hash(instrument_name)) % 10_000_000}",
            exact_legal_instrument_name=instrument_name.strip() or "Unnamed Legal Instrument",
            issuing_authority=resolved_authority.strip() or "Unknown Authority",
            official_source_url=resolved_url,
            document_number=resolved_doc_no,
            section_rule_clause=section_rule_clause,
            publication_date=resolved_pub,
            effective_date=resolved_eff,
            amendment_status=resolved_amend,
            repeal_supersession_status=resolved_repeal,
            verification_date=today,
            verification_method=verification_method,
            verification_status=status,
            supporting_text_extract=supporting_text_extract.strip(),
            source_document_reference=resolved_ref,
            source_classification=classification,
            is_official_domain=official_ok,
            limitations=limitations,
        )


# ---------------------------------------------------------------------------
# 7-Step Citation Integrity Validator
# ---------------------------------------------------------------------------


def _claim_supports_numeric_values(
    claim_text: str,
    evidence_text: str,
) -> tuple[list[str], list[str], list[str]]:
    """Checks deadlines, penalties, and percentages claimed in `claim_text` against `evidence_text`.

    Returns (unsupported_deadlines, unsupported_penalties, unsupported_percentages).
    """
    claim_deadlines = extract_deadlines(claim_text)
    ev_deadlines = extract_deadlines(evidence_text)
    ev_dl_set = {(d["value"], d["unit"]) for d in ev_deadlines}
    unsupported_dl = [d["raw"] for d in claim_deadlines if (d["value"], d["unit"]) not in ev_dl_set]

    claim_penalties = extract_penalties(claim_text)
    ev_penalties = extract_penalties(evidence_text)
    ev_pen_amounts = {p["amount_bdt"] for p in ev_penalties}
    unsupported_pen = [p["raw"] for p in claim_penalties if p["amount_bdt"] not in ev_pen_amounts]

    claim_pcts = extract_percentages(claim_text)
    ev_pcts = set(extract_percentages(evidence_text))
    unsupported_pct = [f"{p:g}%" for p in claim_pcts if p not in ev_pcts]

    return unsupported_dl, unsupported_pen, unsupported_pct


class CitationIntegrityValidator:
    """7-step deterministic citation validation engine."""

    def __init__(self, db: Any = None, quote_threshold: float = 0.75):
        self.db = db
        self.quote_threshold = quote_threshold
        self.source_engine = SourceVerificationEngine(db=db)

    def validate(
        self,
        *,
        claim_text: str,
        cited_instrument: str,
        cited_section: str | None = None,
        cited_snippet: str = "",
        source_chunks: list[SourceChunk] | None = None,
        official_source_url: str | None = None,
        document_number: str | None = None,
        issuing_authority: str = "Unknown Authority",
        publication_date: str | None = None,
        effective_date: str | None = None,
        amendment_status: str = "unknown",
        repeal_supersession_status: str = "unknown",
        is_sample: bool = False,
        declared_type: str | None = None,
        source_document_reference: str = "",
        outdated_compared_to: str | None = None,
        source_id: str | None = None,
    ) -> CitationIntegrityResult:
        issues: list[str] = []
        mismatch_reasons: list[str] = []
        limitations: list[str] = []

        # Step 1: Check whether the cited document exists in authoritative sources.
        matched_law = _match_authoritative_law(self.db, cited_instrument, document_number)
        law_sections: list[dict[str, Any]] = []
        combined_source_text = ""

        if matched_law and self.db is not None:
            try:
                cur_ver = self.db.get_current_law_version(matched_law["id"])
                if cur_ver:
                    law_sections = self.db.list_law_sections(cur_ver["id"])
                    combined_source_text = "\n\n".join(
                        f"{s.get('number_label', '')} {s.get('heading', '')}\n{s.get('text', '')}".strip()
                        for s in law_sections
                    )
            except Exception:
                law_sections = []

        if not combined_source_text and source_chunks:
            combined_source_text = "\n\n".join(f"{c.section}\n{c.text}".strip() for c in source_chunks)

        document_exists = bool(matched_law is not None or (source_chunks and len(source_chunks) > 0))
        is_demo = is_sample or classify_document_source(
            cited_instrument, combined_source_text, is_sample=is_sample, official_url=official_source_url, declared_type=declared_type
        ) == "DEMO_HYPOTHETICAL"

        # Step 2 & 3: Check whether the cited provision exists and extract its text.
        provision_exists = False
        extracted_provision = ""
        if cited_section and (law_sections or combined_source_text):
            provision_exists, extracted_provision = _is_provision_present(
                cited_section, combined_source_text, law_sections if law_sections else None
            )
            if not provision_exists:
                mismatch_reasons.append(
                    f"Cited provision '{cited_section}' was not found in '{cited_instrument}'."
                )
                issues.append("non_existent_clause")
        elif source_chunks and cited_snippet.strip():
            # When section wasn't explicitly validated, locate snippet inside provided chunks.
            score_tmp, best_chunk, verbatim_tmp = verify_citation(cited_snippet, source_chunks)
            if best_chunk and score_tmp >= self.quote_threshold:
                provision_exists = True
                extracted_provision = verbatim_tmp

        # Step 4: RapidFuzz snippet alignment check against the extracted/available source text.
        comparison_chunks = (
            [SourceChunk(cited_instrument, cited_section or "Extracted Provision", extracted_provision)]
            if extracted_provision
            else (source_chunks or [])
        )
        snippet_score, matched_chunk, verbatim = verify_citation(cited_snippet, comparison_chunks) if cited_snippet.strip() else (0.0, None, "")
        if not extracted_provision and matched_chunk and snippet_score >= self.quote_threshold:
            extracted_provision = verbatim

        # Check if quoted snippet mismatches source text
        if cited_snippet.strip() and snippet_score < self.quote_threshold:
            mismatch_reasons.append(
                f"Quoted text snippet matches source at only {round(snippet_score * 100)}% (below {round(self.quote_threshold * 100)}% threshold)."
            )
            issues.append("misquoted_or_unmatched_snippet")

        # Step 5: Verify numeric deadlines, penalties, and percentages in the claim against extracted text.
        evidence_for_claim = extracted_provision or (matched_chunk.text if matched_chunk and snippet_score >= self.quote_threshold else "")
        unsupported_dl, unsupported_pen, unsupported_pct = _claim_supports_numeric_values(
            f"{claim_text} {cited_snippet}",
            evidence_for_claim if evidence_for_claim else "",
        )
        if unsupported_dl:
            issues.append("unsupported_deadline")
            mismatch_reasons.append(
                f"Claimed deadline(s) not supported by cited source text: {', '.join(unsupported_dl)}."
            )
        if unsupported_pen:
            issues.append("unsupported_penalty")
            mismatch_reasons.append(
                f"Claimed penalty amount(s) not supported by cited source text: {', '.join(unsupported_pen)}."
            )
        if unsupported_pct:
            issues.append("unsupported_percentage")
            mismatch_reasons.append(
                f"Claimed percentage(s) not supported by cited source text: {', '.join(unsupported_pct)}."
            )

        # Step 6: Outdated / superseded check.
        outdated_detected = bool(
            outdated_compared_to
            or repeal_supersession_status in ("repealed", "superseded")
            or (matched_law and str(matched_law.get("status") or "").lower() in ("repealed", "superseded"))
        )
        if outdated_detected:
            issues.append("outdated_reference")
            reason = (
                f"Superseded by verified newer instrument: {outdated_compared_to}."
                if outdated_compared_to
                else f"Instrument is marked '{repeal_supersession_status}'."
            )
            mismatch_reasons.append(reason)

        # Build traceable SourceRecord
        source_record = self.source_engine.verify_source(
            source_id=source_id,
            instrument_name=cited_instrument,
            issuing_authority=issuing_authority,
            official_source_url=official_source_url,
            document_number=document_number,
            section_rule_clause=cited_section,
            publication_date=publication_date,
            effective_date=effective_date,
            amendment_status=amendment_status,
            repeal_supersession_status=repeal_supersession_status,
            supporting_text_extract=extracted_provision or cited_snippet,
            source_document_reference=source_document_reference or cited_instrument,
            is_sample=is_demo,
            declared_type=declared_type,
            source_text=combined_source_text,
        )
        limitations.extend(source_record.limitations)

        # Step 7: Assign strict verification status — NEVER mark VERIFIED if source/provision/claims fail!
        claim_supported = (
            bool(evidence_for_claim)
            and not unsupported_dl
            and not unsupported_pen
            and not unsupported_pct
            and (not cited_snippet.strip() or snippet_score >= self.quote_threshold)
        )

        if outdated_detected:
            status: VerificationStatus = "OUTDATED_REFERENCE"
        elif source_record.source_classification == "DEMO_HYPOTHETICAL":
            status = "LEGAL_VERIFICATION_REQUIRED"
        elif source_record.source_classification == "UNVERIFIED_EXTERNAL" and not matched_law:
            status = "UNVERIFIED"
        elif cited_section and document_exists and not provision_exists:
            status = "CITATION_MISMATCH"
        elif not document_exists:
            status = "UNVERIFIED"
        elif cited_snippet.strip() and snippet_score < self.quote_threshold:
            status = "CITATION_MISMATCH"
        elif unsupported_dl or unsupported_pen or unsupported_pct:
            status = "LEGAL_VERIFICATION_REQUIRED"
        elif source_record.source_classification == "INTERNAL_POLICY":
            status = "PARTIALLY_VERIFIED" if claim_supported else "UNVERIFIED"
        elif source_record.verification_status == "VERIFIED" and provision_exists and claim_supported:
            status = "VERIFIED"
        elif source_record.verification_status == "PARTIALLY_VERIFIED" and claim_supported:
            status = "PARTIALLY_VERIFIED"
        else:
            status = "LEGAL_VERIFICATION_REQUIRED"

        # Calibrated 5-dimension confidence breakdown (missing source evidence strictly caps scores).
        src_conf = (
            0.95
            if source_record.verification_status == "VERIFIED"
            else 0.60
            if source_record.verification_status == "PARTIALLY_VERIFIED"
            else 0.25
            if source_record.source_classification == "DEMO_HYPOTHETICAL"
            else 0.10
        )
        cite_acc = (
            round(snippet_score, 2)
            if (provision_exists and cited_snippet.strip())
            else 0.85
            if (provision_exists and not cited_snippet.strip())
            else 0.15
        )
        if unsupported_dl or unsupported_pen or unsupported_pct:
            interp_conf = 0.25
            limitations.append(
                "Numeric requirements (deadline/penalty/percentage) in the claim are not backed by extracted source text."
            )
        elif claim_supported and src_conf >= 0.9:
            interp_conf = 0.80
        elif claim_supported:
            interp_conf = 0.50
        else:
            interp_conf = 0.20

        applicability_conf = 0.75 if (document_exists and not outdated_detected and src_conf >= 0.6) else 0.35
        evidence_completeness = round(
            sum(
                [
                    0.25 if document_exists else 0.0,
                    0.25 if provision_exists else 0.0,
                    0.20 if source_record.is_official_domain else 0.0,
                    0.15 if (source_record.publication_date or source_record.effective_date) else 0.0,
                    0.15 if claim_supported else 0.0,
                ]
            ),
            2,
        )

        # Hard invariant: high scores never mask missing source evidence.
        if status in ("UNVERIFIED", "LEGAL_VERIFICATION_REQUIRED", "CITATION_MISMATCH"):
            limitations.append("High text-similarity cannot override missing or unverified legal source evidence.")

        breakdown = ConfidenceBreakdown(
            source_verification_confidence=round(src_conf, 2),
            citation_accuracy=round(cite_acc, 2),
            regulatory_applicability_confidence=round(applicability_conf, 2),
            legal_interpretation_confidence=round(interp_conf, 2),
            evidence_completeness=evidence_completeness,
            overall_status=status,
            limitations=list(dict.fromkeys(limitations)),
        )

        return CitationIntegrityResult(
            document_exists=document_exists,
            provision_exists=provision_exists,
            extracted_provision=extracted_provision,
            claim_supported=claim_supported,
            verification_status=status,
            snippet_match_score=round(snippet_score, 2),
            issues_detected=list(dict.fromkeys(issues)),
            unsupported_deadlines=unsupported_dl,
            unsupported_penalties=unsupported_pen,
            unsupported_percentages=unsupported_pct,
            outdated_reference_detected=outdated_detected,
            mismatch_reasons=list(dict.fromkeys(mismatch_reasons)),
            source_record=source_record,
            confidence_breakdown=breakdown,
        )


# ---------------------------------------------------------------------------
# Conflict, Evidence Gap, and Ownership Gap Detectors
# ---------------------------------------------------------------------------


def _topic_keywords(text: str) -> set[str]:
    stop = {"the", "and", "for", "with", "that", "this", "from", "shall", "must", "will", "within", "every", "all", "are", "was"}
    words = re.findall(r"[a-z]{4,}", (text or "").lower())
    return {w for w in words if w not in stop}


def _compare_effective_dates(date_a: str | None, date_b: str | None, label_a: str, label_b: str) -> tuple[str, str]:
    da = _parse_iso_date(date_a)
    db = _parse_iso_date(date_b)
    if da and db:
        if da > db:
            return (
                f"{label_a} ({date_a}) is newer than {label_b} ({date_b}).",
                f"Later effective date favors '{label_a}', subject to human legal review.",
            )
        if db > da:
            return (
                f"{label_b} ({date_b}) is newer than {label_a} ({date_a}).",
                f"Later effective date favors '{label_b}', subject to human legal review.",
            )
        return (
            f"Both sources share effective date {date_a}.",
            "Same effective date; legal counsel must resolve statutory hierarchy.",
        )
    return (
        "Effective date comparison incomplete (one or both dates missing).",
        "Cannot determine precedence automatically; LEGAL VERIFICATION REQUIRED.",
    )


def detect_requirement_conflicts(requirements: list[dict[str, Any]]) -> list[RequirementConflict]:
    """Compares requirements pairwise for deadline, penalty, rate, or polarity conflicts.

    Each item accepts: id, text, source, effective_date (optional), verification_status (optional).
    """
    conflicts: list[RequirementConflict] = []
    idx = 0
    for i in range(len(requirements)):
        for j in range(i + 1, len(requirements)):
            a, b = requirements[i], requirements[j]
            text_a = str(a.get("text") or "")
            text_b = str(b.get("text") or "")
            kw_a, kw_b = _topic_keywords(text_a), _topic_keywords(text_b)
            overlap = kw_a & kw_b
            # Need meaningful topical overlap before flagging contradiction.
            if len(overlap) < 2 and fuzz.token_set_ratio(text_a, text_b) < 45:
                continue

            src_a = str(a.get("source") or a.get("id") or f"req-{i + 1}")
            src_b = str(b.get("source") or b.get("id") or f"req-{j + 1}")
            eff_cmp, prec = _compare_effective_dates(a.get("effective_date"), b.get("effective_date"), src_a, src_b)
            topic = ", ".join(sorted(list(overlap))[:4]) or "regulatory requirement"

            # 1. Deadline conflict
            dl_a = extract_deadlines(text_a)
            dl_b = extract_deadlines(text_b)
            if dl_a and dl_b:
                set_a = {(d["value"], d["unit"]) for d in dl_a}
                set_b = {(d["value"], d["unit"]) for d in dl_b}
                if set_a.isdisjoint(set_b):
                    idx += 1
                    conflicts.append(
                        RequirementConflict(
                            conflict_id=f"CONF-{idx:03d}",
                            topic=topic,
                            conflict_type="deadline_mismatch",
                            requirement_a=a,
                            requirement_b=b,
                            effective_date_comparison=eff_cmp,
                            precedence_note=prec,
                        )
                    )
                    continue

            # 2. Penalty conflict
            pen_a = extract_penalties(text_a)
            pen_b = extract_penalties(text_b)
            if pen_a and pen_b:
                amts_a = {p["amount_bdt"] for p in pen_a}
                amts_b = {p["amount_bdt"] for p in pen_b}
                if amts_a.isdisjoint(amts_b):
                    idx += 1
                    conflicts.append(
                        RequirementConflict(
                            conflict_id=f"CONF-{idx:03d}",
                            topic=topic,
                            conflict_type="penalty_mismatch",
                            requirement_a=a,
                            requirement_b=b,
                            effective_date_comparison=eff_cmp,
                            precedence_note=prec,
                        )
                    )
                    continue

            # 3. Rate / percentage conflict
            pct_a = set(extract_percentages(text_a))
            pct_b = set(extract_percentages(text_b))
            if pct_a and pct_b and pct_a.isdisjoint(pct_b):
                idx += 1
                conflicts.append(
                    RequirementConflict(
                        conflict_id=f"CONF-{idx:03d}",
                        topic=topic,
                        conflict_type="rate_mismatch",
                        requirement_a=a,
                        requirement_b=b,
                        effective_date_comparison=eff_cmp,
                        precedence_note=prec,
                    )
                )
                continue

            # 4. Mandatory vs negated/optional polarity conflict
            low_a, low_b = text_a.lower(), text_b.lower()
            neg_a = any(t in low_a for t in _NEGATION_TOKENS)
            neg_b = any(t in low_b for t in _NEGATION_TOKENS)
            mand_a = any(t in low_a for t in _MANDATORY_TOKENS)
            mand_b = any(t in low_b for t in _MANDATORY_TOKENS)
            if (mand_a and neg_b and not neg_a) or (mand_b and neg_a and not neg_b):
                idx += 1
                conflicts.append(
                    RequirementConflict(
                        conflict_id=f"CONF-{idx:03d}",
                        topic=topic,
                        conflict_type="obligation_polarity",
                        requirement_a=a,
                        requirement_b=b,
                        effective_date_comparison=eff_cmp,
                        precedence_note=prec,
                    )
                )

    return conflicts


def detect_evidence_gaps(obligation: dict[str, Any]) -> dict[str, Any]:
    """Detects whether a compliance obligation lacks supporting source evidence."""
    evidence = str(
        obligation.get("supporting_evidence")
        or obligation.get("evidence_extract")
        or obligation.get("citation_text_snippet")
        or ""
    ).strip()
    source_url = str(obligation.get("official_source_url") or "").strip()
    source_ref = str(obligation.get("source_document_reference") or obligation.get("source") or "").strip()

    missing: list[str] = []
    if not evidence:
        missing.append("supporting_text_extract")
    if not source_ref and not source_url:
        missing.append("traceable_source_reference")

    has_gap = bool(missing)
    return {
        "has_evidence_gap": has_gap,
        "missing_fields": missing,
        "status": "EVIDENCE_GAP" if has_gap else "EVIDENCE_ATTACHED",
        "human_review_required": has_gap,
    }


def detect_ownership_gaps(obligation: dict[str, Any]) -> dict[str, Any]:
    """Detects whether an obligation lacks a responsible department or named owner."""
    dept = str(obligation.get("responsible_department") or "").strip()
    owner = str(obligation.get("action_owner") or "").strip()
    unassigned_markers = {"", "tbd", "unassigned", "unknown", "none", "n/a"}

    missing: list[str] = []
    if dept.lower() in unassigned_markers:
        missing.append("responsible_department")
    if owner.lower() in unassigned_markers:
        missing.append("action_owner")

    has_gap = bool(missing)
    return {
        "has_ownership_gap": has_gap,
        "missing_fields": missing,
        "status": "OWNERSHIP_GAP" if has_gap else "OWNED",
    }


# ---------------------------------------------------------------------------
# SOP Redline Semantic Validation Engine
# ---------------------------------------------------------------------------

_SECTION_NUM_RE = re.compile(r"(?:section|clause|rule)\s+(\d+(?:\.\d+)*)", re.IGNORECASE)
_APPROVAL_ROLE_RE = re.compile(
    r"\b(cfo|ceo|managing director|finance director|head of finance|vat officer|compliance officer|board of directors|hr director|operations manager|general manager|legal counsel)\b",
    re.IGNORECASE,
)


def _infer_department(text: str) -> str:
    low = (text or "").lower()
    if any(k in low for k in ("vat", "mushak", "tax", "invoice", "tds", "vds", "accounting", "finance")):
        return "Finance & Tax"
    if any(k in low for k in ("worker", "leave", "maternity", "overtime", "employee", "hr", "appointment")):
        return "Human Resources"
    if any(k in low for k in ("customs", "import", "export", "bill of entry", "freight", "cargo")):
        return "Supply Chain & Customs"
    if any(k in low for k in ("environment", "etp", "emission", "fire", "safety")):
        return "Operations & EHS"
    if any(k in low for k in ("board", "agm", "rjsc", "director", "shareholder", "incorporation")):
        return "Legal & Corporate Secretarial"
    return "Compliance & Operations"


def validate_sop_redline(
    proposed_clauses: list[str],
    existing_sop_clauses: list[str],
    *,
    legal_source_ref: str,
    reason_for_amendment: str = "Align SOP wording with identified regulatory findings.",
    legal_basis: str = "Pending legal verification against official statutory instrument.",
    affected_obligation_ids: list[str] | None = None,
    affected_sop_ids: list[str] | None = None,
    statutory_verified: bool = False,
) -> list[RedlineAmendment]:
    """Produces semantically validated SOP redline amendments.

    Detects: duplicate clauses, contradictory instructions, incorrect numbering,
    missing definitions, inconsistent deadlines, conflicting approval authority,
    and changes that weaken existing controls / introduce new compliance risks.
    """
    amendments: list[RedlineAmendment] = []
    seen_numbers: set[str] = set()
    seen_normalized: list[tuple[int, str]] = []
    all_existing_text = "\n".join(existing_sop_clauses)
    defined_terms_block = all_existing_text.lower()

    for idx, proposed in enumerate(proposed_clauses, 1):
        prop_clean = proposed.strip()
        if not prop_clean:
            continue

        issues: list[RedlineSemanticIssue] = []

        # Extract section numbering
        num_match = _SECTION_NUM_RE.search(prop_clean)
        clause_ref = num_match.group(0) if num_match else f"Clause Draft {idx}"

        # Match closest existing SOP clause for clause-level comparison
        original = ""
        matched_same_section = False
        best_sim = 0.0
        for ex in existing_sop_clauses:
            sim = float(fuzz.token_set_ratio(prop_clean, ex))
            if num_match and num_match.group(0).lower() in ex.lower():
                original = ex
                matched_same_section = True
                best_sim = 100.0
                break
            if sim > best_sim:
                best_sim = sim
                original = ex
        if best_sim < 35.0:
            original = ""

        # 1. Incorrect / duplicate numbering check
        if num_match:
            sec_num = num_match.group(1)
            if sec_num in seen_numbers:
                issues.append(
                    RedlineSemanticIssue(
                        issue_type="incorrect_numbering",
                        severity="medium",
                        description=f"Duplicate section number '{sec_num}' appears multiple times in proposed amendments.",
                        related_clause=clause_ref,
                    )
                )
            seen_numbers.add(sec_num)

        # 2. Duplicate clause check
        norm_prop = normalise_text(prop_clean).lower()
        for prev_idx, prev_norm in seen_normalized:
            if fuzz.ratio(norm_prop, prev_norm) >= 88.0:
                issues.append(
                    RedlineSemanticIssue(
                        issue_type="duplicate_clause",
                        severity="medium",
                        description=f"Proposed clause substantially duplicates Draft {prev_idx}.",
                        related_clause=f"Clause Draft {prev_idx}",
                    )
                )
        seen_normalized.append((idx, norm_prop))

        # 3. Semantic conflicts against existing SOP clauses
        prop_dl = extract_deadlines(prop_clean)
        prop_roles = {m.group(1).lower() for m in _APPROVAL_ROLE_RE.finditer(prop_clean)}
        prop_low = prop_clean.lower()
        prop_neg = any(t in prop_low for t in _NEGATION_TOKENS)
        prop_mand = any(t in prop_low for t in _MANDATORY_TOKENS)

        for ex in existing_sop_clauses:
            ex_clean = ex.strip()
            if not ex_clean or (matched_same_section and ex_clean == original):
                continue
            overlap = _topic_keywords(prop_clean) & _topic_keywords(ex_clean)
            if len(overlap) < 2 and fuzz.token_set_ratio(prop_clean, ex_clean) < 40:
                continue

            # Inconsistent deadlines
            ex_dl = extract_deadlines(ex_clean)
            if prop_dl and ex_dl:
                p_set = {(d["value"], d["unit"]) for d in prop_dl}
                e_set = {(d["value"], d["unit"]) for d in ex_dl}
                if p_set.isdisjoint(e_set):
                    issues.append(
                        RedlineSemanticIssue(
                            issue_type="inconsistent_deadline",
                            severity="high",
                            description=(
                                f"Proposed deadline ({', '.join(d['raw'] for d in prop_dl)}) conflicts with "
                                f"existing SOP clause ({', '.join(d['raw'] for d in ex_dl)})."
                            ),
                            related_clause=ex_clean[:120],
                        )
                    )

            # Conflicting approval authority
            ex_roles = {m.group(1).lower() for m in _APPROVAL_ROLE_RE.finditer(ex_clean)}
            if prop_roles and ex_roles and prop_roles.isdisjoint(ex_roles):
                issues.append(
                    RedlineSemanticIssue(
                        issue_type="conflicting_approval_authority",
                        severity="medium",
                        description=(
                            f"Approval role ({', '.join(sorted(prop_roles))}) conflicts with existing SOP "
                            f"clause role ({', '.join(sorted(ex_roles))})."
                        ),
                        related_clause=ex_clean[:120],
                    )
                )

            # Contradictory instruction polarity
            ex_low = ex_clean.lower()
            ex_neg = any(t in ex_low for t in _NEGATION_TOKENS)
            ex_mand = any(t in ex_low for t in _MANDATORY_TOKENS)
            if (prop_mand and ex_neg and not prop_neg) or (prop_neg and ex_mand and not ex_neg):
                issues.append(
                    RedlineSemanticIssue(
                        issue_type="contradictory_instruction",
                        severity="high",
                        description="Proposed clause directly contradicts mandatory/prohibitive wording in an existing SOP clause.",
                        related_clause=ex_clean[:120],
                    )
                )

        # 4. Missing definitions check (e.g. Form Mushak-X or undefined acronym/term)
        for form_ref in re.findall(r"\b(?:Form\s+)?Mushak-\d+(?:\.\d+)?\b", prop_clean, re.IGNORECASE):
            if form_ref.lower() not in defined_terms_block and "definition" not in defined_terms_block:
                issues.append(
                    RedlineSemanticIssue(
                        issue_type="missing_definition",
                        severity="low",
                        description=f"References '{form_ref}' without a definition or cross-reference in the SOP.",
                        related_clause=clause_ref,
                    )
                )
                break

        # 5. New compliance risk check (removing mandatory control or lengthening deadline)
        if original:
            orig_dl = extract_deadlines(original)
            if orig_dl and prop_dl and orig_dl[0]["unit"] == prop_dl[0]["unit"]:
                if prop_dl[0]["value"] > orig_dl[0]["value"]:
                    issues.append(
                        RedlineSemanticIssue(
                            issue_type="new_compliance_risk",
                            severity="high",
                            description=(
                                f"Proposed amendment relaxes deadline from {orig_dl[0]['raw']} to {prop_dl[0]['raw']}, "
                                "which may introduce non-compliance risk."
                            ),
                            related_clause=clause_ref,
                        )
                    )
            orig_low = original.lower()
            if any(t in orig_low for t in _MANDATORY_TOKENS) and any(t in prop_low for t in ("optional", "may ", "not required", "discretionary")):
                issues.append(
                    RedlineSemanticIssue(
                        issue_type="new_compliance_risk",
                        severity="high",
                        description="Proposed amendment weakens a mandatory obligation into an optional/discretionary action.",
                        related_clause=clause_ref,
                    )
                )

        amendments.append(
            RedlineAmendment(
                amendment_id=f"AMD-{idx:03d}",
                clause_reference=clause_ref,
                original_wording=original or "(New clause — no matching existing SOP wording found)",
                proposed_wording=prop_clean,
                exact_source=legal_source_ref,
                reason_for_amendment=reason_for_amendment,
                legal_basis=legal_basis if statutory_verified else f"LEGAL VERIFICATION REQUIRED — {legal_basis}",
                impacted_department=_infer_department(prop_clean),
                affected_obligation_ids=list(affected_obligation_ids or []),
                affected_sop_ids=list(affected_sop_ids or []),
                approval_requirement="Head of Legal & Compliance + Department Head sign-off required before adoption.",
                # Never auto-approve AI-proposed amendments!
                human_legal_review_status="PENDING_LEGAL_REVIEW",
                semantic_issues=issues,
            )
        )

    return amendments


# ---------------------------------------------------------------------------
# Human Legal Review Gate
# ---------------------------------------------------------------------------


def evaluate_review_gate(
    *,
    claim_text: str,
    severity: str,
    verification_status: VerificationStatus,
    issue_type: str = "",
    has_proposed_amendment: bool = False,
    is_obligation_change: bool = False,
) -> dict[str, Any]:
    """Deterministic mandatory legal review gate.

    AI may research, analyze, and prepare draft recommendations — it must never
    represent an unverified or high-risk interpretation as an approved legal conclusion.
    """
    reasons: list[str] = []
    low = (claim_text or "").lower()

    if severity == "high":
        reasons.append("High-risk regulatory interpretation requires legal counsel review.")
    if verification_status != "VERIFIED":
        reasons.append(f"Legal source/citation status is '{verification_status}' (not fully VERIFIED).")
    if is_obligation_change or issue_type in ("conflict", "outdated_reference"):
        reasons.append("Regulatory obligation change or conflict requires legal sign-off.")
    if has_proposed_amendment:
        reasons.append("Proposed SOP amendment based on legal change requires legal review before adoption.")
    if any(k in low for k in _LITIGATION_KEYWORDS):
        reasons.append("Litigation-related or dispute recommendation requires qualified legal counsel.")
    if any(k in low for k in _SUBMISSION_KEYWORDS):
        reasons.append("Regulatory submission/filing recommendation requires pre-submission verification.")
    if any(k in low for k in _MANAGEMENT_DECISION_KEYWORDS):
        reasons.append("Legally significant management/governance decision requires executive legal review.")

    required = len(reasons) > 0
    return {
        "review_required": required,
        "review_status": "PENDING_LEGAL_REVIEW" if required else "NOT_REQUIRED",
        "review_reasons": reasons,
    }


# ---------------------------------------------------------------------------
# Structured Corrective Action Plan Builder
# ---------------------------------------------------------------------------


def build_corrective_actions(
    findings: list[dict[str, Any]],
    technical_fixes: list[str],
    *,
    document_name: str,
    default_sop_id: str,
) -> list[CorrectiveAction]:
    """Builds 17-field CorrectiveAction items separating statutory vs internal deadlines."""
    actions: list[CorrectiveAction] = []

    for idx, f in enumerate(findings, 1):
        desc = f"{f.get('issue', '')}: {f.get('explanation', '')}".strip(": ")
        dept = f.get("responsible_department") or _infer_department(desc)
        owner = f.get("action_owner") or ""
        own_gap = detect_ownership_gaps({"responsible_department": dept, "action_owner": owner})

        # Separate statutory deadlines from internal target dates — NEVER invent a statutory deadline.
        verified_status = f.get("verification_status", "LEGAL_VERIFICATION_REQUIRED")
        extracted_ev = f.get("citation", {}).get("text_snippet", "")
        ev_deadlines = extract_deadlines(extracted_ev) if verified_status == "VERIFIED" else []

        if ev_deadlines:
            deadline_type: DeadlineType = "statutory"
            target_date = None
            deadline_note = f"Statutory timeline referenced in verified source: {ev_deadlines[0]['raw']}. Set calendar due date from applicable tax/reporting period."
        else:
            deadline_type = "unspecified"
            target_date = None
            deadline_note = (
                "No verified statutory deadline confirmed. Management should assign an internal target completion date "
                "after legal verification."
            )

        sev = f.get("severity", "medium")
        risk_level: Literal["low", "medium", "high"] = sev if sev in ("low", "medium", "high") else "medium"
        rec_action = f.get("recommended_action") or (
            f"Verify applicable legal provision and update {document_name} section '{f.get('citation', {}).get('section', 'TBD')}' "
            f"to address: {f.get('issue', 'compliance gap')}."
        )

        actions.append(
            CorrectiveAction(
                action_id=f"ACT-{idx:03d}",
                related_finding_id=str(f.get("id") or f"FND-{idx:03d}"),
                related_obligation_id=str(f.get("related_obligation_id") or f"OBL-{idx:03d}"),
                related_sop_id=str(f.get("related_sop_id") or default_sop_id),
                finding_description=f.get("issue") or desc,
                risk_level=risk_level,
                recommended_action=rec_action,
                responsible_department=dept,
                action_owner=owner or "UNASSIGNED — Assign Owner",
                approving_authority="Head of Legal & Compliance / Managing Director" if risk_level == "high" else "Department Head",
                deadline_type=deadline_type,
                target_completion_date=target_date,
                required_evidence=(
                    "Approved amended SOP clause, official Gazette/SRO verification note, and signed compliance acknowledgement."
                    if risk_level == "high"
                    else "Updated SOP document and verification checklist sign-off."
                ),
                verification_method="Independent compliance & legal counsel document review",
                verification_owner="Compliance Officer / External Legal Counsel",
                status="PENDING_LEGAL_REVIEW" if f.get("human_review_required", True) else "OPEN",
                closure_approval="Pending Legal & Department Head approval",
                ownership_gap=own_gap["has_ownership_gap"],
                deadline_note=deadline_note,
            )
        )

    # Also capture operational/technical fixes as internal-target actions without fabricating statutory deadlines.
    base_idx = len(actions)
    for t_idx, fix in enumerate(technical_fixes, 1):
        dept = _infer_department(fix)
        actions.append(
            CorrectiveAction(
                action_id=f"ACT-{base_idx + t_idx:03d}",
                related_finding_id="MULTIPLE",
                related_obligation_id="OPERATIONAL",
                related_sop_id=default_sop_id,
                finding_description=fix,
                risk_level="medium",
                recommended_action=fix,
                responsible_department=dept,
                action_owner="UNASSIGNED — Assign Owner",
                approving_authority="Department Head",
                deadline_type="internal_target",
                target_completion_date=None,
                required_evidence="Configuration screenshot, updated workflow record, or training attendance log.",
                verification_method="Internal operational audit check",
                verification_owner="Compliance Coordinator",
                status="OPEN",
                closure_approval="Pending Department Head sign-off",
                ownership_gap=True,
                deadline_note="Internal operational target — not a statutory deadline.",
            )
        )

    return actions


# ---------------------------------------------------------------------------
# LEGAL SOURCE VERIFICATION SUMMARY
# ---------------------------------------------------------------------------


def build_source_verification_summary(findings: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregates legal verification telemetry for the report summary section."""
    counts: dict[str, int] = {
        "VERIFIED": 0,
        "PARTIALLY_VERIFIED": 0,
        "UNVERIFIED": 0,
        "CITATION_MISMATCH": 0,
        "OUTDATED_REFERENCE": 0,
        "LEGAL_VERIFICATION_REQUIRED": 0,
    }
    pending_reviews = 0
    demo_count = 0

    for f in findings:
        st = str(f.get("verification_status") or "LEGAL_VERIFICATION_REQUIRED")
        if st in counts:
            counts[st] += 1
        else:
            counts["LEGAL_VERIFICATION_REQUIRED"] += 1
        if f.get("human_review_required", True):
            pending_reviews += 1
        src = f.get("source_verification") or {}
        if src.get("source_classification") == "DEMO_HYPOTHETICAL":
            demo_count += 1

    return {
        "total_legal_references": len(findings),
        "verified_references": counts["VERIFIED"],
        "partially_verified_references": counts["PARTIALLY_VERIFIED"],
        "unverified_references": counts["UNVERIFIED"] + counts["LEGAL_VERIFICATION_REQUIRED"],
        "legal_verification_required_count": counts["LEGAL_VERIFICATION_REQUIRED"],
        "citation_mismatches": counts["CITATION_MISMATCH"],
        "outdated_references": counts["OUTDATED_REFERENCE"],
        "pending_legal_reviews": pending_reviews,
        "demo_or_hypothetical_references": demo_count,
    }
