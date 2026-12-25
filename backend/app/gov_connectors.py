"""Official Bangladesh Government Data Acquisition Connectors.

Implements 7 independent, fault-isolated connectors covering:
1. bdlaws       — https://bdlaws.minlaw.gov.bd/     (UTF-16BE HTML statutes)
2. gazettes_dpp — https://gazettes.dpp.gov.bd/      (Bangladesh Gazette / BG Press)
3. nbr          — https://nbr.gov.bd/               (NBR VAT SROs & Income Tax Acts PDFs)
4. dife         — https://dife.gov.bd/              (DIFE factory/labour portal)
5. doe          — https://doe.gov.bd/               (Department of Environment)
6. fireservice  — https://fireservice.gov.bd/       (Fire Service & Civil Defence)
7. bdcode       — https://bdcode.gov.bd/            (Bangladesh Code)

Security & Legal Integrity Rules:
- Strict TLS verification (NEVER disables SSL certificate validation!).
- Never bypasses CAPTCHA, login, or anti-bot restrictions.
- SSRF guard reusing `adapters.validate_url_ssrf()`.
- Respects polite rate limiting and `robots.txt` rules.
- Preserves original downloaded files by SHA-256 hash — NEVER silently overwrites.
- Marks machine-extracted/OCR pages honestly (`is_ocr_machine_extracted = 1`, `needs_ocr = 1`).
- Maintains 8 strictly separate stage statuses per acquired document.
"""

from __future__ import annotations

import hashlib
import io
import logging
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from .adapters import validate_url_ssrf
from .legal_integrity import is_official_bd_url
from .source_monitoring import decode_http_bytes, extract_substantive_html, utcnow_iso

logger = logging.getLogger(__name__)

USER_AGENT = "LexGOV-AI-GovCollector/1.0 (+https://lexgov.ai/robot)"
MAX_DOWNLOAD_BYTES = 20 * 1024 * 1024  # 20 MB per original document
DEFAULT_TIMEOUT_SECONDS = 45

_SECTION_MARKER_RE = re.compile(
    r"(?:^|\n)\s*((?:Section|Rule|Clause|Article|Chapter|Schedule|ধারা|বিধি)\s+[\d০-৯]+(?:\.[\d০-৯]+)*[^\n]{0,80})",
    re.IGNORECASE,
)


def detect_language(text: str) -> str:
    if not text:
        return "unknown"
    bn_chars = sum(1 for ch in text[:4000] if "\u0980" <= ch <= "\u09ff")
    en_chars = sum(1 for ch in text[:4000] if ("a" <= ch.lower() <= "z"))
    if bn_chars > 20 and en_chars > 40:
        return "bn+en"
    if bn_chars > 20:
        return "bn"
    if en_chars > 20:
        return "en"
    return "unknown"


def detect_section_markers(text: str) -> list[str]:
    return [m.group(1).strip() for m in _SECTION_MARKER_RE.finditer(text or "")][:25]


def extract_document_pages(raw_bytes: bytes, content_type: str, file_format: str) -> dict[str, Any]:
    """Extracts page-level text + section markers cleanly without fabricating text on scanned PDFs."""
    if file_format == "pdf" or "pdf" in (content_type or "").lower() or raw_bytes.lstrip().startswith(b"%PDF"):
        try:
            reader = PdfReader(io.BytesIO(raw_bytes))
            pages: list[dict[str, Any]] = []
            all_text_parts: list[str] = []
            empty_pages = 0
            total_markers = 0
            meta_title = str(reader.metadata.title).strip() if (reader.metadata and reader.metadata.title) else ""

            for idx, page in enumerate(reader.pages, 1):
                txt = (page.extract_text() or "").strip()
                needs_ocr = len(txt) < 15
                if needs_ocr:
                    empty_pages += 1
                markers = detect_section_markers(txt)
                total_markers += len(markers)
                pages.append({
                    "page_number": idx,
                    "extracted_text": txt,
                    "is_ocr": False,
                    "needs_ocr": needs_ocr,
                    "section_markers": markers,
                })
                if txt:
                    all_text_parts.append(txt)

            combined = "\n\n".join(all_text_parts)
            if not pages:
                return {
                    "extraction_status": "FAILED",
                    "extraction_method": "pypdf",
                    "page_count": 0,
                    "language": "unknown",
                    "title": meta_title,
                    "section_markers_count": 0,
                    "is_ocr_machine_extracted": False,
                    "pages": [],
                    "error": "PDF contained zero readable pages.",
                }

            if empty_pages == len(pages):
                return {
                    "extraction_status": "PARTIAL",
                    "extraction_method": "pypdf_needs_ocr",
                    "page_count": len(pages),
                    "language": "unknown",
                    "title": meta_title,
                    "section_markers_count": 0,
                    "is_ocr_machine_extracted": True,
                    "pages": pages,
                    "error": f"All {len(pages)} PDF page(s) yielded minimal/no text — scanned image PDF requires OCR (Bangla/English).",
                }

            return {
                "extraction_status": "PARTIAL" if empty_pages > 0 else "SUCCESS",
                "extraction_method": "pypdf",
                "page_count": len(pages),
                "language": detect_language(combined),
                "title": meta_title or (combined.splitlines()[0][:140].strip() if combined else ""),
                "section_markers_count": total_markers,
                "is_ocr_machine_extracted": empty_pages > 0,
                "pages": pages,
                "error": (f"{empty_pages}/{len(pages)} page(s) appear image-only and require OCR." if empty_pages > 0 else None),
            }
        except Exception as exc:
            return {
                "extraction_status": "FAILED",
                "extraction_method": "pypdf",
                "page_count": 0,
                "language": "unknown",
                "title": "",
                "section_markers_count": 0,
                "is_ocr_machine_extracted": False,
                "pages": [],
                "error": f"PDF extraction error: {exc}",
            }

    # HTML / Plain Text fallback (handles bdlaws UTF-16BE cleanly!)
    decoded = decode_http_bytes(raw_bytes, content_type)
    if file_format == "html" or "html" in (content_type or "").lower() or "<html" in decoded[:600].lower():
        ext = extract_substantive_html(decoded)
        txt = ext.get("text") or ""
        markers = detect_section_markers(txt)
        return {
            "extraction_status": "SUCCESS" if txt else "FAILED",
            "extraction_method": "html_substantive_parser",
            "page_count": 1 if txt else 0,
            "language": detect_language(txt),
            "title": ext.get("title") or (ext["headings"][0] if ext.get("headings") else ""),
            "section_markers_count": len(markers),
            "is_ocr_machine_extracted": False,
            "pages": [{
                "page_number": 1,
                "extracted_text": txt[:250000],
                "is_ocr": False,
                "needs_ocr": False,
                "section_markers": markers,
            }] if txt else [],
            "error": ext.get("error"),
        }

    return {
        "extraction_status": "FAILED",
        "extraction_method": "unsupported_format",
        "page_count": 0,
        "language": "unknown",
        "title": "",
        "section_markers_count": 0,
        "is_ocr_machine_extracted": False,
        "pages": [],
        "error": f"Unsupported document format '{file_format}' ({content_type}).",
    }


def _guess_extension(url: str, content_type: str, raw_bytes: bytes) -> str:
    ctype = (content_type or "").lower()
    path = urllib.parse.urlparse(url).path.lower()
    if "pdf" in ctype or path.endswith(".pdf") or raw_bytes.lstrip().startswith(b"%PDF"):
        return "pdf"
    if path.endswith(".docx") or "wordprocessingml" in ctype:
        return "docx"
    if path.endswith(".doc") or "msword" in ctype:
        return "doc"
    if "html" in ctype or path.endswith(".html") or path.endswith(".htm") or raw_bytes.startswith((b"\xfe\xff", b"\xff\xfe")):
        return "html"
    return "bin"


def _filename_title(url: str) -> str:
    path = urllib.parse.unquote(urllib.parse.urlparse(url).path)
    name = Path(path).stem or "Official Government Document"
    return re.sub(r"[_\-]+", " ", name).strip()[:160]


class BaseGovConnector:
    """Base class for all official Bangladesh government source connectors."""

    connector_id: str = ""
    authority: str = ""
    base_url: str = ""
    seed_pages: tuple[str, ...] = ()
    rate_limit_seconds: float = 1.5
    max_retries: int = 2

    def __init__(self, db: Any, storage_dir: Path):
        self.db = db
        self.storage_dir = storage_dir / "gov_documents" / self.connector_id
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self._ssl_ctx = ssl.create_default_context()
        self._last_request_ts = 0.0

    def _polite_wait(self) -> None:
        elapsed = time.monotonic() - self._last_request_ts
        if elapsed < self.rate_limit_seconds:
            time.sleep(self.rate_limit_seconds - elapsed)
        self._last_request_ts = time.monotonic()

    def _is_robots_allowed(self, url: str) -> bool:
        try:
            parsed = urllib.parse.urlparse(url)
            robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
            rp = urllib.robotparser.RobotFileParser()
            rp.set_url(robots_url)
            req = urllib.request.Request(robots_url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=5, context=self._ssl_ctx) as resp:
                if resp.status == 200:
                    rp.parse(resp.read(50000).decode("utf-8", errors="replace").splitlines())
                    return rp.can_fetch(USER_AGENT, url)
        except Exception:
            # Missing/unreachable robots.txt defaults to polite access with rate limit
            return True
        return True

    def _http_get(self, url: str) -> dict[str, Any]:
        """Strict-TLS, SSRF-guarded HTTP GET with polite rate limiting & bounded retries."""
        validate_url_ssrf(url)
        last_exc: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            self._polite_wait()
            try:
                req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=DEFAULT_TIMEOUT_SECONDS, context=self._ssl_ctx) as resp:
                    final_url = resp.geturl()
                    if final_url != url:
                        validate_url_ssrf(final_url)
                    raw = resp.read(MAX_DOWNLOAD_BYTES + 1)
                    if len(raw) > MAX_DOWNLOAD_BYTES:
                        raise ValueError(f"File exceeds {MAX_DOWNLOAD_BYTES} byte limit.")
                    return {
                        "url": url,
                        "final_url": final_url,
                        "status_code": int(getattr(resp, "status", 200)),
                        "content_type": resp.headers.get("Content-Type", ""),
                        "raw_bytes": raw,
                    }
            except urllib.error.HTTPError as he:
                if he.code < 500:
                    raise
                last_exc = he
                time.sleep(1.0 * attempt)
            except urllib.error.URLError as ue:
                # Never retry SSL certificate verification failures — report cleanly!
                if "CERTIFICATE_VERIFY_FAILED" in str(ue):
                    raise
                last_exc = ue
                time.sleep(1.0 * attempt)
            except Exception as exc:
                last_exc = exc
                time.sleep(1.0 * attempt)
        raise last_exc or RuntimeError(f"Failed to fetch {url}")

    def discover_document_links(self, page_url: str, html: str) -> list[str]:
        """Override per authority to extract direct statutory PDF/HTML document links."""
        return []

    def acquire_document(self, doc_url: str) -> tuple[dict[str, Any] | None, str, str | None]:
        """Downloads, preserves original file by SHA-256, extracts pages, and saves versioned DB record."""
        if not self._is_robots_allowed(doc_url):
            return None, "SKIPPED_ROBOTS", f"Disallowed by robots.txt: {doc_url}"

        t0 = time.perf_counter()
        try:
            resp = self._http_get(doc_url)
        except Exception as exc:
            err = f"{type(exc).__name__}: {exc}"
            self.db.record_connector_fetch_log(
                connector_id=self.connector_id,
                target_url=doc_url,
                http_status=getattr(exc, "code", None),
                bytes_received=0,
                links_discovered=0,
                docs_downloaded=0,
                docs_duplicates=0,
                fetch_status="FAILED",
                error_details=err,
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
            return None, "FAILED", err

        raw = resp["raw_bytes"]
        sha = hashlib.sha256(raw).hexdigest()
        ext = _guess_extension(resp["final_url"], resp["content_type"], raw)
        file_path = self.storage_dir / f"{sha[:24]}.{ext}"

        # Preserve original file — NEVER overwrite an existing identical hash file!
        if not file_path.exists():
            file_path.write_bytes(raw)

        extracted = extract_document_pages(raw, resp["content_type"], ext)
        title = extracted.get("title") or _filename_title(resp["final_url"])
        official_ok = is_official_bd_url(resp["final_url"])

        doc_record = {
            "connector_id": self.connector_id,
            "source_url": doc_url,
            "final_url": resp["final_url"],
            "local_file_path": str(file_path),
            "downloaded_at": utcnow_iso(),
            "http_status": resp["status_code"],
            "content_type": resp["content_type"],
            "file_size": len(raw),
            "sha256_hash": sha,
            "document_title": title[:240],
            "document_number": None,
            "issuing_authority": self.authority,
            "publication_date": None,
            "effective_date": None,
            "language": extracted.get("language") or "unknown",
            "file_format": ext,
            "page_count": extracted.get("page_count") or 0,
            "is_ocr_machine_extracted": extracted.get("is_ocr_machine_extracted", False),
            "extraction_method": extracted.get("extraction_method") or "none",
            "fetch_status": "SUCCESS",
            "extraction_status": extracted.get("extraction_status") or "PENDING",
            "identity_status": "PARTIALLY_VERIFIED" if official_ok else "UNVERIFIED",
            "provision_verification_status": "LEGAL_VERIFICATION_REQUIRED",
            "legal_status": "UNKNOWN",
            "applicability_status": "PENDING_ASSESSMENT",
            "sop_impact_status": "NOT_ANALYZED",
            "gap_confirmation_status": "PENDING_REVIEW",
            "detected_sections_count": extracted.get("section_markers_count") or 0,
            "extraction_error": extracted.get("error"),
        }
        saved, change_cls = self.db.save_acquired_document(doc_record, extracted.get("pages") or [])

        # Automatically classify portal index pages honestly & extract real provisions for individual docs
        if hasattr(self.db, "update_acquired_document_metadata"):
            final_u = str(resp["final_url"] or "")
            is_index = final_u.rstrip("/") in {
                "https://gazettes.dpp.gov.bd",
                "https://gazettes.dpp.gov.bd/extraordinary-gazettes-yearly",
                "https://nbr.gov.bd/regulations/sros/vat-sros/contents/eng",
                "https://nbr.gov.bd/regulations/acts/income-tax-acts/eng/eng",
                "https://bdlaws.minlaw.gov.bd",
                "https://bdcode.gov.bd",
            }
            if is_index:
                self.db.update_acquired_document_metadata(saved["id"], document_kind="portal_index")
            elif extracted.get("extraction_status") in ("SUCCESS", "PARTIAL") and change_cls in ("NEW_PUBLICATION", "DOCUMENT_REPLACEMENT"):
                try:
                    from .provision_engine import extract_provisions_from_document
                    extract_provisions_from_document(self.db, saved["id"])
                    saved = self.db.get_acquired_document(saved["id"]) or saved
                except Exception as p_exc:
                    logger.warning("Provision extraction skipped for %s: %s", saved["id"], p_exc)

        # Log into connector_fetch_logs + existing legal_audit_logs
        self.db.record_connector_fetch_log(
            connector_id=self.connector_id,
            target_url=doc_url,
            http_status=resp["status_code"],
            bytes_received=len(raw),
            links_discovered=0,
            docs_downloaded=0 if change_cls == "DUPLICATE" else 1,
            docs_duplicates=1 if change_cls == "DUPLICATE" else 0,
            fetch_status="SUCCESS",
            error_details=extracted.get("error"),
            duration_ms=int((time.perf_counter() - t0) * 1000),
        )
        if hasattr(self.db, "log_legal_audit"):
            try:
                self.db.log_legal_audit(
                    event_type="gov_document_acquired",
                    entity_type="acquired_document",
                    entity_id=saved["id"],
                    verification_status=change_cls,
                    details={
                        "connector_id": self.connector_id,
                        "source_url": doc_url,
                        "http_status": resp["status_code"],
                        "file_size": len(raw),
                        "sha256_hash": sha,
                        "file_format": ext,
                        "extraction_status": doc_record["extraction_status"],
                        "page_count": doc_record["page_count"],
                        "change_classification": change_cls,
                    },
                )
            except Exception:
                pass
        return saved, change_cls, extracted.get("error")

    def sync(self, max_docs: int = 2) -> dict[str, Any]:
        """Connects to seed page(s), discovers official document links, and acquires up to max_docs originals."""
        t0 = time.perf_counter()
        discovered: list[str] = []
        downloaded = 0
        duplicates = 0
        errors: list[str] = []
        last_http: int | None = None
        tls_status = "UNKNOWN"

        for page_url in self.seed_pages or (self.base_url,):
            try:
                resp = self._http_get(page_url)
                last_http = resp["status_code"]
                tls_status = "VALID" if page_url.startswith("https://") else "HTTP_ONLY"
                txt = decode_http_bytes(resp["raw_bytes"], resp["content_type"])
                found = self.discover_document_links(resp["final_url"], txt)
                for u in found:
                    if u not in discovered:
                        discovered.append(u)
            except urllib.error.URLError as ue:
                err_msg = f"{type(ue).__name__}: {ue}"
                if "CERTIFICATE_VERIFY_FAILED" in str(ue):
                    tls_status = "CERTIFICATE_VERIFY_FAILED"
                errors.append(err_msg)
            except Exception as exc:
                errors.append(f"{type(exc).__name__}: {exc}")

        if last_http is None and errors:
            self.db.update_gov_connector_status(
                self.connector_id,
                connection_status="TLS_ERROR" if tls_status == "CERTIFICATE_VERIFY_FAILED" else "FAILED",
                tls_status=tls_status,
                http_status=None,
                error=errors[0],
            )
            self.db.record_connector_fetch_log(
                connector_id=self.connector_id,
                target_url=self.base_url,
                http_status=None,
                bytes_received=0,
                links_discovered=0,
                docs_downloaded=0,
                docs_duplicates=0,
                fetch_status="FAILED",
                error_details=errors[0],
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
            return {
                "connector_id": self.connector_id,
                "connection_status": "TLS_ERROR" if tls_status == "CERTIFICATE_VERIFY_FAILED" else "FAILED",
                "tls_status": tls_status,
                "http_status": None,
                "discovered": 0,
                "downloaded": 0,
                "duplicates": 0,
                "errors": errors,
            }

        for doc_url in discovered[:max_docs]:
            _, cls, err = self.acquire_document(doc_url)
            if cls == "DUPLICATE":
                duplicates += 1
            elif cls in ("NEW_PUBLICATION", "DOCUMENT_REPLACEMENT"):
                downloaded += 1
            elif err:
                errors.append(err)

        self.db.update_gov_connector_status(
            self.connector_id,
            connection_status="CONNECTED",
            tls_status=tls_status,
            http_status=last_http,
            error=errors[0] if errors else None,
            discovered_delta=len(discovered),
            downloaded_delta=downloaded,
        )
        return {
            "connector_id": self.connector_id,
            "connection_status": "CONNECTED",
            "tls_status": tls_status,
            "http_status": last_http,
            "discovered": len(discovered),
            "downloaded": downloaded,
            "duplicates": duplicates,
            "errors": errors,
        }


# ---------------------------------------------------------------------------
# 7 Concrete Bangladesh Government Authority Connectors
# ---------------------------------------------------------------------------


class BDLawsConnector(BaseGovConnector):
    connector_id = "bdlaws"
    authority = "Ministry of Law, Justice and Parliamentary Affairs (Laws of Bangladesh)"
    base_url = "https://bdlaws.minlaw.gov.bd/"
    seed_pages = ("https://bdlaws.minlaw.gov.bd/",)
    # Known core statutory enactment URLs on official bdlaws.minlaw.gov.bd
    direct_statutes = (
        "https://bdlaws.minlaw.gov.bd/act-952.html",  # Bangladesh Labour Act, 2006
    )

    def discover_document_links(self, page_url: str, html: str) -> list[str]:
        links: list[str] = list(self.direct_statutes)
        for href in re.findall(r'href=["\']([^"\']*act-\d+\.html)["\']', html, re.I):
            full = urllib.parse.urljoin(page_url, href)
            if full not in links and is_official_bd_url(full):
                links.append(full)
        return links


class BGGazetteConnector(BaseGovConnector):
    connector_id = "gazettes_dpp"
    authority = "Department of Printing & Publications (BG Press / Bangladesh Gazette)"
    base_url = "https://gazettes.dpp.gov.bd/"
    seed_pages = ("https://gazettes.dpp.gov.bd/extraordinary-gazettes-yearly",)

    def discover_document_links(self, page_url: str, html: str) -> list[str]:
        links: list[str] = []
        for href in re.findall(r'href=["\']([^"\']*(?:\.pdf|gazette)[^"\']*)["\']', html, re.I):
            full = urllib.parse.urljoin(page_url, href)
            if full not in links and is_official_bd_url(full) and ".css" not in full.lower():
                links.append(full)
        return links[:20]


class NBRConnector(BaseGovConnector):
    connector_id = "nbr"
    authority = "National Board of Revenue (NBR), Bangladesh"
    base_url = "https://nbr.gov.bd/"
    seed_pages = (
        "https://nbr.gov.bd/regulations/sros/vat-sros/contents/eng",
        "https://nbr.gov.bd/regulations/acts/income-tax-acts/eng/eng",
    )

    def discover_document_links(self, page_url: str, html: str) -> list[str]:
        links: list[str] = []
        for href in re.findall(r'href=["\']([^"\']*\.pdf)["\']', html, re.I):
            raw_h = href.strip()
            # Normalize double slashes like https://nbr.gov.bd//uploads/...
            clean_href = re.sub(r"(?<!:)//+", "/", raw_h)
            # Fix NBR's relative links missing leading slash (e.g., "uploads/sros/...")
            if clean_href.startswith("uploads/"):
                clean_href = "/" + clean_href
            full = urllib.parse.urljoin(page_url, clean_href)
            # Avoid malformed relative paths containing /contents/uploads/
            if "/contents/uploads/" in full.lower():
                continue
            if full not in links and is_official_bd_url(full) and ("/uploads/sros/" in full.lower() or "/uploads/acts/" in full.lower()):
                links.append(full)
        return links[:30]


class DIFEConnector(BaseGovConnector):
    connector_id = "dife"
    authority = "Department of Inspection for Factories and Establishments (DIFE)"
    base_url = "https://dife.gov.bd/"
    seed_pages = ("https://dife.gov.bd/",)

    def discover_document_links(self, page_url: str, html: str) -> list[str]:
        return [urllib.parse.urljoin(page_url, h) for h in re.findall(r'href=["\']([^"\']*\.pdf)["\']', html, re.I)][:15]


class DOEConnector(BaseGovConnector):
    connector_id = "doe"
    authority = "Department of Environment (DoE), Bangladesh"
    base_url = "https://doe.gov.bd/"
    seed_pages = ("https://doe.gov.bd/",)

    def discover_document_links(self, page_url: str, html: str) -> list[str]:
        return [urllib.parse.urljoin(page_url, h) for h in re.findall(r'href=["\']([^"\']*\.pdf)["\']', html, re.I)][:15]


class FireServiceConnector(BaseGovConnector):
    connector_id = "fireservice"
    authority = "Bangladesh Fire Service & Civil Defence"
    base_url = "https://fireservice.gov.bd/"
    seed_pages = ("https://fireservice.gov.bd/",)

    def discover_document_links(self, page_url: str, html: str) -> list[str]:
        return [urllib.parse.urljoin(page_url, h) for h in re.findall(r'href=["\']([^"\']*\.pdf)["\']', html, re.I)][:15]


class BDCodeConnector(BaseGovConnector):
    connector_id = "bdcode"
    authority = "Ministry of Law, Justice and Parliamentary Affairs (Bangladesh Code)"
    base_url = "https://bdcode.gov.bd/"
    seed_pages = ("https://bdcode.gov.bd/",)

    def discover_document_links(self, page_url: str, html: str) -> list[str]:
        return [urllib.parse.urljoin(page_url, h) for h in re.findall(r'href=["\']([^"\']*\.pdf)["\']', html, re.I)][:15]


CONNECTOR_REGISTRY: dict[str, type[BaseGovConnector]] = {
    "bdlaws": BDLawsConnector,
    "gazettes_dpp": BGGazetteConnector,
    "nbr": NBRConnector,
    "dife": DIFEConnector,
    "doe": DOEConnector,
    "fireservice": FireServiceConnector,
    "bdcode": BDCodeConnector,
}


def get_connector(connector_id: str, db: Any, storage_dir: Path) -> BaseGovConnector:
    cls = CONNECTOR_REGISTRY.get(connector_id)
    if not cls:
        raise KeyError(f"Unknown government connector '{connector_id}'.")
    return cls(db=db, storage_dir=storage_dir)
