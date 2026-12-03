# V15 Release Readiness and Handover Report (superseded by V16)

## 1. Release intent

V15 was the baseline release. Its recurring synthetic transaction workflow has been retired in V16. See `35_v16_architecture_implementation_and_verification.md` for the current operating model and verification status.

## 2. Implemented in source

- `/dashboard` now serves a separate read-only public analytics page.
- `/admin` serves the administrator login and operations console.
- Public analytics page calls aggregate analytics APIs only; admin management/ETL/simulator/scheduler APIs remain server-side admin-protected.
- Daily/weekly scheduler configuration is stored in PostgreSQL, with timezone, local time, batch cap and outcome rates.
- QStash signed delivery verification uses the current and next signing keys and validates JWT issuer, subject, expiry, not-before and raw body hash.
- Scheduled runs are persisted with day/week idempotency and deterministic per-order idempotency. Partial failures are retryable without duplicate orders.
- `scripts/sync_qstash_schedule.py` creates/updates or deletes the QStash schedule using the operator's local QStash token.
- Olist acquisition/profile/Neon ingestion script validates the nine expected CSV files, writes a SHA-256 manifest, loads order-grain facts and stores compressed exact CSV bytes in PostgreSQL.
- `scripts/export_olist_source_archive.py` restores and SHA-256 verifies the compressed source archive.
- Production Olist admin ingestion refuses to use Render's ephemeral filesystem.
- `scripts/browser_live_smoke.py` supports browser testing against a real local or hosted URL.

## 3. Automated/local verification evidence

- 79 collected tests across 16 modules; all passed in three bounded batches after final code changes (37 + 23 + 19). A single-process run exceeded the execution window in this environment, so GitHub Actions and `make test` now run one test module per process.
- Public/admin route split, public aggregate APIs and admin API authorization covered by tests.
- QStash signature verification tested for valid/invalid signatures, current/next key rotation, body hash and destination binding.
- Scheduled transaction logic tested for daily/weekly due behavior, bounded batches, duplicate suppression and partial-failure retry without duplicate orders.
- Olist source archive gzip/SHA-256 storage and re-upsert covered by tests.
- Python compilation and JavaScript syntax checks are part of release validation.
- Chromium screenshots and responsive checks were run at 1365×900 and 390×844 with mocked API responses. Evidence files are in `evidence/browser_visual_mock/`.

## 4. Requirement-by-requirement status

| Requirement | Implemented | Local verification | Live service/public verification |
|---|---|---|---|
| Public `/dashboard` and protected `/admin` split | Yes | API auth tests + Chromium mocked UI | Pending Render deployment |
| Unattended daily/weekly synthetic transactions | Yes, QStash integration and sync script | Signature, retry, idempotency and history tests | Pending QStash account, keys and live schedule |
| Olist acquisition, profile and persistent PostgreSQL import | Script and archive storage implemented | Nine-file profiler fixture, order upsert and compressed archive/SHA tests | Actual Kaggle acquisition and Neon import pending |
| Render + Neon deployment | Blueprint/configuration and runbooks prepared | PostgreSQL DDL/migration compilation and SQLite tests | Not deployed or connected |
| Browser/responsive testing | Live Playwright script + mock visual evidence | Chromium at 1365×900 and 390×844; no console errors or horizontal overflow | Live URL browser test pending |
| Documentation and trackers | Updated | Files reviewed and packaged | N/A |
| Complete test suite and handover ZIP | Yes | 79 tests passed in isolated batches; archive integrity/checksum verified | N/A |

## 4. Not verified in this release environment

The following are **not** claimed as complete:
- No public Render service was deployed or checked.
- No live Neon PostgreSQL connection or persistence test was executed.
- No QStash account, signing keys or active schedule was configured; no live scheduled delivery was observed.
- No Kaggle dataset download or full Olist import was executed. The environment did not have a Kaggle CLI token or Neon URL.
- The Chromium visual run used mocked API responses because this environment blocked direct browser navigation to the local test server. It is not a live end-to-end browser test.
- The Playwright live smoke script is supplied for owner execution after deployment; it has not been run against a public Render URL.

## 5. Owner actions needed for final handover

1. Provide or create the AutoInsight GitHub repository and connect it to Render. No AutoInsight repository is currently visible in the connected GitHub account; existing repositories belong to other portfolio work.
2. Create Neon and set `DATABASE_URL` in Render; keep a direct URL available for the local Olist import.
3. Create Upstash QStash, set signing keys and exact destination URL in Render, configure the scheduler in `/admin`, then run `scripts/sync_qstash_schedule.py` locally.
4. Configure Kaggle CLI locally, review the dataset licence, and run `scripts/acquire_profile_ingest_olist.py --accept-license --ingest-to-postgres` against Neon.
5. Run `scripts/browser_live_smoke.py` against the deployed URL with admin credentials provided through environment variables.
6. Capture `/health`, `/ready`, public marketplace/dashboard, protected admin, checkout persistence, ETL and scheduled run evidence.

Never share Neon credentials, Kaggle tokens, QStash API tokens or signing keys in chat.

## 6. Release decision

**V15 is an implementation and local-verification release candidate, not a final deployed handover.** It is suitable for owner-side deployment and integration testing. Final handover remains blocked on live external account setup, real Olist import and public deployment/browser acceptance.


## 7. Supersession notice

V16 removes recurring synthetic transaction generation and replaces it with administrator-triggered bounded batches. Do not follow the QStash setup/sync steps above for synthetic transactions. V16 keeps historical scheduler tables for compatibility but the old transaction endpoint now returns HTTP 410.
