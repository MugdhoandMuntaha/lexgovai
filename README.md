# LexGOV AI

**Bangladesh Regulatory Intelligence, Official Government Data Acquisition, Legal Verification Workflow & SME SOP Compliance Management Platform**

![Schema](https://img.shields.io/badge/Database-SQLite%20Schema%20V13-0D6E6E)
![Phase](https://img.shields.io/badge/Release-Phase%2014%20Complete-0D6E6E)
![Backend](https://img.shields.io/badge/Backend-Python%203.14%20%7C%20FastAPI%200.168-0F172A)
![Frontend](https://img.shields.io/badge/Frontend-Next.js%2016%20%7C%20React%2019-0F172A)
![Endpoints](https://img.shields.io/badge/REST%20API-157%20Endpoints%20%28138%20Paths%29-0D6E6E)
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

## Complete REST API Endpoints (157 Operations · 138 Unique Paths)

Extracted directly from `create_app().openapi()['paths']` (served on `http://127.0.0.1:8000` and proxied via Next.js in local dev). Click any group below to expand all endpoints:

<details open>
<summary><b>Public & Health</b> — 2 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `GET` | `/api/health` | Health |
| `GET` | `/api/plans` | Single source of truth for plans, pricing, capabilities and limits. |

</details>

<details>
<summary><b>Auth & Sessions</b> — 7 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `POST` | `/api/auth/change-password` | Change Password |
| `POST` | `/api/auth/forgot-password` | Forgot Password |
| `POST` | `/api/auth/login` | Login |
| `POST` | `/api/auth/logout` | Logout |
| `GET` | `/api/auth/password-reset/verify` | Verify Password Reset |
| `POST` | `/api/auth/reset-password` | Reset Password |
| `POST` | `/api/auth/signup` | Signup |

</details>

<details>
<summary><b>Workspace & Account</b> — 2 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `GET` | `/api/me` | Get Me |
| `GET` | `/api/usage` | Get Usage |

</details>

<details>
<summary><b>Subscriptions & Billing</b> — 2 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `POST` | `/api/billing/checkout` | Create Checkout |
| `POST` | `/api/billing/webhook` | Billing Webhook |

</details>

<details>
<summary><b>Companies & SOP Docs</b> — 10 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `GET` | `/api/checklist` | Get Checklist |
| `PATCH` | `/api/checklist/{item_id}` | Update Checklist Item |
| `POST` | `/api/company-profile` | Create Company Profile |
| `GET` | `/api/company-profiles` | List Company Profiles |
| `POST` | `/api/documents/sample` | Upload Sample Document |
| `POST` | `/api/documents/upload` | Upload Document |
| `GET` | `/api/documents/{document_id}/pdf` | Generates and downloads a formatted, formal PDF for any stored SOP document. |
| `POST` | `/api/starter-guide` | Starter Guide |
| `POST` | `/api/starter-guide/sop` | Starter Sop |
| `POST` | `/api/starter-guide/sop/pdf` | Generates and downloads a clean, highly formatted, formal PDF for the Starter SOP. |

</details>

<details open>
<summary><b>5-Agent Analysis</b> — 5 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `GET` | `/api/action-plans/{plan_id}` | Get Action Plan |
| `GET` | `/api/action-plans/{plan_id}/report` | Download Report |
| `GET` | `/api/analyses/{plan_id}` | Get Action Plan |
| `POST` | `/api/analyze` | Analyze |
| `POST` | `/api/analyze/stream` | Analyze Stream |

</details>

<details>
<summary><b>Regulations</b> — 5 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `GET` | `/api/regulations` | List all statutory regulations in the catalog with metadata and version counts. |
| `GET` | `/api/regulations/current` | Regulation texts, diff and hash - authenticated endpoint. |
| `POST` | `/api/regulations/detect-change` | Detect Regulation Change |
| `GET` | `/api/regulations/{regulation_id}` | Get detail for a specific regulation including diff and version texts. |
| `POST` | `/api/regulations/{regulation_id}/detect-change` | Runs Agent 1 Watcher for a specific regulation ID. |

</details>

<details open>
<summary><b>Monitoring & Impact</b> — 25 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `GET` | `/api/monitoring/acquired-documents` | Lists preserved real official documents with SHA-256 hash, extraction status, and all 8 separated stages. |
| `GET` | `/api/monitoring/acquired-documents/{doc_id}` | Returns an acquired official document with immutable version history, pages, and extracted provisions. |
| `POST` | `/api/monitoring/acquired-documents/{doc_id}/extract` | Extracts structural legal provisions (verbatim Bangla/English) from a preserved acquired document. |
| `GET` | `/api/monitoring/acquired-documents/{doc_id}/file` | Safely serves the preserved original government PDF/HTML file for human side-by-side verification. |
| `GET` | `/api/monitoring/company-applicability` | Returns workspace company profiles with rich Phase 14 applicability fields. |
| `PUT` | `/api/monitoring/company-applicability/{company_id}` | Updates real company applicability facts (headcount, factory, licenses, TIN/BIN). |
| `GET` | `/api/monitoring/connectors` | Lists all 7 official Bangladesh government source connectors with real connection, |
| `POST` | `/api/monitoring/connectors/{connector_id}/sync` | Enqueues a fault-isolated background acquisition sync for an official Bangladesh government portal. |
| `GET` | `/api/monitoring/corrective-actions` | Lists persistent corrective actions created from human-verified legal provisions. |
| `PATCH` | `/api/monitoring/corrective-actions/{action_id}` | Updates corrective action status, evidence status, deadline, and appends reviewer closure history. |
| `GET` | `/api/monitoring/intelligence` | Returns 7-question Regulatory Intelligence & Compliance Impact summaries for all monitored sources. |
| `GET` | `/api/monitoring/intelligence/{source_id}` | Returns the full 15-section Regulatory Intelligence & Compliance Impact dossier. |
| `POST` | `/api/monitoring/intelligence/{source_id}/review` | Logs a human review decision or false-positive challenge into the append-only audit trail. |
| `GET` | `/api/monitoring/provisions` | Lists extracted legal provisions with honest verification counts and filters. |
| `GET` | `/api/monitoring/provisions/{provision_id}` | Returns full verbatim provision text, parent document provenance, review logs, and Impact Center output. |
| `PATCH` | `/api/monitoring/provisions/{provision_id}/amendment` | Updates amendment, in-force, supersession, and effective-date intelligence with full audit trail. |
| `POST` | `/api/monitoring/provisions/{provision_id}/evidence` | Records human-assessed evidence status for a finding tied to a verified provision. |
| `POST` | `/api/monitoring/provisions/{provision_id}/review` | Records a human legal review decision. Enforces identity, provision number, and extraction checks for VERIF... |
| `GET` | `/api/monitoring/sources` | Get Monitoring Sources |
| `POST` | `/api/monitoring/sources/{source_id}/crawl` | Trigger Source Crawl |
| `GET` | `/api/monitoring/status` | Returns accurate live monitoring metrics and job queue stats (never counts queued jobs as completed polls). |
| `GET` | `/api/monitoring/subscriptions` | Get Monitoring Subscriptions |
| `POST` | `/api/monitoring/subscriptions` | Create Monitoring Subscription |
| `DELETE` | `/api/monitoring/subscriptions/{regulation_id}` | Delete Monitoring Subscription |
| `GET` | `/api/monitoring/verified-intelligence` | Returns Phase 14 Impact Center intelligence strictly from human-VERIFIED real provisions (zero demo data!). |

</details>

<details>
<summary><b>Legal Library</b> — 14 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `GET` | `/api/laws` | List Legal Library Laws |
| `POST` | `/api/laws/ask` | Ask Law |
| `GET` | `/api/laws/coverage` | Get Legal Library Coverage |
| `GET` | `/api/laws/recommended` | Get Recommended Laws |
| `GET` | `/api/laws/search` | Search Legal Library |
| `GET` | `/api/laws/watchlist` | Get Law Watchlist |
| `GET` | `/api/laws/{law_id}` | Get Law Details |
| `POST` | `/api/laws/{law_id}/analyze` | Analyze Law Against Sop |
| `GET` | `/api/laws/{law_id}/diff` | Get Law Version Diff |
| `GET` | `/api/laws/{law_id}/sections` | Get Law Sections |
| `GET` | `/api/laws/{law_id}/sections/{section_id}` | Get Law Section By Id |
| `GET` | `/api/laws/{law_id}/versions` | Get Law Versions |
| `POST` | `/api/laws/{law_id}/watch` | Watch Law |
| `DELETE` | `/api/laws/{law_id}/watch` | Unwatch Law |

</details>

<details>
<summary><b>News & Notifications</b> — 4 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `GET` | `/api/news` | Get News |
| `GET` | `/api/notifications` | Get Notifications |
| `POST` | `/api/notifications/mark-all-read` | Mark All Notifications Read |
| `PATCH` | `/api/notifications/{notification_id}/read` | Mark Notification Read |

</details>

<details>
<summary><b>Alert Center</b> — 19 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `GET` | `/api/alerts` | Lists alerts for the current workspace. Viewers only see their own alerts. |
| `GET` | `/api/alerts/channels` | Returns the user's configured notification addresses with privacy masking. |
| `POST` | `/api/alerts/channels/otp/request` | Generates and dispatches a 6-digit verification code via the configured SMS adapter. |
| `POST` | `/api/alerts/channels/otp/verify` | Verifies the submitted SMS OTP code and activates the SMS channel. |
| `POST` | `/api/alerts/channels/whatsapp/opt-in` | Records explicit opt-in for WhatsApp business compliance notifications. |
| `POST` | `/api/alerts/channels/{channel}/opt-out` | Provides one-click opt-out for any non-essential communication channel. |
| `POST` | `/api/alerts/channels/{channel}/re-opt-in` | Re-enables an opted-out communication channel. |
| `GET` | `/api/alerts/compliance-owners` | List Compliance Owners |
| `PUT` | `/api/alerts/compliance-owners` | Set Compliance Owner |
| `DELETE` | `/api/alerts/compliance-owners/{domain_tag}` | Delete Compliance Owner |
| `GET` | `/api/alerts/preferences` | Returns the user's event-type x channel preference toggles. |
| `PUT` | `/api/alerts/preferences` | Batch saves the user's notification preference matrix. |
| `POST` | `/api/alerts/sms/preview-segments` | Computes live GSM-7 vs Unicode (Bangla) character count, segments, and cost estimate. |
| `GET` | `/api/alerts/stats` | Get Delivery Stats |
| `POST` | `/api/alerts/test-send` | Test Send Alert |
| `GET` | `/api/alerts/workspace-settings` | Get Workspace Alert Settings |
| `PUT` | `/api/alerts/workspace-settings` | Update Workspace Alert Settings |
| `POST` | `/api/alerts/{alert_id}/ack` | Acknowledges a high/critical compliance alert. |
| `GET` | `/api/alerts/{alert_id}/deliveries` | Gets full delivery attempt audit logs for an alert. |

</details>

<details>
<summary><b>Team & Collaboration</b> — 13 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `POST` | `/api/assistant/ask` | Assistant Ask |
| `GET` | `/api/assistant/threads` | Get Assistant Threads |
| `DELETE` | `/api/assistant/threads/{thread_id}` | Delete Assistant Thread |
| `GET` | `/api/assistant/threads/{thread_id}/messages` | Get Assistant Thread Messages |
| `GET` | `/api/comments` | Get Comments |
| `POST` | `/api/comments` | Create Comment |
| `GET` | `/api/team/invites` | List Team Invites |
| `POST` | `/api/team/invites` | Create Team Invite |
| `POST` | `/api/team/invites/accept` | Accept Team Invite |
| `DELETE` | `/api/team/invites/{invite_id}` | Revoke Team Invite |
| `GET` | `/api/team/members` | List Team Members |
| `PATCH` | `/api/team/members/{target_user_id}` | Update Team Member Role |
| `DELETE` | `/api/team/members/{target_user_id}` | Remove Team Member |

</details>

<details>
<summary><b>Support & API Keys</b> — 6 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `GET` | `/api/deadlines` | Get Deadlines |
| `POST` | `/api/deadlines` | Create Deadline |
| `PATCH` | `/api/deadlines/{deadline_id}` | Update Deadline |
| `DELETE` | `/api/deadlines/{deadline_id}` | Delete Deadline |
| `GET` | `/api/support/tickets` | List Support Tickets Endpoint |
| `POST` | `/api/support/tickets` | Create Support Ticket Endpoint |

</details>

<details>
<summary><b>Public API v1</b> — 4 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `GET` | `/api/v1/alerts` | Get V1 Alerts |
| `GET` | `/api/v1/checklist` | Get V1 Checklist |
| `GET` | `/api/v1/findings` | Get V1 Findings |
| `GET` | `/api/v1/reports` | Get V1 Reports |

</details>

<details>
<summary><b>Admin</b> — 25 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `POST` | `/api/admin/laws/ingest/run` | Admin Trigger Law Ingest Run |
| `GET` | `/api/admin/laws/review-queue` | Admin List Law Review Queue |
| `GET` | `/api/admin/laws/sources` | Admin List Law Sources |
| `POST` | `/api/admin/laws/sources` | Admin Create Law Source |
| `PATCH` | `/api/admin/laws/sources/{source_id}` | Admin Update Law Source |
| `POST` | `/api/admin/laws/upload` | Admin Upload Law Document |
| `PATCH` | `/api/admin/laws/{law_id}` | Admin Edit Law Metadata |
| `POST` | `/api/admin/laws/{law_id}/approve` | Admin Approve Law |
| `POST` | `/api/admin/laws/{law_id}/reject` | Admin Reject Law |
| `POST` | `/api/admin/news` | Admin Create News |
| `GET` | `/api/admin/queue` | Get Admin Queue |
| `GET` | `/api/admin/regulations/pending` | Get Pending Regulations |
| `POST` | `/api/admin/regulations/versions/{version_id}/publish` | Admin Publish Version |
| `POST` | `/api/admin/regulations/versions/{version_id}/reject` | Admin Reject Version |
| `GET` | `/api/admin/sources` | Admin List Sources |
| `POST` | `/api/admin/sources` | Admin Create Source |
| `POST` | `/api/admin/sources/{source_id}/crawl` | Admin Trigger Source Crawl |
| `POST` | `/api/admin/sources/{source_id}/poll` | Admin Trigger Source Poll |
| `GET` | `/api/admin/support/tickets` | Admin List Tickets |
| `PATCH` | `/api/admin/support/tickets/{ticket_id}` | Admin Update Ticket |
| `GET` | `/api/admin/users` | Admin List Users |
| `POST` | `/api/admin/users` | Admin Create User |
| `PATCH` | `/api/admin/users/{user_id}` | Admin Update User |
| `DELETE` | `/api/admin/users/{user_id}` | Admin Delete User |
| `POST` | `/api/admin/users/{user_id}/reset-password` | Admin Reset User Password |

</details>

<details>
<summary><b>Webhooks & Links</b> — 7 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `POST` | `/api/webhooks/alerts/sms` | Receives Delivery Reports (DLR) from Bangladesh SMS Gateways (e.g. SSL Wireless). |
| `GET` | `/api/webhooks/alerts/whatsapp` | Meta WhatsApp Cloud API webhook challenge verification. |
| `POST` | `/api/webhooks/alerts/whatsapp` | Receives WhatsApp message status webhooks (sent, delivered, read, failed). |
| `GET` | `/l/{code}` | Resolves signed, expiring short link codes and redirects to the application target. |
| `POST` | `/webhooks/alerts/sms` | Receives Delivery Reports (DLR) from Bangladesh SMS Gateways (e.g. SSL Wireless). |
| `GET` | `/webhooks/alerts/whatsapp` | Meta WhatsApp Cloud API webhook challenge verification. |
| `POST` | `/webhooks/alerts/whatsapp` | Receives WhatsApp message status webhooks (sent, delivered, read, failed). |

</details>

<details>
<summary><b>Other</b> — 7 operations</summary>

| Method | Endpoint Path | Purpose / Summary |
| --- | --- | --- |
| `GET` | `/api/finding-reviews` | Get Finding Reviews |
| `POST` | `/api/finding-reviews` | Submit Finding Review |
| `GET` | `/api/settings/api-keys` | List Settings Api Keys |
| `POST` | `/api/settings/api-keys` | Create Settings Api Key |
| `DELETE` | `/api/settings/api-keys/{key_id}` | Revoke Settings Api Key |
| `POST` | `/api/subscription/cancel` | Cancel Subscription |
| `POST` | `/api/subscription/change` | Change Subscription |

</details>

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

Server-side fail-closed capability checks (`require_capability()`), transactional quota metering (`reserve → commit / release`, returning `HTTP 429`), workspace IDOR isolation, CSRF origin middleware, strict TLS, SSRF guard, and path-traversal guard on `/api/monitoring/acquired-documents/{doc_id}/file`.

---

## Quickstart (Windows PowerShell)

```powershell
# 1. Backend API (http://127.0.0.1:8000)
cd backend
Copy-Item .env.example .env   # Add your GEMINI_API_KEY
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --port 8000

# 2. Background Worker (daemon or --once)
cd backend
.\.venv\Scripts\python.exe -m app.worker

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
.\.venv\Scripts\python.exe -m app.cli create-user founder@sme.com.bd StrongPass123 --plan starter --name "Name"
.\.venv\Scripts\python.exe -m app.cli set-plan founder@sme.com.bd growth
.\.venv\Scripts\python.exe -m app.cli purge-expired

# Offline + Real-Document E2E Tests (18 modules in backend/tests/)
.\.venv\Scripts\python.exe -m pytest tests/test_phase14_verified_intelligence.py tests/test_real_doc_intelligence.py tests/test_impact_center.py tests/test_gov_connectors.py tests/test_legal_library_models.py tests/test_subscriptions.py -v
```

Latest verified run: **40 passed, 0 failed** · Monitoring & Review Workspace ESLint: **0 errors, 0 warnings**.

---

## Known Limitations

- `dife.gov.bd`, `doe.gov.bd`, and `fireservice.gov.bd` currently fail strict TLS validation (`CERTIFICATE_VERIFY_FAILED`); SSL verification is never bypassed.
- All `57` real extracted provisions start in `pending_review` (`verified=0`) pending human legal verification in `/monitoring/review/[provisionId]`.
- `pypdf` extracts embedded text layers only; scanned PDFs are flagged `PARTIAL / needs_ocr=True`, and legacy Bijoy/ANSI Bangla PDFs may show ligature artifacts requiring human confirmation.
- Monitoring is periodic/manual (worker queue or `Sync Now` / `Check Now`), not real-time streaming.

---

*Last updated: 2026-12-25 (Schema V13 / Phase 14). Regenerate docs with `backend\.venv\Scripts\python.exe backend\scripts\generate_project_docs_md.py --readme`.*
