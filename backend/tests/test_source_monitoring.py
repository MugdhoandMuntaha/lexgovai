"""Automated test suite for the Regulatory Source Monitoring Engine (all 15 required scenarios).

All simulated HTML/PDF fixtures are explicitly labeled TEST FIXTURES and never represented
as live government amendments. Live HTTP checks are executed separately during verification.
"""

from __future__ import annotations

import urllib.error
from pathlib import Path

from app.db import Database
from app.source_monitoring import (
    decode_http_bytes,
    evaluate_poll_result,
    validate_source_document_match,
)
from app.worker import Worker


class _RawFetcher:
    """Controlled fixture fetcher returning explicit HTTP status, content-type, and raw bytes."""

    def __init__(self, responses: dict[str, dict | Exception]):
        self.responses = responses
        self.calls: dict[str, int] = {}

    def fetch_raw(self, url: str) -> dict:
        self.calls[url] = self.calls.get(url, 0) + 1
        item = self.responses[url]
        if isinstance(item, Exception):
            raise item
        return item


def _utf16be_html(title: str, body: str) -> bytes:
    html = f"<html><head><title>{title}</title></head><body><h3>{title}</h3><p>{body}</p></body></html>"
    return b"\xfe\xff" + html.encode("utf-16-be")


# ---------------------------------------------------------------------------
# TEST 1 — Valid official NBR VAT SRO source (portal index, demo benchmark stays gated)
# ---------------------------------------------------------------------------


def test_1_valid_official_nbr_vat_sro_source(tmp_path: Path):
    db = Database(tmp_path / "m1.db")
    src = db.get_regulation_source("mon-nbr-vat")
    assert src is not None
    assert src["url"] == "https://nbr.gov.bd/regulations/sros/vat-sros/contents/eng"

    html = (
        "<html><head><title>National Board of Revenue (NBR), Bangladesh</title></head>"
        "<body><h1>VAT SROs</h1><p>Official listing of VAT Statutory Regulatory Orders.</p></body></html>"
    ).encode("utf-8")
    ev = evaluate_poll_result(
        source=src,
        http_status=200,
        final_url=src["url"],
        content_type="text/html; charset=utf-8",
        raw_bytes=html,
    )
    assert ev.source_fetch_status == "SUCCESS"
    assert ev.document_authenticity_status == "PARTIALLY_VERIFIED"
    # Demo benchmark ('nbr-vat-sro-4.2') MUST never be marked IN_FORCE/VERIFIED without exact SRO clause!
    assert ev.legal_status == "LEGAL_REVIEW_REQUIRED"
    assert ev.mismatch_detected is False
    db.close()


# ---------------------------------------------------------------------------
# TEST 2 — Labour Act URL resolving to the Constitution
# ---------------------------------------------------------------------------


def test_2_labour_act_url_resolving_to_constitution(tmp_path: Path):
    db = Database(tmp_path / "m2.db")
    src = db.get_regulation_source("mon-bdlaws-labour")
    assert src is not None
    raw = _utf16be_html(
        "গণপ্রজাতন্ত্রী বাংলাদেশের সংবিধান",
        "Constitution of the People's Republic of Bangladesh.",
    )
    ev = evaluate_poll_result(
        source=src,
        http_status=200,
        final_url="http://bdlaws.minlaw.gov.bd/act-957.html",
        content_type="text/html; charset=utf-8",
        raw_bytes=raw,
    )
    assert ev.mismatch_detected is True
    assert ev.document_authenticity_status == "UNVERIFIED"
    assert ev.legal_status == "LEGAL_REVIEW_REQUIRED"
    assert "MISMATCH" in (ev.error_details or "").upper()
    db.close()


# ---------------------------------------------------------------------------
# TEST 3 — Income Tax URL resolving to Palli Unnayan Academy Act
# ---------------------------------------------------------------------------


def test_3_income_tax_url_resolving_to_unrelated_act(tmp_path: Path):
    db = Database(tmp_path / "m3.db")
    src = db.get_regulation_source("mon-bdlaws-tax")
    assert src is not None
    raw = _utf16be_html(
        "পল্লী উন্নয়ন একাডেমি, রংপুর আইন, ২০২৩",
        "An Act to establish the Palli Unnayan Academy in Rangpur.",
    )
    ev = evaluate_poll_result(
        source=src,
        http_status=200,
        final_url="http://bdlaws.minlaw.gov.bd/act-1440.html",
        content_type="text/html; charset=utf-8",
        raw_bytes=raw,
    )
    assert ev.mismatch_detected is True
    assert ev.document_authenticity_status == "UNVERIFIED"
    assert ev.legal_status == "LEGAL_REVIEW_REQUIRED"
    assert "MISMATCH" in (ev.error_details or "").upper()
    db.close()


# ---------------------------------------------------------------------------
# TEST 4 — Official document successfully fetched (UTF-16BE decoding verified)
# ---------------------------------------------------------------------------


def test_4_official_document_fetched_utf16(tmp_path: Path):
    db = Database(tmp_path / "m4.db")
    src = db.get_regulation_source("mon-bdlaws-labour")
    assert src is not None
    raw = _utf16be_html(
        "বাংলাদেশ শ্রম আইন, ২০০৬",
        "Bangladesh Labour Act, 2006 (Act No. 42 of 2006). Section 100: Daily Working Hours 8 hours.",
    )
    decoded = decode_http_bytes(raw, "text/html; charset=utf-8")
    assert "বাংলাদেশ শ্রম আইন, ২০০৬" in decoded

    ev = evaluate_poll_result(
        source=src,
        http_status=200,
        final_url="https://bdlaws.minlaw.gov.bd/act-952.html",
        content_type="text/html; charset=utf-8",
        raw_bytes=raw,
    )
    assert ev.source_fetch_status == "SUCCESS"
    assert ev.extraction_result == "SUCCESS"
    assert ev.document_authenticity_status == "VERIFIED"
    assert ev.mismatch_detected is False
    assert "বাংলাদেশ শ্রম আইন, ২০০৬" in ev.retrieved_document_title
    assert ev.is_https is True
    db.close()


# ---------------------------------------------------------------------------
# TEST 5 — Source unavailable (DNS/network failure)
# ---------------------------------------------------------------------------


def test_5_source_unavailable(tmp_path: Path):
    db = Database(tmp_path / "m5.db")
    src = db.get_regulation_source("mon-bdlaws-labour")
    assert src is not None
    ev = evaluate_poll_result(
        source=src,
        http_status=None,
        final_url=src["url"],
        content_type="",
        raw_bytes=b"",
        fetch_error="URLError: Name or service not known",
    )
    assert ev.source_fetch_status == "FAILED"
    assert ev.extraction_result == "FAILED"
    assert ev.document_authenticity_status == "UNVERIFIED"
    assert "URLError" in (ev.error_details or "")
    db.close()


# ---------------------------------------------------------------------------
# TEST 6 — HTTP error (404 / 500)
# ---------------------------------------------------------------------------


def test_6_http_error(tmp_path: Path):
    db = Database(tmp_path / "m6.db")
    src = db.get_regulation_source("mon-bdlaws-tax")
    assert src is not None
    w = Worker(
        db=db,
        fetcher=_RawFetcher({src["url"]: urllib.error.HTTPError(src["url"], 503, "Service Unavailable", {}, None)}),  # type: ignore[arg-type]
    )
    res = w._poll_source_structured(src)
    assert res["source_fetch_status"] == "FAILED"
    assert res["http_response_status"] == 503
    saved = db.get_regulation_source("mon-bdlaws-tax")
    assert saved is not None
    assert saved["failure_count"] >= 1
    assert saved["last_successful_fetch"] is None
    db.close()


# ---------------------------------------------------------------------------
# TEST 7 — PDF extraction failure
# ---------------------------------------------------------------------------


def test_7_pdf_extraction_failure(tmp_path: Path):
    db = Database(tmp_path / "m7.db")
    src = db.get_regulation_source("mon-nbr-vat")
    assert src is not None
    ev = evaluate_poll_result(
        source=src,
        http_status=200,
        final_url="https://nbr.gov.bd/fake-corrupt.pdf",
        content_type="application/pdf",
        raw_bytes=b"%PDF-1.4 CORRUPTED GARBAGE",
    )
    assert ev.source_fetch_status == "PARTIAL"
    assert ev.extraction_result == "FAILED"
    assert ev.document_authenticity_status == "UNVERIFIED"
    db.close()


# ---------------------------------------------------------------------------
# TEST 8 — HTML page changed without legal content changing (FALSE_POSITIVE)
# ---------------------------------------------------------------------------


def test_8_html_noise_change_is_false_positive(tmp_path: Path):
    db = Database(tmp_path / "m8.db")
    src = db.get_regulation_source("mon-bdlaws-labour")
    assert src is not None
    v1_html = (
        "<html><head><title>বাংলাদেশ শ্রম আইন, ২০০৬</title></head>"
        "<body><nav>Menu A | Menu B</nav>"
        "<main><p>Section 100: Daily working hours shall not exceed 8 hours.</p></main>"
        "<footer>Total visitors: 1001 Last updated: 10:15 AM</footer></body></html>"
    ).encode("utf-8")
    v2_html = (
        "<html><head><title>বাংলাদেশ শ্রম আইন, ২০০৬</title></head>"
        "<body><nav>Menu A | Menu B | New Promo Banner</nav>"
        "<main><p>Section 100: Daily working hours shall not exceed 8 hours.</p></main>"
        "<footer>Total visitors: 9999 Last updated: 04:45 PM Advertisement</footer></body></html>"
    ).encode("utf-8")

    w = Worker(
        db=db,
        fetcher=_RawFetcher(
            {src["url"]: {"url": src["url"], "final_url": src["url"], "status_code": 200, "content_type": "text/html", "raw_bytes": v1_html}}
        ),
    )
    r1 = w._poll_source_structured(src)
    assert r1["change_status"] == "NO_CHANGE"

    before_versions = len(db.list_regulation_versions(src["regulation_id"]))
    src2 = db.get_regulation_source("mon-bdlaws-labour")
    assert src2 is not None
    w2 = Worker(
        db=db,
        fetcher=_RawFetcher(
            {src2["url"]: {"url": src2["url"], "final_url": src2["url"], "status_code": 200, "content_type": "text/html", "raw_bytes": v2_html}}
        ),
    )
    r2 = w2._poll_source_structured(src2)
    assert r2["change_status"] == "FALSE_POSITIVE"
    assert len(db.list_regulation_versions(src["regulation_id"])) == before_versions
    db.close()


# ---------------------------------------------------------------------------
# TEST 9 — Genuine document version change preserves previous + current versions
# ---------------------------------------------------------------------------


def test_9_genuine_document_version_change(tmp_path: Path):
    db = Database(tmp_path / "m9.db")
    src = db.get_regulation_source("mon-bdlaws-labour")
    assert src is not None
    v1 = _utf16be_html("বাংলাদেশ শ্রম আইন, ২০০৬", "Section 100: Daily working hours shall not exceed 8 hours.")
    v2 = _utf16be_html("বাংলাদেশ শ্রম আইন, ২০০৬", "Section 100: Daily working hours amended to 7 hours for hazardous roles.")

    w = Worker(db=db, fetcher=_RawFetcher({src["url"]: {"url": src["url"], "final_url": src["url"], "status_code": 200, "content_type": "text/html", "raw_bytes": v1}}))
    w._poll_source_structured(src)
    before_count = len(db.list_regulation_versions(src["regulation_id"]))

    src2 = db.get_regulation_source("mon-bdlaws-labour")
    assert src2 is not None
    w2 = Worker(db=db, fetcher=_RawFetcher({src2["url"]: {"url": src2["url"], "final_url": src2["url"], "status_code": 200, "content_type": "text/html", "raw_bytes": v2}}))
    r2 = w2._poll_source_structured(src2)
    assert r2["change_status"] == "CONFIRMED_CHANGE"
    after_versions = db.list_regulation_versions(src["regulation_id"])
    assert len(after_versions) == before_count + 1
    assert any("hazardous roles" in v["text"] for v in after_versions)
    db.close()


# ---------------------------------------------------------------------------
# TEST 10 — Duplicate polling (idempotent NO_CHANGE)
# ---------------------------------------------------------------------------


def test_10_duplicate_polling(tmp_path: Path):
    db = Database(tmp_path / "m10.db")
    src = db.get_regulation_source("mon-bdlaws-labour")
    assert src is not None
    raw = _utf16be_html("বাংলাদেশ শ্রম আইন, ২০০৬", "Section 100: Identical substantive legal text.")
    fetcher = _RawFetcher({src["url"]: {"url": src["url"], "final_url": src["url"], "status_code": 200, "content_type": "text/html", "raw_bytes": raw}})
    w = Worker(db=db, fetcher=fetcher)

    w._poll_source_structured(src)
    before = len(db.list_regulation_versions(src["regulation_id"]))
    src2 = db.get_regulation_source("mon-bdlaws-labour")
    assert src2 is not None
    r2 = w._poll_source_structured(src2)
    assert r2["change_status"] == "NO_CHANGE"
    assert len(db.list_regulation_versions(src["regulation_id"])) == before
    db.close()


# ---------------------------------------------------------------------------
# TEST 11 — Repealed or superseded document
# ---------------------------------------------------------------------------


def test_11_repealed_or_superseded_document(tmp_path: Path):
    db = Database(tmp_path / "m11.db")
    src = db.get_regulation_source("mon-bdlaws-labour")
    assert src is not None
    raw = _utf16be_html(
        "বাংলাদেশ শ্রম আইন, ২০০৬",
        "Notice: This former provision has been repealed and superseded by a later statutory enactment.",
    )
    ev = evaluate_poll_result(
        source=src,
        http_status=200,
        final_url=src["url"],
        content_type="text/html",
        raw_bytes=raw,
    )
    assert ev.legal_status == "REPEALED"
    db.close()


# ---------------------------------------------------------------------------
# TEST 12 — Unverified document (non-official domain)
# ---------------------------------------------------------------------------


def test_12_unverified_non_official_domain():
    src = {
        "id": "custom-blog",
        "name": "Third Party Tax Blog",
        "regulation_id": "income-tax-act-2023",
        "url": "https://unofficial-tax-blog.example.com/income-tax",
    }
    raw = b"<html><head><title>Third Party Tax Blog</title></head><body><p>Summary of income tax rules.</p></body></html>"
    ev = evaluate_poll_result(
        source=src,
        http_status=200,
        final_url=src["url"],
        content_type="text/html",
        raw_bytes=raw,
    )
    assert ev.source_fetch_status == "SUCCESS"
    assert ev.document_authenticity_status == "UNVERIFIED"
    assert ev.legal_status == "LEGAL_REVIEW_REQUIRED"


# ---------------------------------------------------------------------------
# TEST 13 — Worker retry
# ---------------------------------------------------------------------------


def test_13_worker_retry(tmp_path: Path):
    db = Database(tmp_path / "m13.db")
    job = db.enqueue_job(job_type="test_retry", payload={"x": 1}, idempotency_key="retry-k1")
    assert job is not None

    attempts = {"n": 0}
    w = Worker(db=db)

    def flaky_handler(payload):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise RuntimeError("Transient network timeout")

    w.handlers["test_retry"] = flaky_handler
    # Attempt 1 fails -> rescheduled back to pending
    leased1 = db.acquire_job_lease()
    assert leased1 is not None
    try:
        w.handlers[leased1["type"]](leased1["payload"])
    except RuntimeError as exc:
        db.fail_job(leased1["id"], str(exc), backoff_seconds=1)
    row1 = db._fetchone("SELECT status, attempts FROM jobs WHERE id = ?", (job["id"],))
    assert row1 is not None and row1["status"] == "pending" and row1["attempts"] == 1

    # Simulate immediate retry window
    db._execute("UPDATE jobs SET run_at = '2000-01-01T00:00:00+00:00' WHERE id = ?", (job["id"],))
    leased2 = db.acquire_job_lease()
    assert leased2 is not None
    w.handlers[leased2["type"]](leased2["payload"])
    db.complete_job(leased2["id"])
    row2 = db._fetchone("SELECT status, attempts FROM jobs WHERE id = ?", (job["id"],))
    assert row2 is not None and row2["status"] == "completed" and row2["attempts"] == 2
    db.close()


# ---------------------------------------------------------------------------
# TEST 14 — Queue failure (exhausted retries never fake completed)
# ---------------------------------------------------------------------------


def test_14_queue_failure_dead_letter(tmp_path: Path):
    db = Database(tmp_path / "m14.db")
    job = db.enqueue_job(job_type="test_dead", payload={}, idempotency_key="dead-k1")
    assert job is not None
    for _ in range(5):
        db._execute("UPDATE jobs SET run_at = '2000-01-01T00:00:00+00:00' WHERE id = ?", (job["id"],))
        leased = db.acquire_job_lease()
        assert leased is not None
        db.fail_job(leased["id"], "Permanent 500 error", backoff_seconds=1)
    row = db._fetchone("SELECT status FROM jobs WHERE id = ?", (job["id"],))
    assert row is not None and row["status"] == "dead_letter"
    stats = db.get_queue_stats()
    assert stats["completed_count"] == 0
    assert stats["dead_letter_count"] == 1
    db.close()


# ---------------------------------------------------------------------------
# TEST 15 — Incorrect benchmark-to-source mapping rejected
# ---------------------------------------------------------------------------


def test_15_incorrect_benchmark_mapping_rejected():
    res = validate_source_document_match(
        source_id="mon-bdlaws-labour",
        expected_title="Bangladesh Labour Act, 2006",
        retrieved_title="গণপ্রজাতন্ত্রী বাংলাদেশের সংবিধান",
        retrieved_headings=["The Constitution of the People's Republic of Bangladesh"],
    )
    assert res["matched"] is False
    assert res["mismatch_code"] == "SOURCE_DOCUMENT_MISMATCH"
