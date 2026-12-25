"""Deterministic Regulatory Source Monitoring, Encoding Detection, Substantive Extraction,
Source-to-Document Identity Validation, and Multi-Dimensional Status Engine.

Strictly separates four independent status dimensions (never collapsed into one label):
- SOURCE_FETCH_STATUS:          SUCCESS | FAILED | PARTIAL | PENDING
- DOCUMENT_AUTHENTICITY_STATUS: VERIFIED | PARTIALLY_VERIFIED | UNVERIFIED
- LEGAL_STATUS:                 IN_FORCE | AMENDED | REPEALED | SUPERSEDED | UNKNOWN | LEGAL_REVIEW_REQUIRED
- CHANGE_STATUS:                NO_CHANGE | POTENTIAL_CHANGE | CONFIRMED_CHANGE | FALSE_POSITIVE
"""

from __future__ import annotations

import hashlib
import io
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any, Literal
from urllib.parse import urlparse

from pypdf import PdfReader

from .legal_integrity import is_official_bd_url

SourceFetchStatus = Literal["SUCCESS", "FAILED", "PARTIAL", "PENDING"]
DocumentAuthenticityStatus = Literal["VERIFIED", "PARTIALLY_VERIFIED", "UNVERIFIED"]
LegalStatus = Literal["IN_FORCE", "AMENDED", "REPEALED", "SUPERSEDED", "UNKNOWN", "LEGAL_REVIEW_REQUIRED"]
ChangeStatus = Literal["NO_CHANGE", "POTENTIAL_CHANGE", "CONFIRMED_CHANGE", "FALSE_POSITIVE"]

# HTML tags whose contents are layout/navigation/script/ad chrome rather than substantive legal text.
_SKIP_TAGS = frozenset({"script", "style", "noscript", "svg", "nav", "header", "footer", "aside", "form", "iframe"})

# Noise lines stripped during substantive normalization so clock/timestamp/ad churn does not trigger false positives.
_NOISE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"last\s+updated\s*:.*$", re.IGNORECASE),
    re.compile(r"printed\s+(?:on|at)\s*:.*$", re.IGNORECASE),
    re.compile(r"copyright\s*©?\s*\d{4}.*$", re.IGNORECASE),
    re.compile(r"total\s+visitors?\s*:?\s*[\d,]+", re.IGNORECASE),
    re.compile(r"page\s+generated\s+in\s+[\d.]+\s*s", re.IGNORECASE),
    re.compile(r"advertisement", re.IGNORECASE),
    re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\s*(?:am|pm)?\b", re.IGNORECASE),
)

_REPEAL_MARKERS = (
    "repealed",
    "has been repealed",
    "superseded by",
    "omitted by",
    "রহিত করা",
    "রহিত হইল",
    "বাতিল ঘোষণা",
)

_AMENDMENT_MARKERS = (
    "amended by",
    "amendment act",
    "substituted by",
    "inserted by",
    "সংশোধনী",
    "সংশোধন আইন",
)

# Canonical identity rules for known Bangladesh statutory sources (EN + BN keywords).
SOURCE_IDENTITY_RULES: dict[str, dict[str, Any]] = {
    "mon-bdlaws-labour": {
        "expected_terms": ("labour act", "labor act", "শ্রম আইন", "বাংলাদেশ শ্রম আইন"),
        "mismatch_terms": ("constitution of", "গণপ্রজাতন্ত্রী বাংলাদেশের সংবিধান", "সংবিধান"),
        "official_authority": "Ministry of Law, Justice and Parliamentary Affairs (Bangladesh Laws)",
        "document_number": "Act No. 42 of 2006",
        "is_portal_index": False,
        "notes": "Official statutory text of the Bangladesh Labour Act, 2006 (বাংলাদেশ শ্রম আইন, ২০০৬).",
    },
    "mon-bdlaws-tax": {
        "expected_terms": ("income tax act", "income tax acts", "আয়কর আইন", "income tax"),
        "mismatch_terms": ("palli unnayan", "পল্লী উন্নয়ন একাডেমি", "রংপুর আইন"),
        "official_authority": "National Board of Revenue (NBR), Bangladesh",
        "document_number": "Income Tax Acts Portal",
        "is_portal_index": True,
        "notes": "Official NBR Income Tax Acts index linking statutory Income Tax Act documents.",
    },
    "mon-nbr-vat": {
        "expected_terms": ("vat sro", "vat sros", "value added tax", "মূসক", "এসআরও"),
        "mismatch_terms": ("palli unnayan", "constitution of"),
        "official_authority": "National Board of Revenue (NBR), Bangladesh",
        "document_number": "VAT SRO Portal Index",
        "is_portal_index": True,
        "notes": (
            "Official NBR VAT SRO portal index. Note: the bundled 'NBR VAT SRO Clause 4.2' benchmark "
            "is a demo/hypothetical scenario and MUST remain LEGAL_REVIEW_REQUIRED until linked to a "
            "verified official Gazette SRO number and clause."
        ),
    },
}


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def decode_http_bytes(raw: bytes, content_type: str = "") -> str:
    """Decodes HTTP response bytes accurately, handling UTF-16BE/LE BOMs (used by bdlaws.minlaw.gov.bd)."""
    if not raw:
        return ""
    if raw.startswith(b"\xfe\xff") or raw.startswith(b"\xff\xfe"):
        return raw.decode("utf-16", errors="replace")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig", errors="replace")
    # Heuristic for BOM-less UTF-16 ASCII HTML
    sample = raw[:200]
    if len(sample) >= 24:
        if sample[1::2].count(0) > len(sample) * 0.35:
            return raw.decode("utf-16-le", errors="replace")
        if sample[0::2].count(0) > len(sample) * 0.35:
            return raw.decode("utf-16-be", errors="replace")
    m = re.search(r"charset=([a-zA-Z0-9_\-]+)", content_type or "", re.IGNORECASE)
    if m:
        try:
            return raw.decode(m.group(1), errors="replace")
        except LookupError:
            pass
    return raw.decode("utf-8", errors="replace")


class _SubstantiveHTMLParser(HTMLParser):
    """Extracts document title, primary headings, and substantive legal body while skipping chrome/ads."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self._skip_stack: list[str] = []
        self._in_title = False
        self._in_heading: str | None = None
        self.title_parts: list[str] = []
        self.headings: list[str] = []
        self._current_heading: list[str] = []
        self.body_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in ("meta", "link", "br", "hr", "img", "input", "source", "area", "base", "col", "embed", "param", "track", "wbr"):
            return
        if self._skip_stack:
            self._skip_stack.append(t)
            return
        attr_map = {k.lower(): (v or "").lower() for k, v in attrs}
        cls_id = f"{attr_map.get('class', '')} {attr_map.get('id', '')}"
        if t in _SKIP_TAGS or any(tok in cls_id for tok in ("cookie-banner", "advertisement", "ad-banner", "navbar", "footer-wrapper", "breadcrumb")):
            self._skip_stack.append(t)
            return
        if t == "title":
            self._in_title = True
        elif t in ("h1", "h2", "h3"):
            self._in_heading = t
            self._current_heading = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if self._skip_stack:
            if t in self._skip_stack:
                while self._skip_stack:
                    popped = self._skip_stack.pop()
                    if popped == t:
                        break
            return
        if t == "title":
            self._in_title = False
        elif t == self._in_heading:
            h_text = re.sub(r"\s+", " ", " ".join(self._current_heading)).strip()
            if h_text:
                self.headings.append(h_text)
            self._in_heading = None
            self._current_heading = []

    def handle_data(self, data: str) -> None:
        text = re.sub(r"\s+", " ", data).strip()
        if not text:
            return
        if self._in_title:
            self.title_parts.append(text)
        if self._skip_stack:
            return
        if self._in_heading:
            self._current_heading.append(text)
        self.body_parts.append(text)


def extract_substantive_html(html: str) -> dict[str, Any]:
    """Extracts title, headings, normalized substantive text, raw hash, and substantive content hash."""
    raw_hash = hashlib.sha256((html or "").encode("utf-8", errors="replace")).hexdigest()
    # Extract <title> even if located inside <head> (parser skips header only, keeps head/title)
    parser = _SubstantiveHTMLParser()
    try:
        parser.feed(html or "")
    except Exception as exc:
        return {
            "status": "FAILED",
            "title": "",
            "headings": [],
            "text": "",
            "raw_hash": raw_hash,
            "content_hash": "",
            "error": f"HTML parse error: {exc}",
        }

    title = re.sub(r"\s+", " ", " ".join(parser.title_parts)).strip()
    if not title:
        # Fallback regex for malformed pages
        m = re.search(r"<title[^>]*>(.*?)</title>", html or "", re.IGNORECASE | re.DOTALL)
        if m:
            title = re.sub(r"<[^>]+>|\s+", " ", m.group(1)).strip()

    cleaned_lines: list[str] = []
    for part in parser.body_parts:
        line = part
        for pat in _NOISE_PATTERNS:
            line = pat.sub("", line).strip()
        if len(line) >= 3:
            cleaned_lines.append(line)

    normalized_text = "\n".join(cleaned_lines).strip()
    substantive_hash = hashlib.sha256(normalized_text.encode("utf-8")).hexdigest() if normalized_text else ""

    status = "SUCCESS" if normalized_text else "FAILED"
    return {
        "status": status,
        "title": title,
        "headings": parser.headings[:10],
        "text": normalized_text,
        "raw_hash": raw_hash,
        "content_hash": substantive_hash,
        "error": None if normalized_text else "No substantive legal text could be extracted from HTML.",
    }


def extract_pdf_bytes(raw: bytes) -> dict[str, Any]:
    """Extracts text from PDF bytes using pypdf; fails honestly on corrupt/image-only PDFs."""
    raw_hash = hashlib.sha256(raw).hexdigest()
    if not raw or not raw.lstrip().startswith(b"%PDF"):
        return {
            "status": "FAILED",
            "title": "",
            "headings": [],
            "text": "",
            "raw_hash": raw_hash,
            "content_hash": "",
            "error": "Invalid PDF payload (missing %PDF header).",
        }
    try:
        reader = PdfReader(io.BytesIO(raw))
        meta_title = str(reader.metadata.title).strip() if (reader.metadata and reader.metadata.title) else ""
        pages_text = [(page.extract_text() or "").strip() for page in reader.pages]
        full_text = "\n\n".join(p for p in pages_text if p).strip()
        if not full_text:
            return {
                "status": "FAILED",
                "title": meta_title,
                "headings": [],
                "text": "",
                "raw_hash": raw_hash,
                "content_hash": "",
                "error": "PDF contains no extractable text (possibly scanned image-only PDF).",
            }
        norm_text = re.sub(r"\s+", " ", full_text).strip()
        content_hash = hashlib.sha256(norm_text.encode("utf-8")).hexdigest()
        return {
            "status": "SUCCESS",
            "title": meta_title or full_text.splitlines()[0][:120].strip(),
            "headings": [line.strip()[:120] for line in full_text.splitlines()[:5] if line.strip()],
            "text": full_text,
            "raw_hash": raw_hash,
            "content_hash": content_hash,
            "error": None,
        }
    except Exception as exc:
        return {
            "status": "FAILED",
            "title": "",
            "headings": [],
            "text": "",
            "raw_hash": raw_hash,
            "content_hash": "",
            "error": f"PDF extraction failed: {exc}",
        }


def validate_source_document_match(
    *,
    source_id: str,
    expected_title: str,
    retrieved_title: str,
    retrieved_headings: list[str] | None = None,
    retrieved_text: str = "",
    expected_terms: tuple[str, ...] | None = None,
    mismatch_terms: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Validates that a fetched official document actually matches the expected legal instrument.

    Prevents silent mismatches such as Constitution URL mapped to Labour Act or
    Palli Unnayan Academy Act mapped to Income Tax Act 2023.
    """
    rule = SOURCE_IDENTITY_RULES.get(source_id, {})
    exp_terms = tuple(t.lower() for t in (expected_terms or rule.get("expected_terms") or ()))
    bad_terms = tuple(t.lower() for t in (mismatch_terms or rule.get("mismatch_terms") or ()))

    heading_blob = " ".join(retrieved_headings or [])
    header_sample = f"{retrieved_title} {heading_blob}".lower()
    # Also inspect the very start of extracted text when title tags are minimal
    identity_sample = f"{header_sample} {retrieved_text[:1200]}".lower()

    for bad in bad_terms:
        if bad in header_sample or (bad in identity_sample and not any(et in header_sample for et in exp_terms)):
            return {
                "matched": False,
                "reason": (
                    f"CRITICAL SOURCE-DOCUMENT MISMATCH: expected '{expected_title}', "
                    f"but retrieved document identifies as '{retrieved_title or heading_blob[:100]}' "
                    f"(matched unrelated term '{bad}')."
                ),
                "mismatch_code": "SOURCE_DOCUMENT_MISMATCH",
            }

    if exp_terms:
        if any(et in header_sample for et in exp_terms) or any(et in identity_sample for et in exp_terms):
            return {
                "matched": True,
                "reason": f"Retrieved document title/headings match expected instrument '{expected_title}'.",
                "mismatch_code": None,
            }
        return {
            "matched": False,
            "reason": (
                f"SOURCE-DOCUMENT MISMATCH: expected terms {list(exp_terms)} were not found in "
                f"retrieved document '{retrieved_title or heading_blob[:100]}'."
            ),
            "mismatch_code": "SOURCE_DOCUMENT_MISMATCH",
        }

    # Generic fallback check when no explicit rule exists: require at least one significant word overlap
    stop = {"the", "act", "law", "bangladesh", "portal", "official", "of", "and", "for", "2023", "2024", "2025"}
    exp_words = {w for w in re.findall(r"[a-z]{4,}", expected_title.lower()) if w not in stop}
    if exp_words and not any(w in identity_sample for w in exp_words):
        return {
            "matched": False,
            "reason": (
                f"Retrieved document '{retrieved_title or heading_blob[:100]}' does not align with "
                f"expected source title '{expected_title}'."
            ),
            "mismatch_code": "SOURCE_DOCUMENT_MISMATCH",
        }
    return {
        "matched": True,
        "reason": "Basic source-document title overlap verified; manual legal review still advised.",
        "mismatch_code": None,
    }


def detect_legal_status(text: str, *, is_sample: bool = False, is_mismatch: bool = False) -> LegalStatus:
    """Determines LEGAL_STATUS conservatively — never guesses IN_FORCE on unverified/mismatched sources."""
    if is_sample or is_mismatch:
        return "LEGAL_REVIEW_REQUIRED"
    sample = (text or "")[:3000].lower()
    if any(m in sample for m in _REPEAL_MARKERS):
        return "REPEALED"
    if any(m in sample for m in _AMENDMENT_MARKERS):
        return "AMENDED"
    if sample.strip():
        return "UNKNOWN"
    return "UNKNOWN"


def detect_source_change(
    *,
    prev_raw_hash: str | None,
    prev_content_hash: str | None,
    new_raw_hash: str,
    new_content_hash: str,
    is_portal_index: bool = False,
) -> ChangeStatus:
    """Classifies change while filtering out non-legal HTML churn (nav, ads, timestamps, formatting)."""
    if not new_content_hash:
        return "NO_CHANGE"
    if prev_content_hash is None:
        # First baseline poll — record hash without falsely calling it a legal amendment.
        return "NO_CHANGE"
    if new_content_hash == prev_content_hash:
        if prev_raw_hash and new_raw_hash != prev_raw_hash:
            return "FALSE_POSITIVE"
        return "NO_CHANGE"
    return "POTENTIAL_CHANGE" if is_portal_index else "CONFIRMED_CHANGE"


@dataclass
class SourcePollEvaluation:
    source_id: str
    official_url: str
    official_domain: str
    official_authority: str
    http_response_status: int | None
    last_attempted_fetch: str
    last_successful_fetch: str | None
    retrieved_document_title: str
    content_hash: str
    raw_hash: str
    source_fetch_status: SourceFetchStatus
    extraction_result: str  # SUCCESS | FAILED | PARTIAL
    document_authenticity_status: DocumentAuthenticityStatus
    legal_status: LegalStatus
    change_status: ChangeStatus
    error_details: str | None = None
    mismatch_detected: bool = False
    extracted_text: str = ""
    headings: list[str] = field(default_factory=list)
    document_number: str | None = None
    is_https: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evaluate_poll_result(
    *,
    source: dict[str, Any],
    http_status: int | None,
    final_url: str,
    content_type: str,
    raw_bytes: bytes,
    fetch_error: str | None = None,
    attempted_at: str | None = None,
) -> SourcePollEvaluation:
    """Runs extraction, identity validation, 4-status classification, and change detection on a fetched response."""
    ts = attempted_at or utcnow_iso()
    src_id = str(source.get("id") or "")
    url = final_url or str(source.get("url") or "")
    parsed = urlparse(url)
    domain = (parsed.hostname or "").lower()
    is_https = parsed.scheme == "https"
    rule = SOURCE_IDENTITY_RULES.get(src_id, {})
    authority = str(source.get("official_authority") or rule.get("official_authority") or domain or "Unknown Authority")
    doc_no = source.get("document_number") or rule.get("document_number")
    is_portal = bool(rule.get("is_portal_index", False))
    expected_title = str(source.get("expected_title") or source.get("name") or "")

    # Case 1: Network/HTTP fetch failed
    if fetch_error or http_status is None or http_status >= 400:
        err = fetch_error or f"HTTP {http_status} error retrieving '{url}'."
        return SourcePollEvaluation(
            source_id=src_id,
            official_url=url,
            official_domain=domain,
            official_authority=authority,
            http_response_status=http_status,
            last_attempted_fetch=ts,
            last_successful_fetch=source.get("last_successful_fetch"),
            retrieved_document_title="",
            content_hash=source.get("last_hash") or "",
            raw_hash=source.get("last_raw_hash") or "",
            source_fetch_status="FAILED",
            extraction_result="FAILED",
            document_authenticity_status="UNVERIFIED",
            legal_status="UNKNOWN",
            change_status="NO_CHANGE",
            error_details=err,
            document_number=doc_no,
            is_https=is_https,
        )

    # Case 2: Extract document body (PDF vs HTML vs Plain text)
    ctype = (content_type or "").lower()
    if "pdf" in ctype or raw_bytes.lstrip().startswith(b"%PDF"):
        ext = extract_pdf_bytes(raw_bytes)
    elif "html" in ctype or b"<html" in raw_bytes[:500].lower() or raw_bytes.startswith((b"\xfe\xff", b"\xff\xfe")):
        decoded = decode_http_bytes(raw_bytes, ctype)
        ext = extract_substantive_html(decoded)
    else:
        decoded = decode_http_bytes(raw_bytes, ctype)
        norm = re.sub(r"\s+", " ", decoded).strip()
        ext = {
            "status": "SUCCESS" if norm else "FAILED",
            "title": expected_title,
            "headings": [],
            "text": norm,
            "raw_hash": hashlib.sha256(raw_bytes).hexdigest(),
            "content_hash": hashlib.sha256(norm.encode("utf-8")).hexdigest() if norm else "",
            "error": None if norm else "Empty response body.",
        }

    if ext["status"] != "SUCCESS":
        return SourcePollEvaluation(
            source_id=src_id,
            official_url=url,
            official_domain=domain,
            official_authority=authority,
            http_response_status=http_status,
            last_attempted_fetch=ts,
            last_successful_fetch=ts,
            retrieved_document_title=ext.get("title") or "",
            content_hash=source.get("last_hash") or "",
            raw_hash=ext.get("raw_hash") or "",
            source_fetch_status="PARTIAL",
            extraction_result="FAILED",
            document_authenticity_status="UNVERIFIED",
            legal_status="LEGAL_REVIEW_REQUIRED",
            change_status="NO_CHANGE",
            error_details=ext.get("error") or "Content extraction failed.",
            document_number=doc_no,
            is_https=is_https,
        )

    # Case 3: Validate source-to-document identity (reject wrong acts!)
    match_res = validate_source_document_match(
        source_id=src_id,
        expected_title=expected_title,
        retrieved_title=ext["title"],
        retrieved_headings=ext["headings"],
        retrieved_text=ext["text"],
    )
    mismatch = not match_res["matched"]

    # Case 4: Separate Authenticity, Legal Status, and Change Status
    official_domain_ok = is_official_bd_url(url)
    if mismatch:
        auth_status: DocumentAuthenticityStatus = "UNVERIFIED"
        legal_status: LegalStatus = "LEGAL_REVIEW_REQUIRED"
        error_msg: str | None = match_res["reason"]
    elif official_domain_ok:
        auth_status = "PARTIALLY_VERIFIED" if is_portal else "VERIFIED"
        # Demo benchmark (nbr-vat-sro-4.2) ALWAYS stays LEGAL_REVIEW_REQUIRED even when portal index is real!
        legal_status = detect_legal_status(
            ext["text"],
            is_sample=(source.get("regulation_id") == "nbr-vat-sro-4.2"),
            is_mismatch=False,
        )
        error_msg = None
    else:
        auth_status = "UNVERIFIED"
        legal_status = "LEGAL_REVIEW_REQUIRED"
        error_msg = f"Source domain '{domain}' is not a recognized official Bangladesh government domain."

    change_status = (
        "NO_CHANGE"
        if mismatch
        else detect_source_change(
            prev_raw_hash=source.get("last_raw_hash"),
            prev_content_hash=source.get("last_hash"),
            new_raw_hash=ext["raw_hash"],
            new_content_hash=ext["content_hash"],
            is_portal_index=is_portal,
        )
    )

    return SourcePollEvaluation(
        source_id=src_id,
        official_url=url,
        official_domain=domain,
        official_authority=authority,
        http_response_status=http_status,
        last_attempted_fetch=ts,
        last_successful_fetch=ts,
        retrieved_document_title=ext["title"] or (ext["headings"][0] if ext["headings"] else ""),
        content_hash=ext["content_hash"],
        raw_hash=ext["raw_hash"],
        source_fetch_status="SUCCESS",
        extraction_result="SUCCESS",
        document_authenticity_status=auth_status,
        legal_status=legal_status,
        change_status=change_status,
        error_details=error_msg,
        mismatch_detected=mismatch,
        extracted_text=ext["text"],
        headings=ext["headings"],
        document_number=doc_no,
        is_https=is_https,
    )
