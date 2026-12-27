<div align="center">

<!-- Header Banner (Local SVG — clickable link to live app) -->
<a href="https://lexgovai-sepia.vercel.app/">
  <img src="./docs/assets/banner.svg" alt="LexGOV AI Banner" width="100%" />
</a>

<!-- Badges Row 1: Live & Stack -->
<p>
  <a href="https://lexgovai-sepia.vercel.app">
    <img src="./docs/assets/badge-live.svg" alt="Live Demo" height="24" />
  </a>
  <img src="./docs/assets/badge-nextjs.svg" alt="Next.js 16" height="24" />
  <img src="./docs/assets/badge-react.svg" alt="React 19" height="24" />
  <img src="./docs/assets/badge-fastapi.svg" alt="FastAPI" height="24" />
  <img src="./docs/assets/badge-python.svg" alt="Python 3.14" height="24" />
</p>

<!-- Badges Row 2: Verified Audit Metrics -->
<p>
  <img src="./docs/assets/badge-schema.svg" alt="Schema V14" height="22" />
  <img src="./docs/assets/badge-api.svg" alt="OpenAPI 171 Operations" height="22" />
  <img src="./docs/assets/badge-supabase.svg" alt="Supabase" height="22" />
  <img src="./docs/assets/badge-gemini.svg" alt="Gemini" height="22" />
  <img src="./docs/assets/badge-pytest.svg" alt="Pytest 163/174" height="22" />
  <img src="./docs/assets/badge-sha256.svg" alt="SHA-256 Verified" height="22" />
</p>

<!-- Quick Links -->
<p>
  <a href="https://lexgovai-sepia.vercel.app"><strong>🚀 Live Demo</strong></a>
  &nbsp;·&nbsp;
  <a href="LexGOV_AI_Comprehensive_Testing_And_Quality_Assurance_Report.md"><strong>🧪 QA Audit Report</strong></a>
  &nbsp;·&nbsp;
  <a href="docs/LexGOV_AI_Full_Project_Documentation.md"><strong>📚 Full Documentation</strong></a>
  &nbsp;·&nbsp;
  <a href="remediation_and_retest_report.md"><strong>🛠️ Remediation Plan</strong></a>
  &nbsp;·&nbsp;
  <a href="api_coverage_report.csv"><strong>📡 API Coverage CSV</strong></a>
</p>

</div>

---

## 🌐 Live Preview Links

Try the deployed application directly at **[https://lexgovai-sepia.vercel.app/](https://lexgovai-sepia.vercel.app/)**:

| Module | Live URL | Description |
| :--- | :--- | :--- |
| **🏠 Dashboard & Landing** | [lexgovai-sepia.vercel.app/](https://lexgovai-sepia.vercel.app/) | Overview, quick navigation & auth-first workspace |
| **📤 Upload & Index SOP** | [/upload](https://lexgovai-sepia.vercel.app/upload) | Upload PDF/TXT SOPs for fast chunking & vector indexing |
| **🤖 5-Agent Analysis** | [/analysis](https://lexgovai-sepia.vercel.app/analysis) | Streaming compliance audit, risk scoring & `jsPDF` export |
| **🏛️ Live Regulatory Monitor** | [/monitoring](https://lexgovai-sepia.vercel.app/monitoring) | Real-time official BD portal sync & 3-check legal review |
| **📚 Legal Library** | [/laws](https://lexgovai-sepia.vercel.app/laws) | Searchable Bangladesh laws, versions & section diffs |
| **📰 Regulatory News Feed** | [/news](https://lexgovai-sepia.vercel.app/news) | Editorial SME briefings (NBR, BSTI, BFSA, DIFE, DoE, FSCD) |
| **💬 AI Compliance Assistant** | [/assistant](https://lexgovai-sepia.vercel.app/assistant) | Grounded SOP & regulation Q&A with citation verification |
| **🔔 Alerts & Email Hub** | [/alerts](https://lexgovai-sepia.vercel.app/alerts) | Unified Inbox, Resend email setup, routing & activity log |
| **💳 Pricing & Plans** | [/pricing](https://lexgovai-sepia.vercel.app/pricing) | Free, Starter, Growth & Professional tier comparison |
| **🩺 Backend Health Check** | [/api/health](https://lexgovai-sepia.vercel.app/api/health) | Live FastAPI status endpoint (`{"status":"ok"}`) |

---

## ✨ What is LexGOV AI?

**LexGOV AI** is an evidence-based **Regulatory Intelligence & SOP Compliance Management Platform** engineered for Bangladeshi manufacturing and commercial SMEs.

Instead of blindly summarizing laws with an LLM, LexGOV AI **acquires real official documents** from Bangladesh government portals, **preserves immutable SHA-256 originals**, **extracts verbatim provisions**, **enforces a mandatory 3-check human legal review gate**, and **audits company SOPs** through a **5-agent RAG pipeline** backed by deterministic `RapidFuzz` citation verification.

> **Core Philosophy:** *“Never fabricate certainty. If a statutory claim cannot be traced to an official, human-verified source, LexGOV AI explicitly flags **`LEGAL VERIFICATION REQUIRED`**.”*

---

## 🛡️ Non-Negotiable Legal Integrity Principles

| Principle | How It Is Enforced in Code |
| :--- | :--- |
| **Zero Fabricated Laws** | Never invents SROs, sections, deadlines, penalties, or officer mandates. Unsupported claims are flagged `LEGAL VERIFICATION REQUIRED`. |
| **Strict Demo Quarantine** | Seeded sample records carry `is_sample=1`, remain isolated inside the **Demo / Test Data** view, and never trigger confirmed violations or live alerts. |
| **Mandatory 3-Check Human Gate** | Automated extraction can **never** self-approve law. Moving a provision to `VERIFIED` requires explicit confirmation of `document_identity_verified`, `provision_number_verified`, and `extraction_confirmed`. |
| **Missing Upload ≠ Legal Violation** | Absent evidence produces `EVIDENCE REQUIRED` / `INFORMATION REQUIRED` — never a false statutory breach. |
| **Separated Status Dimensions** | `SOURCE_FETCH_STATUS`, `DOCUMENT_AUTHENTICITY_STATUS`, `LEGAL_STATUS`, and `CHANGE_STATUS` are tracked independently. |
| **Strict TLS Honesty** | Broken government TLS chains are reported openly as `TLS_ERROR` — certificate validation is **never** bypassed. |

---

## 🏗️ System Architecture

```mermaid
flowchart TB
    subgraph Client ["🌐 Frontend — Next.js 16 + React 19 + Tailwind CSS"]
        UI1["Public Pages<br/>/, /pricing, /login, /signup"]
        UI2["SOP & AI Audit<br/>/upload, /analysis, /action-plan, /assistant"]
        UI3["Regulatory Center<br/>/monitoring, /laws, /news"]
        UI4["Unified Alerts Hub<br/>/alerts, /settings/notifications, /settings/alert-routing"]
    end

    subgraph Backend ["⚙️ Backend — FastAPI (Python 3.14)"]
        API["REST API + SSE Stream<br/>171 OpenAPI Ops · 150 Paths<br/>Auth, RBAC, Quotas, SSRF Guard"]
        PIPE["5-Agent RAG Pipeline<br/>Watcher → Retriever → Analyzer → Generator → Critic"]
        CONN["7 Official BD Connectors<br/>Live Sync & SHA-256 Archive"]
        EMAIL["Alert & Email Engine<br/>Resend API + Delivery Tracking"]
    end

    subgraph Data ["🗄️ Data & Vector Layer"]
        PG[("Supabase PostgreSQL<br/>Users, Subscriptions, Profiles,<br/>SOPs & Action Plans (RLS)")]
        SQLITE[("SQLite Schema V14<br/>71 Tables · FTS5 Legal Library<br/>Provisions & Audit Logs")]
        CHROMA[("ChromaDB Vector Store<br/>Gemini Embedding + 768-d<br/>Local BLAKE2b Fallback")]
        FILES[("gov_documents/<br/>Immutable Originals (SHA-256)")]
    end

    subgraph Ext ["🌍 External Services"]
        GOV["Bangladesh Gov Portals<br/>NBR · BDLaws · Gazette · DIFE · DoE · FSCD · BDCode"]
        AI["Google Gemini<br/>3.5 Flash Lite · 3.8 Flash · Embedding-001"]
        RESEND["Resend Email API<br/>HTML Briefings & Webhooks"]
    end

    Client -->|"/api/* proxy & SSE"| API
    API --> PIPE
    API --> CONN
    API --> EMAIL
    API --> PG
    API --> SQLITE
    PIPE --> CHROMA
    PIPE --> AI
    CONN --> GOV
    CONN --> FILES
    EMAIL --> RESEND
```

---

## 🤖 5-Agent Compliance Audit Pipeline

Every SOP audit streams live progress to the browser over **Server-Sent Events (`POST /api/analyze/stream`)**:

```mermaid
flowchart LR
    A["1️⃣ Watcher<br/>Deterministic diff +<br/>cached LLM change summary"] --> B["2️⃣ Retriever<br/>Vector search across<br/>coalesced SOP chunks"]
    B --> C["3️⃣ Impact Analyzer<br/>Structured gaps, conflicts,<br/>risk score (0–100) & urgency"]
    C --> D["4️⃣ Generator<br/>Draft SOP redlines &<br/>SME operational fixes"]
    D --> E["5️⃣ Critic (Deterministic)<br/>RapidFuzz quote matching +<br/>7-step citation integrity"]
```

### How the Impact Risk Score Works
1. **Baseline Score (`0–100`):** Generated by **Agent 3 (Impact Analyzer)** inside a strict Pydantic schema based on legal/financial exposure from unmatched gaps, conflicts, and outdated SOP references.
2. **Human-Adjusted Score (Deterministic Math):** When a reviewer rejects a finding, the backend deterministically recalculates the score using severity weights (`high = 1.0`, `medium = 0.5`, `low = 0.2`):

```text
Adjusted Score = round( Original Score × (Non-Rejected Weight ÷ Total Weight) )
```

---

## ⚡ Key Platform Features

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>📊 Regulatory Intelligence Center</h3>
      <ul>
        <li>Live browser-triggered portal sync (<code>Sync Now</code>)</li>
        <li>Immutable SHA-256 original file archive</li>
        <li>Dedicated tabs: <em>Acquired Docs</em>, <em>Extracted Provisions</em>, <em>Pending Review</em>, <em>Verified</em>, <em>Official Sources</em>, and <em>Demo Data</em></li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>📄 Fast SOP Indexing &amp; Client PDF Export</h3>
      <ul>
        <li>Section-aware coalescing cuts 52-page PDFs from <code>177 → 67</code> chunks (single embedding batch!)</li>
        <li>Instant zero-quota <strong>768-dim local BLAKE2b fallback</strong> on Gemini <code>429</code> limits</li>
        <li>Executive PDF Audit Report export in-browser via <strong><code>jsPDF</code> + <code>jspdf-autotable</code></strong></li>
      </ul>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>📰 Editorial Regulatory News Feed</h3>
      <ul>
        <li>Modern Twitter / newspaper 2-column timeline</li>
        <li>10 curated Bangladesh SME briefings (NBR, BSTI, BFSA, DIFE, DoE, FSCD, DNCRP, Gazette)</li>
        <li>Unique agency emblem avatars, real photos, search, category pills &amp; saved bookmarks</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>🔔 Unified Alerts &amp; Email Automation</h3>
      <ul>
        <li>Consolidated 4-tab <strong>Alerts &amp; Email Hub</strong> (<em>Inbox</em>, <em>Email &amp; Recipients</em>, <em>Routing Rules</em>, <em>Activity Log</em>)</li>
        <li><strong>Resend API</strong> integration with CR/LF injection protection &amp; secret redaction</li>
        <li>Responsive Deep Teal / Soft Mint HTML regulatory alert templates</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>💬 Grounded AI Compliance Assistant</h3>
      <ul>
        <li>Grounded in official regulation text + workspace SOP chunks</li>
        <li>Automatic serverless SOP hydration on cold starts</li>
        <li>Prompt-injection delimiters + deterministic citation verification</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>🔐 SaaS Auth, Workspaces &amp; Quotas</h3>
      <ul>
        <li><strong>Supabase Auth</strong> + PostgreSQL RLS durable persistence</li>
        <li>4 SaaS tiers: <em>Free</em>, <em>Starter</em>, <em>Growth</em>, <em>Professional</em></li>
        <li>Server-side entitlement checks, RBAC &amp; cross-workspace IDOR isolation</li>
      </ul>
    </td>
  </tr>
</table>

---

## 🏛️ Official Bangladesh Government Connectors

Live snapshot verified from `gov_connectors` during QA audit:

| Connector ID | Authority | Connection | TLS Status | HTTP | Discovered |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `nbr` | National Board of Revenue (NBR) | ![CONNECTED](./docs/assets/status-connected.svg) | `VALID` | `200` | `39` |
| `gazettes_dpp` | Bangladesh Government Press / Gazette | ![CONNECTED](./docs/assets/status-connected.svg) | `VALID` | `200` | `20` |
| `bdlaws` | Laws of Bangladesh (Ministry of Law) | ![CONNECTED](./docs/assets/status-connected.svg) | `VALID` | `200` | `1` |
| `bdcode` | Bangladesh Code | ![CONNECTED](./docs/assets/status-connected.svg) | `VALID` | `200` | `0` |
| `dife` | DIFE (Factory Inspection) | ![TLS ERROR](./docs/assets/status-tls-error.svg) | `CERT_VERIFY_FAILED` | — | `0` |
| `doe` | Department of Environment (DoE) | ![TLS ERROR](./docs/assets/status-tls-error.svg) | `CERT_VERIFY_FAILED` | — | `0` |
| `fireservice` | Fire Service & Civil Defence | ![TLS ERROR](./docs/assets/status-tls-error.svg) | `CERT_VERIFY_FAILED` | — | `0` |

> *TLS certificate verification is strictly enforced — errors on upstream `.gov.bd` servers are reported honestly rather than bypassed.*

---

## 🧪 Verified QA & Testing Scorecard

Full report: **[`LexGOV_AI_Comprehensive_Testing_And_Quality_Assurance_Report.md`](LexGOV_AI_Comprehensive_Testing_And_Quality_Assurance_Report.md)** · Baseline commit: `0b50c9f`

| Dimension | Verified Result | Notes |
| :--- | :--- | :--- |
| **Backend Pytest (22/22 Files)** | **`163 passed, 11 failed, 0 errors`** (`93.68%`) | 9/11 failures are legacy `assert 14 == 13` checks after Schema V14 upgrade |
| **Auth-Wall Sweep (Static Routes)** | **`93 / 93`** blocked (`401` / `403`) | Default-deny verified across protected FastAPI router |
| **Authenticated E2E + IDOR + RBAC** | **`25 / 25`** real checks **PASS** | Cross-tenant upload `403`, read `404`, non-admin `403` |
| **SQLite DB Integrity** | **`ok`** (`0` FK errors, `0` orphans) | Schema **V14**, **71 tables** |
| **SHA-256 File Archive** | **`17 / 17`** matched on disk | `0` missing, `0` mismatch, `0` duplicates |
| **Legal Review Gate** | **`0 / 57`** auto-approved | `55` `LEGAL_VERIFICATION_REQUIRED`, `2` `EXTRACTION_REVIEW_REQUIRED` |
| **Frontend Route Probes** | **`18 / 18`** healthy | `4` public `200`, `14` protected `307 → /login?next=...` |
| **SSRF Guard Tests** | **`6 / 7`** PASS | Open: NAT64 `64:ff9b::/96` false-positive (`BUG-002`) |
| **Overall Verdict** | **🟡 `READY WITH LIMITATIONS`** | Credible for judge demo; see remediation plan for prod hardening |

---

## 🛠️ Tech Stack

| Layer | Technologies & Verified Versions |
| :--- | :--- |
| **Frontend** | Next.js `16.2.12` (App Router, Turbopack), React `19.2.8`, TypeScript `5`, Tailwind CSS `3.4.4`, `lucide-react 1.16.0`, `jspdf 4.2.1`, `jspdf-autotable 5.0.9` |
| **Backend** | Python `3.14.2`, FastAPI `0.168.4`, Uvicorn `0.58.0`, Pydantic `2.14.4`, `httpx 0.29.0` |
| **Database** | SQLite (Schema **V14**, `71` tables, FTS5) + Supabase PostgreSQL (`psycopg 3.3.11`, RLS) |
| **AI & RAG** | `google-genai 3.12.0` (`gemini-3.5-flash-lite`, `gemini-3.8-flash`, `gemini-embedding-001`), ChromaDB `1.5.9`, RapidFuzz `4.0.1`, local 768-dim BLAKE2b fallback |
| **Docs & OCR** | `pypdf 7.4.2`, `pypdfium2 5.16.0`, ReportLab `5.2.0` |
| **Email & Deploy** | Resend API, Vercel Serverless (`vercel.json`), Supabase Auth |
| **Testing** | `pytest 9.2.0` (22 suites, JUnit XML evidence in `audit_evidence/`) |

---

## 🚀 Quick Start (Local Development)

### 1. Clone the Repository
```bash
git clone https://github.com/MugdhoandMuntaha/lexgovai.git
cd lexgovai
```

### 2. Backend Setup (FastAPI — Port `8000`)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1       # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env             # Fill in GEMINI_API_KEY, RESEND_API_KEY, etc.
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```
Verify health: `http://127.0.0.1:8000/api/health` → `{"status":"ok"}`

### 3. Frontend Setup (Next.js — Port `3000`)
```powershell
cd frontend
npm install
copy .env.example .env.local       # Add NEXT_PUBLIC_SUPABASE_URL & publishable key
npm run dev
```
Open: **`http://localhost:3000`**

### 4. Run Backend Tests (Offline / Isolated)
```powershell
cd backend
$env:APP_ENV = "test"
pytest tests/ -q
```

---

## 🔑 Environment Variables

| Variable | Location | Purpose |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | `backend/.env` / Vercel | Google AI Studio key for 5-agent analysis, assistant & embeddings |
| `GEMINI_MODEL` | `backend/.env` / Vercel | Optional override (defaults to `gemini-3.5-flash-lite`) |
| `RESEND_API_KEY` | `backend/.env` / Vercel | Resend API key for regulatory alert emails |
| `EMAIL_FROM` | `backend/.env` / Vercel | Verified sender identity (defaults to sandbox `onboarding@resend.dev`) |
| `DATABASE_URL` | `backend/.env` / Vercel | Supabase PostgreSQL Session Pooler URI (durable serverless storage) |
| `SUPABASE_URL` | `backend/.env` / Vercel | Supabase project URL for backend JWT verification |
| `NEXT_PUBLIC_SUPABASE_URL` | `frontend/.env.local` / Vercel | Public Supabase URL for browser auth |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | `frontend/.env.local` / Vercel | Public Supabase publishable / anon key |

> 🔒 **Security:** Never commit `.env`, `.env.local`, API keys, tokens, or database passwords to Git.

---

## 📁 Project Structure

```text
lexgovai/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, 171 OpenAPI ops, SSE, auth & RBAC
│   │   ├── agents.py            # 5-agent pipeline (Watcher → Critic)
│   │   ├── pipeline.py          # Streaming orchestration & cold-start re-index
│   │   ├── llm.py               # Gemini client, fast-fail 403/401 & local 768-d hash embed
│   │   ├── documents.py         # PDF/TXT extraction & embedding-coalesced chunking
│   │   ├── gov_connectors.py    # 7 official BD government portal connectors
│   │   ├── legal_integrity.py   # Citation validator & 3-check human review gate
│   │   ├── db.py                # SQLite Schema V14 (71 tables + FTS5)
│   │   ├── pg_store.py          # Durable Supabase PostgreSQL sync layer
│   │   ├── crawler.py           # Playwright crawler with SSRF & robots.txt guards
│   │   └── alerts/              # Resend email engine, templates & routing
│   ├── tests/                   # 22 pytest suites (JUnit evidence in audit_evidence/)
│   └── main.py                  # Vercel ASGI entrypoint
├── frontend/
│   ├── public/news/             # 10 editorial photos + 10 agency emblem avatars
│   └── src/
│       ├── app/(app)/           # Dashboard, Upload, Analysis, Monitoring, Laws, News, Alerts
│       ├── app/(public)/        # Login, Signup, Auth Callback
│       ├── components/          # Navbar, AppsMenu (Menu), AlertsNavTabs, BrandLogo
│       └── lib/                 # api.ts, pdfExport.ts (jsPDF), regulatoryFeed.ts
├── docs/                        # Full Markdown/PDF manual & ADRs
├── audit_evidence/              # 22 JUnit XMLs + JSON audit snapshots
├── LexGOV_AI_Comprehensive_Testing_And_Quality_Assurance_Report.md
├── remediation_and_retest_report.md
└── vercel.json                  # Unified Next.js + FastAPI deployment config
```

---

## ⚠️ Known Limitations & Roadmap

Honest disclosure of open engineering items tracked in [`bug_and_defect_register.csv`](bug_and_defect_register.csv):

- **Resend Sandbox Mode:** Custom sender domain verification at `resend.com/domains` is required before delivering alerts to external customer domains.
- **Upstream `.gov.bd` TLS:** `dife.gov.bd`, `doe.gov.bd`, and `fireservice.gov.bd` currently return `CERTIFICATE_VERIFY_FAILED`; LexGOV AI refuses to bypass TLS validation.
- **NAT64 SSRF Rule (`BUG-002`):** Add RFC 6052 `64:ff9b::/96` embedded IPv4 decoding in `validate_url_ssrf()`.
- **Webhook Signature Enforcement (`BUG-003`):** Require mandatory HMAC/Svix signature verification outside unit-test mode.
- **Full Postgres Mirroring (`BUG-006`):** Extend `pg_store.py` to persist `acquired_documents`, `extracted_provisions`, `monitoring_subscriptions`, and `alert_deliveries` across serverless cold starts.
- **Legacy Schema Test Assertions (`BUG-008`):** Update 9 older pytest assertions from `== 13` to Schema `V14`.

---

## ⚖️ Legal Disclaimer

> **LexGOV AI is an automated regulatory intelligence and compliance decision-support platform — not a law firm and not a source of licensed legal, tax, or accounting advice.** Always verify statutory obligations, SRO numbers, filing deadlines, and penalties against official Bangladesh Gazette publications and qualified legal or tax counsel before making compliance decisions.

---

<div align="center">

<a href="https://lexgovai-sepia.vercel.app/">
  <img src="./docs/assets/footer.svg" alt="LexGOV AI Footer" width="100%" />
</a>

</div>
