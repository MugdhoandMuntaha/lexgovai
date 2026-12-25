"""Generate comprehensive Markdown documentation for LexGOV AI.

Usage:
    cd backend
    .\\.venv\\Scripts\\python.exe scripts\\generate_project_docs_md.py

Output:
    docs/LexGOV_AI_Full_Project_Documentation.md

Security note:
    Never reads backend/.env and never includes any secret keys or tokens.
"""

from __future__ import annotations

import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = Path(__file__).resolve().parent
OUTPUT_PATH = PROJECT_ROOT / "docs" / "LexGOV_AI_Full_Project_Documentation.md"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from generate_project_docs_pdf import _GROUP_ORDER, collect_all_endpoints  # noqa: E402


def _md_escape(text: str) -> str:
    return (text or "--").replace("|", "\\|").replace("\n", " ").strip() or "--"


def build_markdown(endpoints: list[tuple[str, str, str, str]]) -> str:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    grouped: dict[str, list[tuple[str, str, str, str]]] = defaultdict(list)
    for ep in endpoints:
        grouped[ep[2]].append(ep)

    unique_paths = len({ep[1] for ep in endpoints})

    endpoint_sections: list[str] = []
    for grp in _GROUP_ORDER:
        rows = grouped.get(grp)
        if not rows:
            continue
        endpoint_sections.append(f"### {grp} ({len(rows)} operations)\n")
        endpoint_sections.append("| Method | Endpoint Path | Purpose / Summary |")
        endpoint_sections.append("| --- | --- | --- |")
        for m, path, _g, desc in rows:
            endpoint_sections.append(
                f"| `{m}` | `{path}` | {_md_escape(desc)} |"
            )
        endpoint_sections.append("")

    # Any unexpected groups not in _GROUP_ORDER
    for grp, rows in grouped.items():
        if grp in _GROUP_ORDER:
            continue
        endpoint_sections.append(f"### {grp} ({len(rows)} operations)\n")
        endpoint_sections.append("| Method | Endpoint Path | Purpose / Summary |")
        endpoint_sections.append("| --- | --- | --- |")
        for m, path, _g, desc in rows:
            endpoint_sections.append(f"| `{m}` | `{path}` | {_md_escape(desc)} |")
        endpoint_sections.append("")

    endpoints_md = "\n".join(endpoint_sections).rstrip()

    return f"""# LexGOV AI — Full Technical & Product Documentation

> **Bangladesh Regulatory Intelligence, Official Government Data Acquisition, Legal Verification Workflow & SME SOP Compliance Management Platform**

| Document Metadata | Value | Document Metadata | Value |
| --- | --- | --- | --- |
| **Document Version** | 1.0 (Phase 14 Complete) | **Database Schema** | SQLite Schema V13 |
| **Backend Runtime** | Python 3.14.2 / FastAPI 0.168.4 | **Frontend Stack** | Next.js 16.2.12 / React 19.2.8 |
| **Live Docs Archived** | 17 (15 Individual + 2 Portal Index) | **Extracted Provisions** | 57 (Pending Human Review) |
| **REST API Endpoints** | {len(endpoints)} Operations ({unique_paths} Unique Paths) | **Generated Date** | {today} |

> **Legal Integrity & Evidence Notice:** LexGOV AI is an assistive regulatory intelligence and compliance management platform. It never claims "100% legal compliance" or "zero hallucination risk". Automated downloads, extractions, and AI explanations do not constitute legal verification. Every statutory requirement in production requires traceable official source evidence and mandatory human legal review.

---

## Table of Contents

1. [01. Executive Overview & Product Mission](#01-executive-overview--product-mission)
2. [02. System Architecture & Technology Stack](#02-system-architecture--technology-stack)
3. [03. Database Architecture (SQLite Schema V1 → V13)](#03-database-architecture-sqlite-schema-v1--v13)
4. [04. Real Government Data Acquisition & Source Monitoring](#04-real-government-data-acquisition--source-monitoring)
5. [05. Legal Integrity & Phase 14 Verified Legal Intelligence](#05-legal-integrity--phase-14-verified-legal-intelligence)
6. [06. 5-Agent RAG Compliance Benchmarking Pipeline](#06-5-agent-rag-compliance-benchmarking-pipeline)
7. [07. Complete REST API Reference ({len(endpoints)} Endpoints)](#07-complete-rest-api-reference)
8. [08. Frontend Application Architecture & Route Map](#08-frontend-application-architecture--route-map)
9. [09. Subscriptions, Quotas, Security & Audit Controls](#09-subscriptions-quotas-security--audit-controls)
10. [10. Setup, Operations, CLI, Worker & Testing](#10-setup-operations-cli-worker--testing)
11. [11. Known Limitations & Recommended Roadmap](#11-known-limitations--recommended-roadmap)

---

## 01. Executive Overview & Product Mission

LexGOV AI is a regulatory intelligence, official government data acquisition, and Standard Operating Procedure (SOP) compliance management platform built primarily for Bangladeshi manufacturing and commercial SMEs. It bridges the gap between official Bangladesh government publications (statutes, SROs, notifications, and gazettes) and real internal company policies, operational controls, and evidence.

### Core Product Capabilities

- **Official Government Data Acquisition:** 7 fault-isolated, strict-TLS connectors retrieve real documents from official Bangladesh government portals, archiving originals immutably by SHA-256 hash.
- **Legal Source Verification & Review Gates:** Structural provision extraction separates verbatim Bangla/English text from plain-language explanations and enforces a mandatory 3-check human legal review checklist before any provision becomes `VERIFIED`.
- **Phase 14 Verified Legal Intelligence:** Connects verified provisions to amendment intelligence, rich company applicability assessments, bilingual SOP mapping, a 10-step traceability chain, evidence assessments, and persistent corrective actions.
- **5-Agent RAG Compliance Benchmarking:** Compares uploaded company SOP PDF/TXT documents against statutory changes using Gemini embeddings, ChromaDB vector search, semantic redline drafting, and deterministic RapidFuzz citation verification.
- **Bangladesh Legal Library & Alert Center:** Provides FTS5 searchable legal library statutes, version diffs, watchlists, and multi-channel notifications (in-app, email, SMS, WhatsApp) with mock-safe fallback.

### Non-Negotiable Honesty & Legal Integrity Principles

- **Zero Fabricated Legal Claims:** Never invent laws, SRO numbers, section citations, deadlines, penalties, or entitlements. Unverified requirements display: *"Legal requirement not yet verified — professional review required."*
- **Strict Demo / Production Separation:** Seeded illustrative records carry `is_sample=1`, are quarantined inside the dedicated **Demo / Test Data** tab, and never generate real compliance orders or confirmed gaps.
- **Four Separated Monitoring Statuses:** Fetch success (`HTTP 200`) does not prove authenticity; authenticity does not prove in-force status; an authentic document does not automatically establish applicability to a specific SME.
- **Missing Upload ≠ Legal Violation:** Absent SOP documents are classified as `EVIDENCE REQUIRED` or `INFORMATION REQUIRED`, never as confirmed statutory violations.
- **No Absolute Guarantees:** The platform replaces "Zero Hallucination Risk" or "100% legally compliant" claims with multi-dimensional confidence breakdowns and append-only audit trails.

### Target SME Operational Roles

Rather than assuming enterprise legal departments, LexGOV AI assigns practical Bangladeshi SME roles:

- Managing Director / Owner
- Compliance Coordinator
- Admin & HR Officer
- Accountant
- Production Manager
- Quality Supervisor
- Warehouse Officer
- Sales & Procurement Officer
- External Legal Counsel (for high-risk reviews and statutory filings)

---

## 02. System Architecture & Technology Stack

```mermaid
flowchart TD
    FE["Frontend — Next.js 16 + React 19 + Tailwind CSS (Port 3000)<br/>Public Browse (/, /pricing) | 6-Tab /monitoring | Legal Review Workspace | Legal Library | Alert Center"]
    API["FastAPI Backend (Port 8000)<br/>Auth, RBAC, Quotas, CSRF, SSE<br/>5-Agent RAG Pipeline & Verification<br/>Monitoring, Provision Review & File API"]
    WK["Background Worker (app.worker)<br/>Transactional SQLite Job Queue<br/>Fault-Isolated Gov Connector Syncs<br/>Outbox, Deadlines & Alert Escalation"]
    DB[("SQLite Schema V13<br/>compliance.db<br/>FTS5 Legal Library & Audit Logs")]
    VEC["Vector + File Archive<br/>ChromaDB SOP Chunks<br/>gov_documents/ SHA-256 Originals"]
    EXT["External Sources & AI<br/>7 BD Gov Portals (Strict TLS)<br/>Google Gemini LLM / Embeddings<br/>SMS / WhatsApp / SMTP (mock-safe)"]

    FE -->|"/api/* & /l/* proxy"| API
    API <--> WK
    API --> DB
    API --> VEC
    API --> EXT
    WK --> DB
    WK --> VEC
    WK --> EXT
```

### Runtime & Dependency Inventory

| Layer | Library / Version | Role in LexGOV AI |
| --- | --- | --- |
| Backend Runtime | Python `3.14.2` | Virtual env at `backend/.venv`; strict stdlib SSL & `robotparser` |
| API Framework | FastAPI `0.168.4` / Uvicorn `0.58.0` | App factory `app.main:create_app`; SSE streaming & middleware |
| AI / LLM SDK | `google-genai 3.12.0` | Gemini text generation & `gemini-embedding-001` (429 retry logic) |
| Vector Store | ChromaDB `1.5.9` | Persistent SOP chunk indexing at `backend/storage/chroma` |
| Citation Verification | RapidFuzz `4.0.1` | Deterministic fuzzy span verification (no LLM hallucination) |
| PDF & Image Processing | `pypdf 7.4.2`, `pypdfium2 5.16.0`, `Pillow 13.0.0` | Page-level PDF text extraction & OCR readiness detection |
| Report Generation | ReportLab `5.2.0` | Programmatic PDF documentation & compliance audit exports |
| Auth & Security | `PyJWT 2.15.1`, `python-dotenv 1.2.4` | Signed session cookies, optional Supabase JWT verification |
| Frontend Framework | Next.js `16.2.12` / React `19.2.8` | App Router, Server Components, dev proxy rewrites to `:8000` |
| Styling & Icons | Tailwind CSS `3.4.4` / `lucide-react 1.16.0` | Deep Teal (`#0D6E6E`) design system; TypeScript 5 |
| Testing | `pytest 9.2.0` / ESLint `9.39.5` | Offline deterministic test suites + frontend lint checks |
| Optional / Not Installed | Playwright | Connectors use strict-TLS HTTP + HTML/PDF parsing directly |

### Repository Directory Layout

```text
lexgovai-main/
├── backend/
│   ├── app/                  Core FastAPI services
│   │   ├── alerts/           Multi-channel Alert Center (router, SMS, WhatsApp, email)
│   │   ├── billing/          Billing provider abstraction (mock-safe default)
│   │   └── legal_library/    Discovery, ingestion pipeline, FTS5 search, seeding
│   ├── data/                 Seed regulations, law_sources.json, sample SOPs
│   ├── scripts/              generate_project_docs_pdf.py, generate_project_docs_md.py
│   ├── storage/              compliance.db, chroma/, gov_documents/<connector>/<sha24>.<ext>
│   ├── tests/                18 automated pytest modules (offline + real-file E2E)
│   └── requirements.txt      Python dependency spec
├── frontend/
│   └── src/
│       ├── app/(public)/     /login and /signup (split-screen auth)
│       ├── app/(app)/        25 authenticated & public-browse routes
│       ├── components/       Navbar, AppsMenu, Footer, BrandLogo, UsageMeter, etc.
│       ├── context/          AuthContext (session & upgrade modal state)
│       ├── lib/              api.ts, serverApi.ts, types.ts
│       └── proxy.ts          Next.js 16 route protection middleware
├── docs/                     ADRs, checklists, PDF & Markdown documentation
├── manage_users.py           Root helper for user management
└── start.ps1                 Convenience startup script (Windows PowerShell)
```

### Key Backend Modules (`backend/app/`)

| Module | Responsibility |
| --- | --- |
| `main.py` | FastAPI app factory, CSRF/CORS/logging middleware, all public & protected REST endpoints. |
| `db.py` | Thread-safe SQLite layer, versioned migrations V1–V13, all CRUD & audit-logging helpers. |
| `gov_connectors.py` | 7 independent BD government connectors, strict-TLS HTTP, SSRF/robots guards, SHA-256 archiving. |
| `source_monitoring.py` | UTF-16BE/UTF-8 BOM decoder, substantive HTML stack parser, source-identity validation. |
| `provision_engine.py` | Structural extractor (Chapter/Section/Subsection/Clause) + Bijoy/legacy font noise detector. |
| `impact_center.py` | 6-section cards, 15-section dossier, amendment intelligence, applicability & 10-step chain. |
| `legal_integrity.py` | Citation verification, official domain checks, penalty/deadline extraction, semantic redlines. |
| `agents.py` / `pipeline.py` | 5-Agent RAG pipeline (Watcher, Retriever, Impact Analyzer, Action Planner, Critic/Verifier). |
| `llm.py` / `ocr.py` | Gemini API wrapper with 429 retry backoff, batched embeddings, and Vision OCR adapter. |
| `documents.py` / `vectorstore.py` | PDF/TXT chunking, SOP ingestion, and persistent ChromaDB vector retrieval. |
| `worker.py` | Transactional SQLite job queue daemon with atomic leases, retries, dead-lettering, outbox. |
| `plans.py` / `entitlements.py` / `usage.py` | 4-tier plan catalog, fail-closed capability checks, reserve/commit/release metering. |
| `auth.py` / `subscriptions.py` | PBKDF2 password hashing, sessions, Supabase JWT support, plan lifecycle management. |
| `report.py` / `sop_pdf.py` | Audit-ready Markdown export & Legal Source Verification Summary generation. |

---

## 03. Database Architecture (SQLite Schema V1 → V13)

LexGOV AI persists state in a single thread-safe SQLite database (`backend/storage/compliance.db`) managed by sequential, idempotent migrations inside `Database._migrate()`. Every schema upgrade preserves existing rows and records its version inside `schema_version`.

| Version | Milestone | Tables & Additive Changes |
| --- | --- | --- |
| **V1** | Core MVP | `company_profiles`, `documents`, `action_plans`, `watcher_results` |
| **V2** | Multi-Tenant SaaS | `users`, `workspaces`, `memberships`, `sessions`, `subscriptions`, `subscription_events`, `usage_counters`, `usage_events`, `checklist_items`, `webhook_events` |
| **V3** | Monitoring & Ops | `regulations`, `regulation_versions`, `regulation_sources`, `regulatory_changes`, `news_items`, `monitor_subscriptions`, `notifications`, `notification_preferences`, `outbox`, `jobs`, `deadlines`, `reminder_log`, `assistant_threads`, `assistant_messages`, `invites`, `activity_events`, `comments`, `finding_reviews`, `api_keys`, `support_tickets` |
| **V4** | Auth & OCR | Additive columns: `users.supabase_user_id`; `documents.extraction_method`, `ocr_confidence`, `ocr_notes` |
| **V5** | BD Legal Library | `law_sources`, `laws`, `law_versions`, `law_sections`, `law_sections_fts` (FTS5), `law_relations`, `law_review_queue`, `law_watchlist`, `law_ingest_runs` |
| **V6–V7** | Alert Center | `alert_events`, `alerts`, `alert_deliveries`, `alert_preferences`, `compliance_owners`, `user_channels`, `workspace_alert_settings`, `sms_otps`, `short_links` |
| **V8** | Account Recovery | `password_reset_tokens` for secure reset flows |
| **V9** | Legal Integrity | `legal_sources` and append-only `legal_audit_logs` |
| **V10** | Source Monitoring | 19 additive columns on `regulation_sources` for 4-status separation, timestamps, HTTP codes, hashes & corrected official URLs |
| **V11** | Gov Acquisition | `gov_connectors` (7 authorities), `acquired_documents` (8 stage statuses), `acquired_document_versions`, `acquired_document_pages`, `connector_fetch_logs` |
| **V12** | Provisions & Review | `extracted_provisions`, `provision_review_logs`, and `acquired_documents.document_kind` (`individual_document` vs `portal_index`) |
| **V13** | Phase 14 Intelligence | `compliance_evidence_records`, `verified_corrective_actions`; additive amendment columns on `extracted_provisions`; 10 nullable applicability columns on `company_profiles` |

### Key Relational Integrity Rules

- **Immutable Document Preservation:** `acquired_documents` enforces `UNIQUE(connector_id, sha256_hash)`. Re-fetching identical bytes returns `DUPLICATE`; changed bytes at the same URL create a new version row in `acquired_document_versions` preserving `previous_hash` and both files on disk.
- **Human Decision Protection:** `save_extracted_provisions()` is idempotent and explicitly skips overwriting provisions already marked `VERIFIED`, `REJECTED`, or `SUPERSEDED`.
- **Workspace Isolation:** All tenant data (`company_profiles`, `documents`, `action_plans`, `compliance_evidence_records`, `verified_corrective_actions`) is scoped by `workspace_id`.
- **Append-Only Audit Trails:** Every poll, acquisition, human review, amendment update, evidence assessment, and corrective action transition writes an immutable record to `legal_audit_logs` (and `provision_review_logs` for provision reviews).

---

## 04. Real Government Data Acquisition & Source Monitoring

LexGOV AI implements 7 independent, fault-isolated connectors in `backend/app/gov_connectors.py`. Every HTTP request enforces SSRF protection (`validate_url_ssrf`), strict TLS validation (`ssl.create_default_context()`), polite rate limiting, bounded retries (no retry on SSL failures), a 20 MB download cap, and `robots.txt` checks.

| Connector ID | Official Portal URL | Access Method | Status | TLS / HTTP | Live Evidence Notes |
| --- | --- | --- | --- | --- | --- |
| `bdlaws` | https://bdlaws.minlaw.gov.bd/ | HTML (UTF-16BE BOM) | `CONNECTED` | VALID (HTTP 200) | Labour Act 2006 & Companies Act 1994 sections acquired |
| `nbr` | https://nbr.gov.bd/ | HTML + PDF download | `CONNECTED` | VALID (HTTP 200) | VAT SRO-147/148 PDFs & 287-page Income Tax Act 2023 PDF |
| `gazettes_dpp` | https://gazettes.dpp.gov.bd/ | HTML link discovery | `CONNECTED` | VALID (HTTP 200) | Portal index pages archived & versioned |
| `bdcode` | https://bdcode.gov.bd/ | HTML parsing | `CONNECTED` | VALID (HTTP 200) | Reachable; homepage yielded no matching direct PDFs |
| `dife` | https://dife.gov.bd/ | HTML + PDF download | `TLS_ERROR` | CERT VERIFY FAILED | Missing local issuer CA in server TLS chain |
| `doe` | https://doe.gov.bd/ | HTML + PDF download | `TLS_ERROR` | CERT VERIFY FAILED | Missing local issuer CA in server TLS chain |
| `fireservice` | https://fireservice.gov.bd/ | HTML + PDF download | `TLS_ERROR` | CERT VERIFY FAILED | Missing local issuer CA in server TLS chain |

> **Strict TLS Policy (Security Rule):** SSL certificate verification is NEVER disabled (`verify=False` is prohibited). Portals with incomplete certificate chains (`dife.gov.bd`, `doe.gov.bd`, `fireservice.gov.bd`) are reported honestly as `TLS_ERROR / CERTIFICATE_VERIFY_FAILED` until official intermediate CA chains are valid.

### Historical Source Mapping Corrections & Technical Fixes

- **Bangladesh Labour Act URL Fixed:** Replaced wrong URL `act-957.html` (Constitution of Bangladesh) with official https://bdlaws.minlaw.gov.bd/act-952.html.
- **Income Tax Act URL Fixed:** Replaced wrong URL `act-1440.html` (Palli Unnayan Academy, Rangpur Act) with NBR's official portal https://nbr.gov.bd/regulations/acts/income-tax-acts/eng/eng.
- **UTF-16BE Decoding:** `bdlaws.minlaw.gov.bd` serves UTF-16BE BOM (`0xFEFF`) bytes despite declaring UTF-8 in meta tags. `source_monitoring.decode_http_bytes()` detects BOMs accurately.
- **Substantive HTML Tag Stack:** Fixed `_SubstantiveHTMLParser` to use a tag stack so `<div class="navbar">` closes cleanly — expanding extracted Labour Act text from 23 characters to **16,034 Bangla characters**.
- **NBR Relative URL & Double-Slash Fix:** Normalized double slashes and malformed `/contents/uploads/` links, and increased NBR read timeout from `20s` to `45s`.
- **4-Status Separation in Monitoring:** Tracks `SOURCE_FETCH_STATUS`, `DOCUMENT_AUTHENTICITY_STATUS`, `LEGAL_STATUS`, and `CHANGE_STATUS` independently.

### Verified Live Database Baseline (`compliance.db` — Schema V13)

| Metric | Live Value | Verification Notes |
| --- | --- | --- |
| Acquired Documents (Total) | `17` | 15 individual statutory documents + 2 BG Press portal index pages |
| Real Extracted Provisions | `57` | Language breakdown: `bn=2`, `bn+en=9`, `en=46` |
| Pending Human Legal Review | `57` | 55 `LEGAL_VERIFICATION_REQUIRED` + 2 `EXTRACTION_REVIEW_REQUIRED` |
| Human-Verified (`VERIFIED`) | `0` | Intentional honest baseline — zero automated self-approvals |
| Quarantined Demo Regulations | `3` | 6 `regulation_versions` rows with `is_sample=1` (Demo tab only) |
| Bangladesh Legal Library | `8 laws` | 9 `law_versions`, 63 `law_sections` with FTS5 search index |
| Workspace Company Profiles | `2` | `Bataa` & `BCPL` (with 2 uploaded SOP PDFs totaling ~238 KB text) |

### Sample Real Official Documents Archived on Disk

| Official Document | Format | Size | Lang | Extraction / Metadata |
| --- | --- | --- | --- | --- |
| বাংলাদেশ শ্রম আইন, ২০০৬ (`act-952`, 6 sections) | HTML | 49–61 KB | `bn+en` | Sections 5, 33, 46, 89, 100, 108 (`২০০৬ সনের ৪২ নং আইন`) |
| কোম্পানী আইন, ১৯৯৪ (`act-788`, 3 sections) | HTML | 50–75 KB | `bn+en` | Sections 1, 2, 3 (`১৯৯৪ সনের ১৮ নং আইন`) |
| NBR `VAT_SRO-148.pdf` | PDF | 165 KB | `bn` | `এস.আর.ও. নং-১৪৮-আইন/২০২৬/৩৫৩-মূসক` (flagged `EXTRACTION_REVIEW_REQUIRED`) |
| NBR `VAT_SRO-147.pdf` | PDF | 158 KB | `bn` | `এস.আর.ও. নং-১৪৭-আইন/২০২৬/৩৫২-মূসক` (flagged `EXTRACTION_REVIEW_REQUIRED`) |
| NBR `3190-SRO-404` (287 pages) | PDF | 1.60 MB | `en` | *The Income Tax Act, 2023 (Authentic English Text)* — `S.R.O No-404-Law/2025` / `Act No. XII of 2023` (46 sections) |
| NBR `Final_Report` (pre-fix) | PDF | 270 KB | `unknown` | Honestly retained as extraction `FAILED` (HTML error body) |

---

## 05. Legal Integrity & Phase 14 Verified Legal Intelligence

Phase 14 converts human-verified government provisions into company-specific, evidence-backed compliance intelligence through a deterministic, auditable **10-step traceability chain**.

```mermaid
flowchart LR
    S1["1. Official Document"] --> S2["2. Verified Provision"]
    S2 --> S3["3. Legal Obligation"]
    S3 --> S4["4. Company Applicability"]
    S4 --> S5["5. Company SOP"]
    S5 --> S6["6. SOP Section"]
    S6 --> S7["7. Control"]
    S7 --> S8["8. Required Evidence"]
    S8 --> S9["9. Compliance Finding"]
    S9 --> S10["10. Corrective Action (CA)"]
```

### Structural Provision Extraction (`provision_engine.py`)

Extracts hierarchical verbatim structures (`Document → Chapter → Section → Subsection → Clause → Verbatim Legal Text`) from BDLaws section HTML pages and NBR PDFs. Portal indexes (`document_kind='portal_index'`) yield zero provisions. A legacy-font detector flags Bijoy/ANSI-to-Unicode ligature noise as `EXTRACTION_REVIEW_REQUIRED` with lowered confidence (e.g., `0.58`).

### Mandatory 3-Check Human Legal Review Gate

Supported review statuses: `EXTRACTED`, `EXTRACTION_REVIEW_REQUIRED`, `IDENTITY_VERIFICATION_REQUIRED`, `LEGAL_VERIFICATION_REQUIRED`, `VERIFIED`, `REJECTED`, and `SUPERSEDED`. Transitioning to `VERIFIED` returns `HTTP 400` unless **ALL three checks** are explicitly confirmed:

1. **`document_identity_verified`:** Reviewer matched the preserved original file against the official authority & document number.
2. **`provision_number_verified`:** Reviewer confirmed the exact section, subsection, and clause identifiers.
3. **`extraction_confirmed`:** Reviewer confirmed verbatim text accuracy (or entered audited `corrected_text`, preserving original text).

### Phase 14 Intelligence Pillars

| Pillar | Implementation & Rules |
| --- | --- |
| **Amendment Intelligence** | Tracks `amendment_status` (`UNKNOWN`, `UNAMENDED_VERIFIED`, `AMENDED`, `REPEALED`, `SUPERSEDED`), `in_force_status`, `superseded_by_provision_id`, `effective_date`, `applicable_from_date`, and `applicable_until_date`. Evaluates `applies_on_date` for any `as_of_date` — never assumes latest download equals current law. |
| **Company Applicability Engine** | Reads 10 real `company_profiles` fields (`manufacturing_activities`, `factory_location`, `factory_category`, `employee_count`, `female_employee_count`, `products_and_processes`, `tin_number`, `bin_number`, `env_license_status`, `operational_licenses`). Classifies as `APPLICABLE`, `POTENTIALLY APPLICABLE`, `NOT APPLICABLE — REASON DOCUMENTED`, or `LEGAL VERIFICATION REQUIRED`, listing exact `missing_company_inputs`. |
| **Bilingual SOP Mapping** | Cross-lingual concept clusters map Bangla statutory terms (e.g., প্রসূতি/maternity, অভিযোগ/grievance, কর্মঘণ্টা/working hours, নিয়োগপত্র/appointment, মূসক/VAT SRO) to English SME SOP sections and vice versa, explaining `why_related` on every mapping. |
| **Evidence Assessment** | Distinguishes 5 statuses: `CONTROL VERIFIED`, `EVIDENCE REQUIRED`, `POTENTIAL GAP`, `CONFIRMED GAP — EVIDENCE SUPPORTS THE FINDING`, and `LEGAL REVIEW REQUIRED`. Missing uploads never inflate into violations. |
| **Corrective Action Lifecycle** | Persisted in `verified_corrective_actions` with `finding_id`, legal source & provision, affected SOP section, risk rationale, responsible SME role, internal deadline, verified statutory deadline (`null` if unverified), required evidence, and reviewer closure history (`OPEN → IN_PROGRESS → PENDING_CLOSURE_REVIEW → CLOSED`). |
| **Anti-Contamination Guards** | `validate_source_relationships()` and `filter_cross_source_text()` reject foreign-domain references (e.g., NBR VAT SRO text inside a Labour Act card) and isolate `DEMO / HYPOTHETICAL` records. |

---

## 06. 5-Agent RAG Compliance Benchmarking Pipeline

When a user runs an audit on an uploaded SOP via `/api/analyze` or streaming `/api/analyze/stream` (SSE), LexGOV AI executes a five-stage pipeline implemented across `agents.py`, `pipeline.py`, and `legal_integrity.py`:

| # | Agent | Role & Guarantees |
| --- | --- | --- |
| **01** | **Watcher** | SHA-256 + line diff of regulation versions; Gemini summarizes changes and extracts testable obligations (cached per version hash + model). |
| **02** | **Retriever** | Batches embeddings (`gemini-embedding-001`, batch=50, `429` `retryDelay` backoff) and queries ChromaDB for top-k matching SOP chunks. |
| **03** | **Impact Analyzer** | Structured JSON evaluation comparing obligations to retrieved SOP chunks (`gap`, `conflict`, `outdated_reference`), impact score (`0–100`), and urgency. |
| **04** | **Action Plan / Redliner** | Drafts replacement SOP clauses with semantic conflict validation (duplicate clauses, contradictions, missing definitions, inconsistent deadlines, conflicting authority). |
| **05** | **Critic / Verifier** | **100% deterministic (NO LLM).** RapidFuzz verifies every quoted span against source text, outputs multi-dimensional confidence breakdown (source verification, citation accuracy, applicability, interpretation, evidence completeness), and flags items below review threshold (`0.75`). |

**Audit Report Output:** Exported Markdown reports (`/api/action-plans/{{id}}/report`) include a dedicated **LEGAL SOURCE VERIFICATION SUMMARY** separating verified references, partial references, unverified references, citation mismatches, outdated references, and pending human legal reviews.

---

## 07. Complete REST API Reference

All **{len(endpoints)} registered HTTP endpoints** ({unique_paths} unique paths) extracted directly from `create_app().openapi()['paths']` and served by FastAPI on port `8000`. In local development, `frontend/next.config.ts` proxies `/api/*` and `/l/*` to `http://127.0.0.1:8000` (with a 300s proxy timeout for large PDF ingestion).

{endpoints_md}

---

## 08. Frontend Application Architecture & Route Map

LexGOV AI uses a **Public Browse + Login-to-Use** access model enforced by Next.js 16 `frontend/src/proxy.ts`. Visitors may freely browse `/` and `/pricing`; all operational routes redirect unauthenticated users to `/login?next=...`. The UI uses a Deep Teal (`#0D6E6E`) and soft mint (`#E8F5F4`) palette, 4px/8px spacing grid, monochromatic Lucide icons, and WCAG AA contrast with custom scales-of-justice branding (`BrandLogo.tsx`, SVG/ICO favicons).

| Route(s) | Access | Description |
| --- | --- | --- |
| `/` | Public Browse | Home overview / landing workspace with floating pill Navbar & Footer. |
| `/pricing` | Public Browse | 4-tier pricing cards & full 23-capability comparison matrix. |
| `/login`, `/signup` | Public | Split-screen `AuthSplitShell` sign-in & account creation pages. |
| `/upload` | Protected | SOP ingestion wizard (PDF/TXT), company profile reuse/resolution, Start Fresh mode. |
| `/analysis` | Protected | Real-time SSE execution view for the 5-Agent RAG pipeline. |
| `/action-plan/[id]` | Protected | Compliance Audit Report, LCS redline viewer, confidence breakdown, export. |
| `/regulations` | Protected | Regulation watcher, version diffs & amendment tracking. |
| `/monitoring` | Protected | 6-tab Impact Center: Acquired Docs, Extracted Provisions, Pending Review, Verified Legal, Official Sources, Demo / Test Data. |
| `/monitoring/[sourceId]` | Protected | 15-section Regulatory Intelligence & Compliance Impact dossier. |
| `/monitoring/review/[provisionId]` | Protected | Side-by-side Legal Review Workspace (iframe PDF/HTML + 3-check gate + 10-step chain). |
| `/laws`, `/laws/[id]`, `/laws/[id]/diff`, `/laws/coverage` | Protected | Bangladesh Legal Library search, statute reader, diffs & source coverage. |
| `/assistant` | Protected | AI Compliance Assistant (reachable via AppsMenu). |
| `/news`, `/notifications`, `/alerts` | Protected | Regulatory news feed, notification center, multi-channel alert center. |
| `/account` | Protected | Workspace info, active plan, fixed `UsageMeter` progress bars, renewal controls. |
| `/team`, `/support` | Protected | Member invites/roles & priority support tickets. |
| `/settings/alert-routing` | Protected | Quiet hours, compliance owners, SMS/WhatsApp/email channel config. |
| `/settings/api-keys`, `/settings/notifications` | Protected | Programmatic API key management & personal notification prefs. |
| `/admin`, `/admin/laws` | Admin | Platform user management & law source ingestion/review console. |

---

## 09. Subscriptions, Quotas, Security & Audit Controls

| Plan | Monthly Price | Core Quotas & Capabilities |
| --- | --- | --- |
| **Free** | ৳0 / mo | Start Fresh questionnaire, curated news, general guidance; immediate history only. |
| **Starter** | ৳999 / mo | 10 detailed analyses/mo, 5 SOP docs, checklist, basic reports, 30-day retention. |
| **Growth** | ৳2,999 / mo | 50 detailed analyses/mo, 25 SOP docs, policy rewrites, crawler, 365-day retention. |
| **Professional** | ৳7,999 / mo | 200 detailed analyses/mo, 100 SOP docs, advanced scoring, 1,095-day retention, priority support. |

Entitlements are enforced **server-side fail-closed** via `require_capability()`. Metered usage uses transactional `reserve() → commit() / release()` idempotency keys returning `HTTP 429` upon quota exhaustion.

### Security & Compliance Controls

- **Strict TLS & SSRF Protection:** Outbound government fetches validate host/IP against private ranges (`validate_url_ssrf()`) and enforce full certificate verification.
- **Path Traversal Guard:** `GET /api/monitoring/acquired-documents/{{doc_id}}/file` resolves paths and verifies they remain strictly inside `storage_dir/gov_documents/`.
- **CSRF & Session Hardening:** Origin-validation middleware, HTTP-only session cookies, salted PBKDF2 passwords, optional Supabase JWT verification, and hashed API keys.
- **Workspace IDOR Isolation:** Every read/write enforces `workspace_id` ownership checks (covered by automated tests).
- **Secrets Hygiene:** API keys and gateway tokens live only in gitignored `backend/.env` and are never echoed in logs, API responses, or documentation.

---

## 10. Setup, Operations, CLI, Worker & Testing

### Local Startup Commands (Windows PowerShell)

```powershell
# 1. Backend API (http://127.0.0.1:8000)
cd d:\\Downlods\\lexgovai-main\\lexgovai-main\\backend
.\\.venv\\Scripts\\python.exe -m uvicorn app.main:create_app --factory --port 8000

# 2. Transactional Background Worker (daemon or --once)
cd d:\\Downlods\\lexgovai-main\\lexgovai-main\\backend
.\\.venv\\Scripts\\python.exe -m app.worker

# 3. Frontend Dev Server (http://127.0.0.1:3000) -- use --webpack to prevent Turbopack .next bloat
cd d:\\Downlods\\lexgovai-main\\lexgovai-main\\frontend
npx.cmd next dev --webpack
```

### Environment Variable Reference (`backend/.env.example` — names only)

| Environment Variable(s) | Purpose |
| --- | --- |
| `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_EMBEDDING_MODEL`, `GEMINI_EMBEDDING_DIMENSIONS` | Core Gemini LLM & vector embedding configuration. |
| `CORS_ORIGINS`, `RETRIEVAL_TOP_K`, `REVIEW_THRESHOLD`, `STORAGE_DIR` | API origins, RAG top-k, Critic confidence cutoff (`0.75`), storage path. |
| `SUPABASE_URL`, `SUPABASE_JWT_SECRET`, `SUPABASE_SERVICE_ROLE_KEY` | Optional Supabase authentication integration. |
| `SMS_PROVIDER`, `SSL_SMS_API_TOKEN`, `SSL_SMS_SID`, `SSL_SMS_API_URL`, `SMS_API_*` | Bangladesh SMS gateway (falls back to mock sandbox if unset). |
| `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_TOKEN`, `WHATSAPP_APP_SECRET`, `WHATSAPP_VERIFY_TOKEN` | Meta WhatsApp Business Cloud API credentials. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `FROM_EMAIL` | Email delivery (SMTP / Resend / SES / Brevo). |
| `ENABLE_TELEGRAM_ALERTS`, `TELEGRAM_BOT_TOKEN`, `ENABLE_SLACK_ALERTS`, `SLACK_WEBHOOK_URL`, `VAPID_*` | Optional Telegram, Slack, and Web Push channels. |

### Management CLI (`python -m app.cli`)

```powershell
python -m app.cli create-user <email> <password> [--plan starter] [--name "Name"]
python -m app.cli set-plan <workspace_id_or_email> <free|starter|growth|professional>
python -m app.cli purge-expired
```

### Automated Test Suite Inventory (`backend/tests/` — 18 Modules)

| Test Module | Coverage |
| --- | --- |
| `test_phase14_verified_intelligence.py` | Full 8-step acceptance test on real preserved Labour Act Section 46 HTML (isolated temp DB). |
| `test_real_doc_intelligence.py` | 3 bilingual E2E tests (real NBR `VAT_SRO-148.pdf`, Labour Act Sec 46, SRO-404 EN PDF, portal index). |
| `test_impact_center.py` | 11 regression tests: demo quarantine, cross-source anti-contamination, portal index, citations, SOP mapping. |
| `test_gov_connectors.py` | 9 tests: 7 connectors, PDF extraction, scanned OCR flagging, UTF-16BE, SHA-256 dedupe, TLS errors, isolation. |
| `test_source_monitoring.py` | 15 tests: URL mismatch rejection (Constitution/Palli Unnayan), HTTP/PDF errors, noise filter, retries, dead-letter. |
| `test_legal_integrity.py` | 12 tests: fake SRO, wrong clause, unsupported deadline/penalty, outdated law, redline contradictions. |
| `test_subscriptions.py` & `test_legal_library_models.py` | 16 tests: plan drift, capability matrix, 429 quota, concurrency, IDOR, retention, V1–V13 migrations, FTS5. |
| Additional Suites | `test_alert_center.py`, `test_api.py`, `test_auth_wall.py`, `test_crawler.py`, `test_legal_library_api.py`, `test_legal_library_pipeline.py`, `test_ocr.py`, `test_password_reset.py`, `test_phase2_slices.py`, `test_starter.py`. |

**Latest Verified Run:** Combined Phase 14 + Real Doc + Impact Center + Gov Connectors + Legal Library + Subscriptions suite: **40 passed, 0 failed**. Frontend ESLint on monitoring & review workspace files: **0 errors, 0 warnings**.

---

## 11. Known Limitations & Recommended Roadmap

| Area / Limitation | Current Status & Recommended Next Step |
| --- | --- |
| **Incomplete Gov TLS Chains** | `dife.gov.bd`, `doe.gov.bd`, and `fireservice.gov.bd` fail strict TLS verification (`CERTIFICATE_VERIFY_FAILED`). Keep `verify=True`; ingest only once portals publish complete intermediate CA chains or verified CA bundles are explicitly provisioned. |
| **Human Legal Review Backlog** | All 57 real extracted provisions currently sit in `pending_review` (`verified=0`) by design. Legal reviewers must inspect original preserved files inside `/monitoring/review/[provisionId]` before publishing into **Verified Legal Requirements**. |
| **Bangla OCR & Legacy Font Artifacts** | `pypdf` extracts embedded text layers only; scanned image-only PDFs are flagged `PARTIAL` / `needs_ocr=True`. Legacy Bijoy/ANSI Bangla PDFs (e.g., `VAT_SRO-148.pdf`) can show ligature artifacts and require human review. |
| **Dynamic Portal HTML Tokens** | Sites like `gazettes.dpp.gov.bd` inject dynamic tokens causing raw SHA-256 changes on identical legal content. Substantive-text diffing should suppress token noise. |
| **Periodic vs Real-Time Polling** | Monitoring is scheduled via the worker queue or manual `Sync Now` / `Check Now` triggers — never claim real-time streaming surveillance. |
| **Deep Link Discovery Expansion** | Extend automated discovery for `bdcode.gov.bd` individual enactments and `gazettes.dpp.gov.bd` monthly/daily PDF gazettes. |
| **Headless Browser Automation** | Playwright is currently optional and not installed; JavaScript-heavy portals require either API/HTML endpoints or adding Playwright if permitted. |

---

*Generated programmatically from the verified LexGOV AI repository (Schema V13 / Phase 14). Regenerate with `backend\\.venv\\Scripts\\python.exe backend\\scripts\\generate_project_docs_md.py`.*
"""


def build_readme(endpoints: list[tuple[str, str, str, str]]) -> str:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    grouped: dict[str, list[tuple[str, str, str, str]]] = defaultdict(list)
    for ep in endpoints:
        grouped[ep[2]].append(ep)
    unique_paths = len({ep[1] for ep in endpoints})

    endpoint_blocks: list[str] = []
    for grp in _GROUP_ORDER:
        rows = grouped.get(grp)
        if not rows:
            continue
        open_attr = " open" if grp in ("Public & Health", "Monitoring & Impact", "5-Agent Analysis") else ""
        endpoint_blocks.append(f"<details{open_attr}>")
        endpoint_blocks.append(f"<summary><b>{grp}</b> — {len(rows)} operations</summary>\n")
        endpoint_blocks.append("| Method | Endpoint Path | Purpose / Summary |")
        endpoint_blocks.append("| --- | --- | --- |")
        for m, path, _g, desc in rows:
            endpoint_blocks.append(f"| `{m}` | `{path}` | {_md_escape(desc)} |")
        endpoint_blocks.append("\n</details>\n")

    for grp, rows in grouped.items():
        if grp in _GROUP_ORDER:
            continue
        endpoint_blocks.append("<details>")
        endpoint_blocks.append(f"<summary><b>{grp}</b> — {len(rows)} operations</summary>\n")
        endpoint_blocks.append("| Method | Endpoint Path | Purpose / Summary |")
        endpoint_blocks.append("| --- | --- | --- |")
        for m, path, _g, desc in rows:
            endpoint_blocks.append(f"| `{m}` | `{path}` | {_md_escape(desc)} |")
        endpoint_blocks.append("\n</details>\n")

    endpoints_html = "\n".join(endpoint_blocks).rstrip()

    return f"""# LexGOV AI

**Bangladesh Regulatory Intelligence, Official Government Data Acquisition, Legal Verification Workflow & SME SOP Compliance Management Platform**

![Schema](https://img.shields.io/badge/Database-SQLite%20Schema%20V13-0D6E6E)
![Phase](https://img.shields.io/badge/Release-Phase%2014%20Complete-0D6E6E)
![Backend](https://img.shields.io/badge/Backend-Python%203.14%20%7C%20FastAPI%200.168-0F172A)
![Frontend](https://img.shields.io/badge/Frontend-Next.js%2016%20%7C%20React%2019-0F172A)
![Endpoints](https://img.shields.io/badge/REST%20API-{len(endpoints)}%20Endpoints%20%28{unique_paths}%20Paths%29-0D6E6E)
![Tests](https://img.shields.io/badge/Tests-40%2F40%20Passing%20%28Core%20Suite%29-0D6E6E)

> **Full Documentation:** [Markdown Manual (`docs/LexGOV_AI_Full_Project_Documentation.md`)](docs/LexGOV_AI_Full_Project_Documentation.md) · [PDF Manual (`docs/LexGOV_AI_Full_Project_Documentation.pdf`)](docs/LexGOV_AI_Full_Project_Documentation.pdf) · [Architecture ADR](docs/adr/0001-subscriptions-and-entitlements.md)

---

## Overview

**LexGOV AI** helps Bangladeshi manufacturing and commercial SMEs turn official government regulations (statutes, SROs, notifications, and gazettes) into traceable, evidence-backed Standard Operating Procedure (SOP) compliance actions.

### Core Integrity Principles

- **Zero Fabricated Legal Claims:** Never invents laws, SROs, sections, deadlines, penalties, or entitlements. Unverified requirements display: *"Legal requirement not yet verified — professional review required."*
- **Strict Demo Quarantine:** Seeded illustrative records carry `is_sample=1`, live strictly inside the **Demo / Test Data** tab, and never produce real compliance orders or confirmed gaps.
- **Mandatory 3-Check Human Review Gate:** Automated fetches and extractions never self-approve law. Moving a provision to `VERIFIED` requires confirming `document_identity_verified`, `provision_number_verified`, and `extraction_confirmed` (`HTTP 400` otherwise).
- **Missing Upload ≠ Legal Violation:** Absent SOPs are labeled `EVIDENCE REQUIRED` / `INFORMATION REQUIRED`, never confirmed statutory violations.
- **Four Separate Status Dimensions:** `SOURCE_FETCH_STATUS`, `DOCUMENT_AUTHENTICITY_STATUS`, `LEGAL_STATUS`, and `CHANGE_STATUS` are always tracked independently.

---

## System Architecture

```mermaid
flowchart TD
    FE["Frontend — Next.js 16 + React 19 + Tailwind CSS (Port 3000)<br/>Public Browse (/, /pricing) | 6-Tab /monitoring | Legal Review Workspace | Legal Library | Alert Center"]
    API["FastAPI Backend (Port 8000)<br/>Auth, RBAC, Quotas, CSRF, SSE<br/>5-Agent RAG Pipeline & Verification<br/>Monitoring, Provision Review & File API"]
    WK["Background Worker (app.worker)<br/>Transactional SQLite Job Queue<br/>Fault-Isolated Gov Connector Syncs<br/>Outbox, Deadlines & Alert Escalation"]
    DB[("SQLite Schema V13<br/>compliance.db<br/>FTS5 Legal Library & Audit Logs")]
    VEC["Vector + File Archive<br/>ChromaDB SOP Chunks<br/>gov_documents/ SHA-256 Originals"]
    EXT["External Sources & AI<br/>7 BD Gov Portals (Strict TLS)<br/>Google Gemini LLM / Embeddings<br/>SMS / WhatsApp / SMTP (mock-safe)"]

    FE -->|"/api/* & /l/* proxy"| API
    API <--> WK
    API --> DB
    API --> VEC
    API --> EXT
    WK --> DB
    WK --> VEC
    WK --> EXT
```

### Tech Stack

| Layer | Technologies |
| --- | --- |
| **Backend** | Python `3.14.2`, FastAPI `0.168.4`, Uvicorn `0.58.0`, SQLite (Schema V13 + FTS5), Transactional Worker |
| **AI & RAG** | `google-genai 3.12.0` (`gemini-embedding-001` with 429 retry backoff), ChromaDB `1.5.9`, RapidFuzz `4.0.1` |
| **Documents & OCR** | `pypdf 7.4.2`, `pypdfium2 5.16.0`, `Pillow 13.0.0`, ReportLab `5.2.0`, UTF-16BE BOM HTML parser |
| **Frontend** | Next.js `16.2.12`, React `19.2.8`, TypeScript `5`, Tailwind CSS `3.4.4`, `lucide-react 1.16.0` |
| **Security & Auth** | PBKDF2 passwords, HTTP-only sessions, optional Supabase JWT (`PyJWT 2.15.1`), strict TLS, SSRF guard, CSRF origin middleware |

---

## Core Modules

### 1. Real Bangladesh Government Data Acquisition (7 Connectors)

All outbound fetches in `backend/app/gov_connectors.py` enforce `validate_url_ssrf()`, strict TLS (`ssl.create_default_context()` — never `verify=False`), `robots.txt` checks, polite rate limits, a 20 MB cap, and immutable SHA-256 archiving (`backend/storage/gov_documents/`).

| Connector ID | Official Portal | Access Method | Connection / TLS Status | Notes |
| --- | --- | --- | --- | --- |
| `bdlaws` | https://bdlaws.minlaw.gov.bd/ | HTML (UTF-16BE BOM) | `CONNECTED` (`VALID`, 200) | Labour Act 2006 (`act-952`) & Companies Act 1994 (`act-788`) sections |
| `nbr` | https://nbr.gov.bd/ | HTML + PDF | `CONNECTED` (`VALID`, 200) | `VAT_SRO-147/148.pdf` & 287-page *Income Tax Act, 2023* (`S.R.O No-404-Law/2025`) |
| `gazettes_dpp` | https://gazettes.dpp.gov.bd/ | HTML discovery | `CONNECTED` (`VALID`, 200) | Extraordinary Gazette index pages archived & versioned |
| `bdcode` | https://bdcode.gov.bd/ | HTML parsing | `CONNECTED` (`VALID`, 200) | Reachable; homepage has no direct PDF links yet |
| `dife` | https://dife.gov.bd/ | HTML + PDF | `TLS_ERROR` (`CERT VERIFY FAILED`) | Incomplete intermediate CA chain on portal |
| `doe` | https://doe.gov.bd/ | HTML + PDF | `TLS_ERROR` (`CERT VERIFY FAILED`) | Incomplete intermediate CA chain on portal |
| `fireservice` | https://fireservice.gov.bd/ | HTML + PDF | `TLS_ERROR` (`CERT VERIFY FAILED`) | Incomplete intermediate CA chain on portal |

**Verified Live Baseline (`compliance.db` — Schema V13):** `17` acquired documents (`15` individual + `2` portal index) · `57` extracted provisions (`bn=2`, `bn+en=9`, `en=46`) · `57` pending human review (`0` auto-verified) · `3` quarantined demo regulations (`is_sample=1`) · `8` Legal Library laws (`63` FTS5 sections).

### 2. Phase 14 Verified Legal Intelligence

```mermaid
flowchart LR
    S1["1. Official Document"] --> S2["2. Verified Provision"]
    S2 --> S3["3. Legal Obligation"]
    S3 --> S4["4. Company Applicability"]
    S4 --> S5["5. Company SOP"]
    S5 --> S6["6. SOP Section"]
    S6 --> S7["7. Control"]
    S7 --> S8["8. Required Evidence"]
    S8 --> S9["9. Compliance Finding"]
    S9 --> S10["10. Corrective Action (CA)"]
```

- **Side-by-Side Legal Review Workspace** (`/monitoring/review/[provisionId]`): embedded original PDF/HTML viewer + verbatim/corrected text + section/subsection/clause editor + amendment/in-force controls + mandatory 3-check gate + full reviewer/audit history.
- **Amendment Intelligence:** tracks `amendment_status`, `in_force_status`, `superseded_by_provision_id`, `effective_date`, `applicable_from_date`, `applicable_until_date` (`as_of_date` evaluation — never assumes latest download equals current law).
- **Company Applicability Engine:** evaluates 10 real `company_profiles` fields (`manufacturing_activities`, `factory_location`, `factory_category`, `employee_count`, `female_employee_count`, `products_and_processes`, `tin_number`, `bin_number`, `env_license_status`, `operational_licenses`) into `APPLICABLE`, `POTENTIALLY APPLICABLE`, `NOT APPLICABLE — REASON DOCUMENTED`, or `LEGAL VERIFICATION REQUIRED`.
- **Bilingual SOP Mapping & Evidence Assessment:** cross-lingual Bangla ↔ English concept clusters map statutory sections to SME SOP chapters with 5 evidence statuses (`CONTROL VERIFIED`, `EVIDENCE REQUIRED`, `POTENTIAL GAP`, `CONFIRMED GAP — EVIDENCE SUPPORTS THE FINDING`, `LEGAL REVIEW REQUIRED`).
- **Persistent Corrective Actions:** tracked in `verified_corrective_actions` (`OPEN → IN_PROGRESS → PENDING_CLOSURE_REVIEW → CLOSED`) with reviewer and closure history.

### 3. 5-Agent RAG Compliance Benchmarking Pipeline

| # | Agent | Role |
| --- | --- | --- |
| **01** | **Watcher** | Cryptographic SHA-256 + line diff of regulation versions; extracts testable obligations via Gemini. |
| **02** | **Retriever** | Batched `gemini-embedding-001` embeddings + ChromaDB top-k vector retrieval over uploaded SOPs. |
| **03** | **Impact Analyzer** | Structured JSON gap/conflict/outdated-reference scoring (`0–100`) and urgency classification. |
| **04** | **Action Plan / Redliner** | Drafts audit-ready replacement SOP clauses with semantic contradiction validation. |
| **05** | **Critic / Verifier** | **Deterministic (no LLM).** RapidFuzz verifies quoted spans, outputs multi-dimensional confidence breakdown, and flags items below `0.75` for human review. |

### 4. Database Evolution (`SQLite Schema V1 → V13`)

| Version | Milestone | Key Tables / Additions |
| --- | --- | --- |
| **V1** | Core MVP | `company_profiles`, `documents`, `action_plans`, `watcher_results` |
| **V2** | Multi-Tenant SaaS | `users`, `workspaces`, `memberships`, `sessions`, `subscriptions`, `usage_counters`, `usage_events`, `checklist_items` |
| **V3** | Monitoring & Ops | `regulations`, `regulation_versions`, `regulation_sources`, `regulatory_changes`, `news_items`, `notifications`, `outbox`, `jobs`, `deadlines`, `assistant_*`, `invites`, `api_keys`, `support_tickets` |
| **V4** | Auth & OCR | `users.supabase_user_id`; `documents.extraction_method`, `ocr_confidence`, `ocr_notes` |
| **V5** | BD Legal Library | `law_sources`, `laws`, `law_versions`, `law_sections`, `law_sections_fts` (FTS5), `law_watchlist`, `law_review_queue` |
| **V6–V7** | Alert Center | `alert_events`, `alerts`, `alert_deliveries`, `alert_preferences`, `compliance_owners`, `user_channels`, `workspace_alert_settings`, `sms_otps`, `short_links` |
| **V8** | Account Recovery | `password_reset_tokens` |
| **V9** | Legal Integrity | `legal_sources`, append-only `legal_audit_logs` |
| **V10** | Source Monitoring | 19 additive columns on `regulation_sources` for 4-status separation & corrected official URLs |
| **V11** | Gov Acquisition | `gov_connectors`, `acquired_documents`, `acquired_document_versions`, `acquired_document_pages`, `connector_fetch_logs` |
| **V12** | Provisions & Review | `extracted_provisions`, `provision_review_logs`, `acquired_documents.document_kind` |
| **V13** | Phase 14 Intelligence | `compliance_evidence_records`, `verified_corrective_actions`, amendment columns, 10 nullable `company_profiles` applicability fields |

---

## Complete REST API Endpoints ({len(endpoints)} Operations · {unique_paths} Unique Paths)

Extracted directly from `create_app().openapi()['paths']` (served on `http://127.0.0.1:8000` and proxied via Next.js in local dev). Click any group below to expand all endpoints:

{endpoints_html}

---

## Frontend Routes (Next.js 16 App Router)

**Access Model:** Public Browse (`/` and `/pricing`) + Login-to-Use (protected routes redirect via `src/proxy.ts` to `/login?next=...`).

| Route(s) | Access | Purpose |
| --- | --- | --- |
| `/` | Public Browse | Home overview / landing workspace with floating pill Navbar & Footer |
| `/pricing` | Public Browse | 4-tier pricing cards & 23-capability comparison matrix |
| `/login`, `/signup` | Public | Split-screen authentication pages |
| `/upload` | Protected | SOP ingestion wizard (PDF/TXT), company profile reuse, Start Fresh mode |
| `/analysis` | Protected | Live SSE execution stream for the 5-Agent RAG pipeline |
| `/action-plan/[id]` | Protected | Compliance Audit Report, LCS redline viewer, confidence breakdown, export |
| `/regulations` | Protected | Regulation watcher, version diffs & amendment tracking |
| `/monitoring` | Protected | 6-tab Impact Center (`Acquired Documents`, `Extracted Legal Provisions`, `Pending Legal Verification`, `Verified Legal Requirements`, `Official Sources`, `Demo / Test Data`) |
| `/monitoring/[sourceId]` | Protected | 15-section Regulatory Intelligence & Compliance Impact dossier |
| `/monitoring/review/[provisionId]` | Protected | Side-by-side Legal Review Workspace (original file iframe + 3-check gate + 10-step chain) |
| `/laws`, `/laws/[id]`, `/laws/[id]/diff`, `/laws/coverage` | Protected | Bangladesh Legal Library FTS5 search, statute reader, diffs & coverage |
| `/assistant`, `/news`, `/notifications`, `/alerts` | Protected | AI Assistant, regulatory news feed, notifications & multi-channel Alert Center |
| `/account`, `/team`, `/support` | Protected | Workspace plan, usage meters, member invites & support tickets |
| `/settings/alert-routing`, `/settings/api-keys`, `/settings/notifications` | Protected | Channel routing, quiet hours, API keys & notification preferences |
| `/admin`, `/admin/laws` | Admin | Platform user management & law ingestion/review console |

---

## Subscription Plans & Security

| Plan | Monthly Price | Quotas & Retention |
| --- | --- | --- |
| **Free** | ৳0 / mo | Start Fresh questionnaire, news feed, general guidance; immediate history only |
| **Starter** | ৳999 / mo | 10 analyses/mo, 5 SOP docs, checklist, basic reports, 30-day retention |
| **Growth** | ৳2,999 / mo | 50 analyses/mo, 25 SOP docs, policy rewrites, crawler, 365-day retention |
| **Professional** | ৳7,999 / mo | 200 analyses/mo, 100 SOP docs, advanced scoring, 1,095-day retention, priority support |

Server-side fail-closed capability checks (`require_capability()`), transactional quota metering (`reserve → commit / release`, returning `HTTP 429`), workspace IDOR isolation, CSRF origin middleware, strict TLS, SSRF guard, and path-traversal guard on `/api/monitoring/acquired-documents/{{doc_id}}/file`.

---

## Quickstart (Windows PowerShell)

```powershell
# 1. Backend API (http://127.0.0.1:8000)
cd backend
Copy-Item .env.example .env   # Add your GEMINI_API_KEY
.\\.venv\\Scripts\\python.exe -m uvicorn app.main:create_app --factory --port 8000

# 2. Background Worker (daemon or --once)
cd backend
.\\.venv\\Scripts\\python.exe -m app.worker

# 3. Frontend Dev Server (http://127.0.0.1:3000)
cd frontend
npm install
npx.cmd next dev --webpack
```

> **Note:** On local dev, use `npx.cmd next dev --webpack` to avoid Turbopack `.next` cache bloat.

### Environment Variables (`backend/.env.example`)

- **Core AI & Storage:** `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_EMBEDDING_MODEL`, `GEMINI_EMBEDDING_DIMENSIONS`, `CORS_ORIGINS`, `RETRIEVAL_TOP_K`, `REVIEW_THRESHOLD`, `STORAGE_DIR`
- **Optional Supabase Auth:** `SUPABASE_URL`, `SUPABASE_JWT_SECRET`, `SUPABASE_SERVICE_ROLE_KEY`
- **Alert Center Gateways (mock-safe if unset):** `SMS_PROVIDER`, `SSL_SMS_*`, `SMS_API_*`, `WHATSAPP_*`, `SMTP_*`, `FROM_EMAIL`, `ENABLE_TELEGRAM_ALERTS`, `TELEGRAM_BOT_TOKEN`, `ENABLE_SLACK_ALERTS`, `SLACK_WEBHOOK_URL`, `VAPID_*`

### Management CLI & Tests

```powershell
cd backend
# Admin CLI
.\\.venv\\Scripts\\python.exe -m app.cli create-user founder@sme.com.bd StrongPass123 --plan starter --name "Name"
.\\.venv\\Scripts\\python.exe -m app.cli set-plan founder@sme.com.bd growth
.\\.venv\\Scripts\\python.exe -m app.cli purge-expired

# Offline + Real-Document E2E Tests (18 modules in backend/tests/)
.\\.venv\\Scripts\\python.exe -m pytest tests/test_phase14_verified_intelligence.py tests/test_real_doc_intelligence.py tests/test_impact_center.py tests/test_gov_connectors.py tests/test_legal_library_models.py tests/test_subscriptions.py -v
```

Latest verified run: **40 passed, 0 failed** · Monitoring & Review Workspace ESLint: **0 errors, 0 warnings**.

---

## Known Limitations

- `dife.gov.bd`, `doe.gov.bd`, and `fireservice.gov.bd` currently fail strict TLS validation (`CERTIFICATE_VERIFY_FAILED`); SSL verification is never bypassed.
- All `57` real extracted provisions start in `pending_review` (`verified=0`) pending human legal verification in `/monitoring/review/[provisionId]`.
- `pypdf` extracts embedded text layers only; scanned PDFs are flagged `PARTIAL / needs_ocr=True`, and legacy Bijoy/ANSI Bangla PDFs may show ligature artifacts requiring human confirmation.
- Monitoring is periodic/manual (worker queue or `Sync Now` / `Check Now`), not real-time streaming.

---

*Last updated: {today} (Schema V13 / Phase 14). Regenerate docs with `backend\\.venv\\Scripts\\python.exe backend\\scripts\\generate_project_docs_md.py --readme`.*
"""


def main() -> None:
    endpoints = collect_all_endpoints()
    if "--readme" in sys.argv:
        readme_path = PROJECT_ROOT / "README.md"
        md = build_readme(endpoints)
        readme_path.write_text(md, encoding="utf-8")
        print(f"Generated: {readme_path} ({readme_path.stat().st_size} bytes, {len(md.splitlines())} lines, {len(endpoints)} endpoints)")
        return
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    md = build_markdown(endpoints)
    OUTPUT_PATH.write_text(md, encoding="utf-8")
    print(f"Generated: {OUTPUT_PATH} ({OUTPUT_PATH.stat().st_size} bytes, {len(md.splitlines())} lines, {len(endpoints)} endpoints)")


if __name__ == "__main__":
    main()
