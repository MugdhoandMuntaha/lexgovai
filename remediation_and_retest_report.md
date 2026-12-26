# LexGOV AI — Remediation & Retest Report

- **Audit Date:** 2026-12-26
- **Git Baseline Commit:** `0b50c9f`
- **Test Status Basis:** Live read-only DB/API/Frontend/Resend probes + JUnit XML pytest evidence (`audit_evidence/`)

## Summary of Recorded Defects & Remediation Plan

| Bug ID | Severity | Module | Root Cause | Recommended Fix | Current Status | Retest |
|---|---|---|---|---|---|---|
| **BUG-001** | HIGH | `gov_connectors` (`dife`, `doe`, `fireservice`) | External origin TLS certificate chain failures (`CERTIFICATE_VERIFY_FAILED`); TLS verification intentionally not bypassed | Maintain honest `TLS_ERROR` reporting; monitor upstream portal cert renewals or use official offline gazette uploads | Open (External Origin) | Not Tested |
| **BUG-002** | HIGH | `backend/app/adapters.py` (`validate_url_ssrf`) | RFC 6052 NAT64 well-known IPv6 prefix `64:ff9b::/96` treated as non-global, blocking `bdlaws.minlaw.gov.bd` (`64:ff9b::7282:7632`) on DNS64 networks | Extract embedded IPv4 address from `64:ff9b::/96` and validate the IPv4 against private/loopback/link-local blocks | Open | Not Tested |
| **BUG-003** | MEDIUM | Alert Webhooks (`resend`, `sms`, `whatsapp`) | Unsigned empty `POST {}` returns `HTTP 200` on 6 webhook endpoints when signing secret is unset locally | Require HMAC/Svix signature verification outside unit-test mode | Open | Not Tested |
| **BUG-004** | MEDIUM | Resend Email (`onboarding@resend.dev`) | `0` custom verified domains in Resend; sandbox mode only delivers to account owner email | Verify custom domain at `resend.com/domains` and configure `EMAIL_FROM` in Vercel | Open (External Config) | Not Tested |
| **BUG-005** | LOW | `frontend/node_modules/lucide-react` | Corrupted local `.d.ts` file (`TS1010: '*/' expected` at line 11528); `0` errors in `src/` | Reinstall `lucide-react` locally (`Remove-Item -Recurse -Force node_modules\lucide-react; npm install lucide-react`) | Open (Local Env) | Not Tested |
| **BUG-006** | MEDIUM | Serverless Persistence (`pg_store.py`) | `acquired_documents` (17), `pages` (302), `provisions` (57), and `alert_deliveries` are only in local SQLite, not yet mirrored to Supabase Postgres | Extend `pg_store.py` to persist government archive and email delivery history | Open | Not Tested |
| **BUG-007** | INFO | Legal Verification Workflow | `0/57` extracted provisions human-verified (`55` `LEGAL_VERIFICATION_REQUIRED`, `2` `EXTRACTION_REVIEW_REQUIRED`) | Working as designed — AI must not auto-approve; await human counsel review | Deferred (Human Review) | Pass |
| **BUG-008** | LOW | Legacy Pytest Schema Assertions | 3 tests (`test_gov_connectors`, `test_legal_library_models`, `test_phase14_verified_intelligence`) assert `get_schema_version() == 13`, but live schema is now **V14** (after Resend migration) | Update expected version assertions from `13` to `>= 13` or `14` | Open | Not Tested |

## Note on Preserved Evidence
No code or production data was silently altered during this QA audit. Every finding above reflects the exact observed state at commit `0b50c9f`.
