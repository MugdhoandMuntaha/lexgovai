"""Automated integration tests for Official Bangladesh Government Data Acquisition Connectors (Schema V11).

NOTE: All simulated HTTP responses, PDFs, and HTML pages in this module are
CONTROLLED TEST FIXTURES and are NEVER represented as live government data.
"""

from __future__ import annotations

import hashlib
import io
import urllib.error
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from reportlab.pdfgen import canvas

from app.db import Database
from app.gov_connectors import (
    CONNECTOR_REGISTRY,
    extract_document_pages,
    get_connector,
)
from app.worker import Worker


def _make_text_pdf(lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    y = 780
    for line in lines:
        c.drawString(48, y, line)
        y -= 18
    c.showPage()
    c.save()
    return buf.getvalue()


def _make_blank_scanned_pdf() -> bytes:
    """Controlled fixture simulating a scanned PDF page with no extractable text layer."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.rect(50, 50, 200, 100, fill=1)
    c.showPage()
    c.save()
    return buf.getvalue()


def _init_db(tmp_path: Path) -> Database:
    return Database(tmp_path / "test_gov.db")


def test_all_seven_official_connectors_registered_and_seeded(tmp_path: Path):
    db = _init_db(tmp_path)
    expected = {"bdlaws", "gazettes_dpp", "nbr", "dife", "doe", "fireservice", "bdcode"}
    assert set(CONNECTOR_REGISTRY.keys()) == expected
    seeded = {c["id"] for c in db.list_gov_connectors()}
    assert expected.issubset(seeded)
    assert db.get_schema_version() == 13


def test_pdf_acquisition_extraction_and_stage_separation(tmp_path: Path):
    """Controlled fixture: text PDF downloaded, preserved by SHA-256, extracted with section markers."""
    db = _init_db(tmp_path)
    pdf_bytes = _make_text_pdf([
        "CONTROLLED TEST FIXTURE - Sample SRO",
        "Section 12. Filing Obligations",
        "Rule 4.2 Record keeping applies to covered establishments.",
    ])
    expected_hash = hashlib.sha256(pdf_bytes).hexdigest()

    conn = get_connector("nbr", db, tmp_path)
    url = "https://nbr.gov.bd/uploads/sros/fixture_sro_12.pdf"
    with patch.object(conn, "_is_robots_allowed", return_value=True), patch.object(
        conn,
        "_http_get",
        return_value={
            "url": url,
            "final_url": url,
            "status_code": 200,
            "content_type": "application/pdf",
            "raw_bytes": pdf_bytes,
        },
    ):
        saved, change_cls, err = conn.acquire_document(url)

    assert err is None
    assert change_cls == "NEW_PUBLICATION"
    assert saved is not None
    assert saved["sha256_hash"] == expected_hash
    assert Path(saved["local_file_path"]).exists()
    assert Path(saved["local_file_path"]).read_bytes() == pdf_bytes
    assert saved["fetch_status"] == "SUCCESS"
    assert saved["extraction_status"] == "SUCCESS"
    assert saved["identity_status"] == "PARTIALLY_VERIFIED"
    # Critical honesty rule: downloading/extracting NEVER auto-verifies legal provisions!
    assert saved["provision_verification_status"] == "LEGAL_VERIFICATION_REQUIRED"
    assert saved["legal_status"] == "UNKNOWN"
    assert saved["applicability_status"] == "PENDING_ASSESSMENT"
    assert saved["sop_impact_status"] == "NOT_ANALYZED"
    assert saved["gap_confirmation_status"] == "PENDING_REVIEW"
    assert saved["detected_sections_count"] >= 2

    pages = db.list_acquired_document_pages(saved["id"])
    assert len(pages) == 1
    assert "Section 12" in pages[0]["extracted_text"]
    assert pages[0]["needs_ocr"] == 0


def test_scanned_pdf_honestly_flagged_needs_ocr(tmp_path: Path):
    """Controlled fixture: image/empty PDF is flagged PARTIAL / needs_ocr — never fabricated text."""
    pdf_bytes = _make_blank_scanned_pdf()
    ext = extract_document_pages(pdf_bytes, "application/pdf", "pdf")
    assert ext["extraction_status"] == "PARTIAL"
    assert ext["extraction_method"] == "pypdf_needs_ocr"
    assert ext["is_ocr_machine_extracted"] is True
    assert ext["page_count"] == 1
    assert ext["pages"][0]["needs_ocr"] is True
    assert ext["pages"][0]["extracted_text"] == ""
    assert "OCR" in (ext["error"] or "")


def test_utf16be_html_extraction_bangla_and_english(tmp_path: Path):
    """Controlled fixture mimicking bdlaws.minlaw.gov.bd UTF-16BE BOM HTML encoding."""
    html = (
        "<html><head><meta charset='utf-8'><title>বাংলাদেশ শ্রম আইন Fixture</title></head>"
        "<body><main><h1>বাংলাদেশ শ্রম আইন, ২০০৬</h1>"
        "<p>ধারা ১২. শ্রমিক নিয়োগ সংক্রান্ত বিধানাবলী এবং রেকর্ড সংরক্ষণ।</p>"
        "</main></body></html>"
    )
    raw_utf16be = b"\xfe\xff" + html.encode("utf-16-be")
    ext = extract_document_pages(raw_utf16be, "text/html; charset=utf-8", "html")
    assert ext["extraction_status"] == "SUCCESS"
    assert "বাংলাদেশ শ্রম আইন" in ext["title"]
    assert ext["language"] == "bn"
    assert ext["detected_sections_count"] if "detected_sections_count" in ext else ext["section_markers_count"] >= 1


def test_duplicate_detection_and_version_replacement_preserves_both_files(tmp_path: Path):
    """Controlled fixture: identical re-fetch is DUPLICATE; changed bytes become version 2 preserving v1."""
    db = _init_db(tmp_path)
    conn = get_connector("nbr", db, tmp_path)
    url = "https://nbr.gov.bd/uploads/sros/fixture_versioned.pdf"

    pdf_v1 = _make_text_pdf(["Version 1 fixture text", "Section 5. Original duty"])
    pdf_v2 = _make_text_pdf(["Version 2 amended fixture text", "Section 5. Updated duty"])
    hash_v1 = hashlib.sha256(pdf_v1).hexdigest()
    hash_v2 = hashlib.sha256(pdf_v2).hexdigest()

    with patch.object(conn, "_is_robots_allowed", return_value=True):
        with patch.object(
            conn,
            "_http_get",
            return_value={
                "url": url,
                "final_url": url,
                "status_code": 200,
                "content_type": "application/pdf",
                "raw_bytes": pdf_v1,
            },
        ):
            doc1, cls1, _ = conn.acquire_document(url)
            doc_dup, cls_dup, _ = conn.acquire_document(url)

        assert cls1 == "NEW_PUBLICATION"
        assert cls_dup == "DUPLICATE"
        assert doc1["id"] == doc_dup["id"]
        assert doc_dup["latest_version"] == 1

        with patch.object(
            conn,
            "_http_get",
            return_value={
                "url": url,
                "final_url": url,
                "status_code": 200,
                "content_type": "application/pdf",
                "raw_bytes": pdf_v2,
            },
        ):
            doc2, cls2, _ = conn.acquire_document(url)

    assert cls2 == "DOCUMENT_REPLACEMENT"
    assert doc2["id"] == doc1["id"]
    assert doc2["latest_version"] == 2
    assert doc2["sha256_hash"] == hash_v2

    versions = db.list_acquired_document_versions(doc2["id"])
    assert len(versions) == 2
    assert versions[0]["version_number"] == 2
    assert versions[0]["previous_hash"] == hash_v1
    assert versions[0]["sha256_hash"] == hash_v2
    assert versions[1]["version_number"] == 1
    assert versions[1]["sha256_hash"] == hash_v1

    # Both original binary files remain preserved on disk!
    assert Path(versions[0]["local_file_path"]).exists()
    assert Path(versions[1]["local_file_path"]).exists()
    assert Path(versions[1]["local_file_path"]).read_bytes() == pdf_v1
    assert Path(versions[0]["local_file_path"]).read_bytes() == pdf_v2

    logs = db.list_connector_fetch_logs("nbr")
    assert len(logs) == 3
    assert sum(l["docs_duplicates"] for l in logs) == 1
    assert sum(l["docs_downloaded"] for l in logs) == 2


def test_non_official_domain_marked_unverified_identity(tmp_path: Path):
    """Controlled fixture: non-.gov.bd redirect cannot claim PARTIALLY_VERIFIED official identity."""
    db = _init_db(tmp_path)
    conn = get_connector("bdcode", db, tmp_path)
    pdf_bytes = _make_text_pdf(["Unofficial mirror copy"])
    with patch.object(conn, "_is_robots_allowed", return_value=True), patch.object(
        conn,
        "_http_get",
        return_value={
            "url": "https://bdcode.gov.bd/sample.pdf",
            "final_url": "https://example.com/mirror.pdf",
            "status_code": 200,
            "content_type": "application/pdf",
            "raw_bytes": pdf_bytes,
        },
    ):
        saved, cls, _ = conn.acquire_document("https://bdcode.gov.bd/sample.pdf")
    assert cls == "NEW_PUBLICATION"
    assert saved["identity_status"] == "UNVERIFIED"


def test_tls_error_handling_and_robots_respect(tmp_path: Path):
    """Controlled fixture: SSL CERTIFICATE_VERIFY_FAILED sets TLS_ERROR without bypassing TLS."""
    db = _init_db(tmp_path)
    conn = get_connector("dife", db, tmp_path)
    ssl_err = urllib.error.URLError("[SSL: CERTIFICATE_VERIFY_FAILED] unable to get local issuer certificate")
    with patch.object(conn, "_http_get", side_effect=ssl_err):
        res = conn.sync(max_docs=1)

    assert res["connection_status"] == "TLS_ERROR"
    assert res["tls_status"] == "CERTIFICATE_VERIFY_FAILED"
    stored = db.get_gov_connector("dife")
    assert stored["connection_status"] == "TLS_ERROR"
    assert stored["tls_status"] == "CERTIFICATE_VERIFY_FAILED"
    assert "CERTIFICATE_VERIFY_FAILED" in (stored["last_error"] or "")

    # robots.txt disallow skips download cleanly
    conn_nbr = get_connector("nbr", db, tmp_path)
    with patch.object(conn_nbr, "_is_robots_allowed", return_value=False):
        saved, cls, err = conn_nbr.acquire_document("https://nbr.gov.bd/private/doc.pdf")
    assert saved is None
    assert cls == "SKIPPED_ROBOTS"
    assert "robots.txt" in (err or "")


def test_worker_sync_fault_isolation(tmp_path: Path):
    """Controlled fixture: failure in one connector never stops subsequent connectors in worker loop."""
    from dataclasses import replace
    from app.config import get_settings

    db = _init_db(tmp_path)
    worker = Worker(db=db, settings=replace(get_settings(), storage_dir=tmp_path))

    seen: list[str] = []

    class FakeConn:
        def __init__(self, cid: str):
            self.cid = cid

        def sync(self, max_docs: int = 2) -> dict[str, Any]:
            seen.append(self.cid)
            if self.cid == "dife":
                raise RuntimeError("Simulated portal outage")
            return {"connection_status": "CONNECTED", "tls_status": "VALID", "http_status": 200}

    with patch("app.gov_connectors.get_connector", side_effect=lambda cid, db, storage_dir: FakeConn(cid)):
        worker.handle_sync_gov_connector({"max_docs": 1})

    assert set(seen) == set(CONNECTOR_REGISTRY.keys())
    failed_conn = db.get_gov_connector("dife")
    assert failed_conn["connection_status"] == "FAILED"
    assert "Simulated portal outage" in (failed_conn["last_error"] or "")


def test_nbr_url_double_slash_normalization(tmp_path: Path):
    db = _init_db(tmp_path)
    conn = get_connector("nbr", db, tmp_path)
    html = (
        '<a href="https://nbr.gov.bd//uploads/sros/VAT_SRO-148.pdf">SRO 148</a>'
        '<a href="/uploads/acts/Tax_Act.pdf">Tax Act</a>'
        '<a href="https://evil.example/uploads/sros/fake.pdf">Fake</a>'
    )
    links = conn.discover_document_links("https://nbr.gov.bd/regulations/sros/vat-sros/contents/eng", html)
    assert "https://nbr.gov.bd/uploads/sros/VAT_SRO-148.pdf" in links
    assert "https://nbr.gov.bd/uploads/acts/Tax_Act.pdf" in links
    assert all("evil.example" not in l for l in links)
