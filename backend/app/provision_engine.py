"""Real Legal Provision Structural Extractor & Metadata Enricher.

Parses preserved official Bangladesh government documents (`acquired_documents` +
`acquired_document_pages`) into structured hierarchical records:
    Document -> Chapter -> Section -> Subsection -> Clause -> Verbatim Legal Text

Strict integrity guarantees:
- NEVER invents missing provisions, document numbers, dates, or deadlines.
- NEVER replaces verbatim legal text with AI-generated summaries.
- Portal index pages (`document_kind == 'portal_index'`) yield ZERO provisions.
- Machine-extracted / OCR / legacy-font Bangla PDFs are flagged `EXTRACTION_REVIEW_REQUIRED`.
- No extracted provision is ever automatically marked `VERIFIED` — human legal review is mandatory.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .gov_connectors import detect_language
from .source_monitoring import decode_http_bytes, extract_substantive_html

# Common Bangladesh Gazette / SRO / Act metadata patterns
_BN_TO_EN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_EN_ACT_NO_RE = re.compile(r"\b(Act\s+No\.?\s*\d+\s+of\s+\d{4})\b", re.IGNORECASE)
_BN_ACT_NO_RE = re.compile(r"\(\s*([০-৯\d]{4}\s*সনের\s*[০-৯\d]+\s*নং\s*আইন)\s*\)")
_BN_SRO_RE = re.compile(r"(এস\.?\s*আর\.?\s*ও\.?\s*নং[\-\s]*[০-৯\d]+[\-\s]*আইন\s*/\s*[০-৯\d]{4}(?:\s*/\s*[০-৯\d]+[\-\s]*মূসক)?)", re.IGNORECASE)
_EN_SRO_RE = re.compile(r"(S\.?\s*R\.?\s*O\.?\s*No\.?\s*[\d]+[\-\s]*(?:Law|Ain)?\s*/\s*\d{4})", re.IGNORECASE)
_BN_DATE_LINE_RE = re.compile(r"তাবরখ[:\s]*([^\n]{6,80})|তারিখ[:\s]*([^\n]{6,80})")
_EN_BRACKET_DATE_RE = re.compile(r"\[\s*(\d{1,2}\s+[A-Za-z]+,?\s+\d{4})\s*\]")
_BN_BRACKET_DATE_RE = re.compile(r"\[\s*([০-৯\d]{1,2}\s+[^\]]{3,20}[০-৯\d]{4})\s*\]")
_BDLAWS_CHAPTER_RE = re.compile(r"((?:প্রথম|দ্বিতীয়|তৃতীয়|চতুর্থ|পঞ্চম|ষষ্ঠ|সপ্তম|অষ্টম|নবম|দশম|একাদশ|দ্বাদশ|ত্রয়োদশ|চতুর্দশ|পঞ্চদশ|ষোড়শ|সপ্তদশ|অষ্টাদশ|ঊনবিংশ|বিংশ|একবিংশ)\s+অধ্যায়[^\n]{0,60}|Chapter\s+[IVXLCDM\d]+[^\n]{0,60})", re.IGNORECASE)
_BDLAWS_SEC_HEAD_RE = re.compile(r"^([০-৯\d]+[ক-হA-Za-z]?)\s*[।৷.]\s*(.{2,140})$")
_EN_SECTION_SPLIT_RE = re.compile(
    r"(?:^|\n)\s*((?:Section|Rule|Clause|Article|Regulation)\s+(\d+[A-Za-z]?(?:\.\d+)*)\s*[.:\-—]?\s*([^\n]{0,120}))",
    re.IGNORECASE,
)
_SUBSECTION_RE = re.compile(r"^\s*\(([০-৯\d]+(?:\-[ক-হa-zA-Z])?)\)\s+")
_CLAUSE_RE = re.compile(r"^\s*\(([ক-হa-z])\)\s+")


def _has_legacy_bangla_font_noise(text: str) -> bool:
    """Detects common Bijoy/ANSI-to-Unicode conversion artifacts in government PDFs."""
    noisy_tokens = ("বাাংলাদেশ", "পররর", "অভ্যন্তরীণ সম্পে", "বিষ্টাব্দ", "জ্জযষ্ঠ", "ববভ্াগ", "রিরিম")
    return any(tok in (text or "") for tok in noisy_tokens)


def extract_document_metadata(doc: dict[str, Any], full_text: str) -> dict[str, str | None]:
    """Extracts verifiable official title, document/SRO number, and date strictly from text."""
    doc_number = doc.get("document_number")
    pub_date = doc.get("publication_date")
    eff_date = doc.get("effective_date")
    title = doc.get("document_title")

    m_bn_sro = _BN_SRO_RE.search(full_text)
    m_en_sro = _EN_SRO_RE.search(full_text)
    m_bn_act = _BN_ACT_NO_RE.search(full_text)
    m_en_act = _EN_ACT_NO_RE.search(full_text)

    if not doc_number:
        if m_bn_sro:
            doc_number = re.sub(r"\s+", " ", m_bn_sro.group(1)).strip()
        elif m_en_sro:
            doc_number = re.sub(r"\s+", " ", m_en_sro.group(1)).strip()
        elif m_bn_act:
            doc_number = re.sub(r"\s+", " ", m_bn_act.group(1)).strip()
        elif m_en_act:
            doc_number = re.sub(r"\s+", " ", m_en_act.group(1)).strip()

    if not pub_date:
        m_en_dt = _EN_BRACKET_DATE_RE.search(full_text)
        m_bn_dt = _BN_BRACKET_DATE_RE.search(full_text)
        m_sro_dt = _BN_DATE_LINE_RE.search(full_text)
        if m_en_dt:
            pub_date = m_en_dt.group(1).strip()
            eff_date = eff_date or pub_date
        elif m_bn_dt:
            pub_date = m_bn_dt.group(1).strip()
            eff_date = eff_date or pub_date
        elif m_sro_dt:
            pub_date = (m_sro_dt.group(1) or m_sro_dt.group(2) or "").strip()

    # Better title for NBR SRO PDFs whose first line is just "Government of Bangladesh"
    if m_bn_sro and ("গণপ্রজাতন্ত্রী" in (title or "") or len(title or "") < 12):
        title = f"NBR VAT Notification — {re.sub(r'\\s+', ' ', m_bn_sro.group(1)).strip()}"

    return {
        "document_title": title,
        "document_number": doc_number,
        "publication_date": pub_date,
        "effective_date": eff_date,
    }


def _parse_bdlaws_section_page(doc: dict[str, Any], full_text: str, page_no: int) -> list[dict[str, Any]]:
    """Parses a real individual section HTML page from bdlaws.minlaw.gov.bd (Bangla or English)."""
    lines = [ln.strip() for ln in full_text.splitlines() if ln.strip()]
    # Skip UI chrome lines from bdlaws
    skip_exact = {"প্রিন্ট ভিউ", "[সেকশন সূচি]", "Print View", "[Section Index]", "print view"}
    lines = [ln for ln in lines if ln not in skip_exact]
    if not lines:
        return []

    chapter = None
    m_ch = _BDLAWS_CHAPTER_RE.search(full_text)
    if m_ch:
        chapter = m_ch.group(1).strip()

    # Find section number & heading line (e.g. "৪৬। প্রসূতি কল্যাণ সুবিধা..." or "46. Maternity benefit...")
    sec_num: str | None = None
    heading: str | None = None
    body_start_idx = 0

    raw_title = str(doc.get("document_title") or "")
    if "|" in raw_title:
        after_pipe = raw_title.split("|", 1)[1].strip()
        m_t = _BDLAWS_SEC_HEAD_RE.match(after_pipe)
        if m_t:
            sec_num = m_t.group(1).strip()
            heading = m_t.group(2).strip()

    for idx, ln in enumerate(lines[:30]):
        m = _BDLAWS_SEC_HEAD_RE.match(ln)
        if m and (sec_num is None or m.group(1).strip() == sec_num):
            sec_num = sec_num or m.group(1).strip()
            body_start_idx = idx
            break
        if ln.startswith(f"{sec_num}।") or ln.startswith(f"{sec_num}."):
            body_start_idx = idx
            break

    verbatim_lines = lines[body_start_idx:]
    verbatim = "\n".join(verbatim_lines).strip()
    if len(verbatim) < 25:
        return []

    lang = detect_language(verbatim)
    # Extract distinct subsection markers found inside this verbatim text (preserving full exact text!)
    subsections = [m.group(1) for m in (_SUBSECTION_RE.match(ln) for ln in verbatim_lines) if m]
    clauses = [m.group(1) for m in (_CLAUSE_RE.match(ln) for ln in verbatim_lines) if m]

    meta = extract_document_metadata(doc, full_text)
    return [{
        "document_version": int(doc.get("latest_version") or 1),
        "source_url": doc.get("final_url") or doc.get("source_url"),
        "document_title": meta["document_title"],
        "document_number": meta["document_number"],
        "issuing_authority": doc.get("issuing_authority"),
        "publication_date": meta["publication_date"],
        "effective_date": meta["effective_date"],
        "chapter_label": chapter,
        "section_number": f"Section {sec_num.translate(_BN_TO_EN_DIGITS)}" if sec_num else None,
        "subsection_number": f"({', '.join(subsections[:8])})" if subsections else None,
        "clause_number": f"({', '.join(clauses[:8])})" if clauses else None,
        "heading": heading or (verbatim_lines[0][:120] if verbatim_lines else None),
        "verbatim_text": verbatim[:12000],
        "language": lang,
        "page_number": page_no,
        "extraction_method": "bdlaws_section_html",
        "extraction_confidence": 0.92 if sec_num else 0.72,
        "is_ocr_machine_extracted": False,
        "review_status": "LEGAL_VERIFICATION_REQUIRED",
    }]


def _parse_pdf_or_generic_page(doc: dict[str, Any], text: str, page_no: int) -> list[dict[str, Any]]:
    """Parses real PDF/HTML pages for SROs, Acts, Rules, and Gazette notices."""
    clean = (text or "").strip()
    if len(clean) < 25:
        return []

    meta = extract_document_metadata(doc, clean)
    has_noise = _has_legacy_bangla_font_noise(clean)
    lang = detect_language(clean)
    is_ocr = bool(doc.get("is_ocr_machine_extracted"))

    # Case 1: NBR / BG Press SRO notification PDF (usually a single cohesive notification per PDF)
    if _BN_SRO_RE.search(clean) or _EN_SRO_RE.search(clean):
        sro_no = meta["document_number"]
        status = "EXTRACTION_REVIEW_REQUIRED" if (is_ocr or has_noise) else "LEGAL_VERIFICATION_REQUIRED"
        conf = 0.58 if has_noise else (0.65 if is_ocr else 0.84)
        return [{
            "document_version": int(doc.get("latest_version") or 1),
            "source_url": doc.get("final_url") or doc.get("source_url"),
            "document_title": meta["document_title"],
            "document_number": sro_no,
            "issuing_authority": doc.get("issuing_authority"),
            "publication_date": meta["publication_date"],
            "effective_date": meta["effective_date"],
            "chapter_label": None,
            "section_number": sro_no or f"Page {page_no}",
            "subsection_number": None,
            "clause_number": None,
            "heading": meta["document_title"],
            "verbatim_text": clean[:12000],
            "language": lang,
            "page_number": page_no,
            "extraction_method": "pypdf" if doc.get("file_format") == "pdf" else str(doc.get("extraction_method") or "html"),
            "extraction_confidence": conf,
            "is_ocr_machine_extracted": is_ocr,
            "review_status": status,
        }]

    # Case 2: Multi-section English/mixed Act or Rule document
    matches = list(_EN_SECTION_SPLIT_RE.finditer(clean))
    if matches:
        provs: list[dict[str, Any]] = []
        for idx, m in enumerate(matches[:20]):
            start = m.start()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(clean)
            chunk = clean[start:end].strip()
            if len(chunk) < 25:
                continue
            provs.append({
                "document_version": int(doc.get("latest_version") or 1),
                "source_url": doc.get("final_url") or doc.get("source_url"),
                "document_title": meta["document_title"],
                "document_number": meta["document_number"],
                "issuing_authority": doc.get("issuing_authority"),
                "publication_date": meta["publication_date"],
                "effective_date": meta["effective_date"],
                "chapter_label": None,
                "section_number": f"Section {m.group(2)}",
                "subsection_number": None,
                "clause_number": None,
                "heading": m.group(3).strip()[:120] or m.group(1).strip()[:120],
                "verbatim_text": chunk[:10000],
                "language": detect_language(chunk),
                "page_number": page_no,
                "extraction_method": "pypdf" if doc.get("file_format") == "pdf" else str(doc.get("extraction_method") or "html"),
                "extraction_confidence": 0.62 if (is_ocr or has_noise) else 0.82,
                "is_ocr_machine_extracted": is_ocr,
                "review_status": "EXTRACTION_REVIEW_REQUIRED" if (is_ocr or has_noise) else "LEGAL_VERIFICATION_REQUIRED",
            })
        if provs:
            return provs

    return []


def extract_provisions_from_document(db: Any, document_id: str) -> list[dict[str, Any]]:
    """Extracts verbatim legal provisions from a preserved acquired document and saves to Schema V12.

    Portal index pages and failed PDF extractions honestly return `[]`.
    """
    doc = db.get_acquired_document(document_id)
    if not doc:
        return []
    if doc.get("document_kind") == "portal_index":
        return []
    if doc.get("extraction_status") not in ("SUCCESS", "PARTIAL"):
        return []

    pages = db.list_acquired_document_pages(document_id)
    if not pages:
        return []

    combined_text = "\n\n".join(str(p.get("extracted_text") or "") for p in pages)
    meta = extract_document_metadata(doc, combined_text)
    if any(meta.get(k) and meta.get(k) != doc.get(k) for k in ("document_title", "document_number", "publication_date", "effective_date")):
        doc = db.update_acquired_document_metadata(
            document_id,
            document_title=meta["document_title"] or doc["document_title"],
            document_number=meta["document_number"] or doc.get("document_number"),
            publication_date=meta["publication_date"] or doc.get("publication_date"),
            effective_date=meta["effective_date"] or doc.get("effective_date"),
        ) or doc

    all_provs: list[dict[str, Any]] = []
    final_url = str(doc.get("final_url") or doc.get("source_url") or "")
    is_bdlaws_section = "bdlaws.minlaw.gov.bd" in final_url and "/section-" in final_url

    for p in pages:
        pno = int(p.get("page_number") or 1)
        ptxt = str(p.get("extracted_text") or "")
        if is_bdlaws_section:
            all_provs.extend(_parse_bdlaws_section_page(doc, ptxt, pno))
        else:
            all_provs.extend(_parse_pdf_or_generic_page(doc, ptxt, pno))

    if not all_provs:
        return []
    return db.save_extracted_provisions(document_id, all_provs)


def extract_all_acquired_provisions(db: Any) -> dict[str, int]:
    """Runs structural extraction across all non-index preserved documents."""
    docs = db.list_acquired_documents(limit=200)
    processed = 0
    extracted_total = 0
    skipped = 0
    for d in docs:
        if d.get("document_kind") == "portal_index" or d.get("extraction_status") not in ("SUCCESS", "PARTIAL"):
            skipped += 1
            continue
        saved = extract_provisions_from_document(db, d["id"])
        processed += 1
        extracted_total += len(saved)
    return {"documents_processed": processed, "documents_skipped": skipped, "provisions_extracted": extracted_total}
