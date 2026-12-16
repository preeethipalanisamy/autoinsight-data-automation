# Testing and Quality Assurance Report

**Test scope:** automated Python API/service integration tests executed against an in-memory SQLite database, plus a local-file SQLite smoke run and FastAPI TestClient route checks.  
**Execution command:** `python -m pytest -q`  

## 1. Results

| Area | Test coverage | Result |
|---|---|---|
| Catalogue | Product catalogue, categories, category filtering and product detail route | Passed |
| Identity | Customer registration, authenticated profile and inactive-account rejection | Passed |
| Checkout | Successful payment persists order and reduces stock | Passed |
| Payment | Failed payment records failure without stock reduction | Passed |
| Idempotency | Replayed checkout returns same order without duplicate transaction | Passed |
| Authorization/privacy | Cross-customer idempotency-key replay is rejected | Passed |
| Inventory | Insufficient stock rejected | Passed |
| Cancellation | Pre-dispatch cancellation restores reserved stock | Passed |
| ETL | First run inserts; unchanged second run reads/loads zero; order-status updates refresh existing facts | Passed |
| Data provenance | Olist and synthetic source keys remain separate | Passed |
| Quality scenario | Duplicate source event is recorded as a quality issue | Passed |
| Historical ETL | Olist fixture ingest, category breakdown, review score and rerun upsert | Passed |\n| Olist profiling | Nine-table profiling, deliberate orphan/negative/date anomalies and missing-file reporting | Passed |
| Administration | Role-based access, product/seller management, customer deactivation and last-admin guard | Passed |
| KPI logic | Eligible-order AOV denominator and scenario quality logging | Passed |

**Latest automated test execution:** 26 tests passed, 0 failed.

## 2. Additional end-to-end smoke checks

On 2026-12-02, the local SQLite CLI workflow generated 25 synthetic transactions (23 paid, 2 payment-failed), then ran the pipeline twice. The first run read and loaded 25 facts with no rejects or duplicates. The second run read and loaded zero facts, confirming an unchanged rerun did not duplicate facts. A FastAPI TestClient smoke check returned HTTP 200 for the storefront, dashboard, product detail, health, OpenAPI docs, public catalogue/categories/overview, administrator login and admin orders/products/sellers/customers/payments/pipeline endpoints.

These figures are a seeded synthetic software test only, not commercial evidence or business findings.

## 3. Verified in current environment

- Python 3.13.5 import/compile checks.
- FastAPI TestClient lifecycle.
- SQLAlchemy SQLite persistence and constraints.
- Marketplace transaction flows listed above.
- Incremental pipeline idempotency for synthetic orders.
- Olist mapping using a small, locally generated test fixture (not the real Olist dataset).\n- Nine-table Olist profiler using generated test fixtures; actual Kaggle files were not available.

## 4. Not executed / requires user environment

- MySQL 8 integration and concurrent multi-session testing.
- Power BI Desktop `.pbix` creation, refresh and visual verification.
- Ingestion profiling of the actual Olist download, because the raw files were not present.
- Browser visual regression and accessibility audit across real desktop/mobile browsers. A Chromium attempt was blocked by the execution environment when navigating to the local server (`ERR_BLOCKED_BY_ADMINISTRATOR`), so no browser-level UI test is claimed.
- Long-duration scheduler stability, process restart recovery and load testing.
- Windows installation testing on the user's machine.

## 5. Important distinction

The Olist ingestion and profiling tests use tiny synthetic CSV fixtures with Olist-compatible column names. It verifies the transformation code path, not the real dataset's actual quality or row counts. The project must not claim real Olist profiling until the actual CSVs have been downloaded and the profile script run.


## 6. Revised cloud-readiness checks (2026-12-02)

- Two PostgreSQL URL normalization unit tests passed.
- PostgreSQL dialect compilation succeeded for all 15 SQLAlchemy model tables (schema compilation only; no live server connection).
- A `/ready` endpoint test that executes a database query passed.
- Hosted continuous-simulator guard and no-active-customer scenario handling tests passed.
- Deployment preflight script passed in development configuration; production PostgreSQL preflight still requires the Psycopg dependency installed in the deployment environment.
- A separate production-mode SQLite smoke test exercised Alembic initial migration, `/health`, `/ready`, administrator login, and production seeding. It confirmed only the administrator account was seeded when `SEED_DEMO_CUSTOMERS=false`.
- PostgreSQL/Neon connectivity remains unverified because no Neon credentials are available and the Psycopg driver was not installed in the isolated test runtime.
- Render deployment remains unverified because no authorized GitHub repository or Render account connection was supplied.


## V5 analytical definition review

A source-grain review identified that Power BI's previous `DISTINCTCOUNT(source_order_id)` and `DISTINCTCOUNT(customer_key)` could merge identifiers when multiple sources were selected. The measures now use fact-row count and distinct source/customer pairs respectively. SQL repeat-customer classification now uses eligible orders, and payment outcome SQL is explicitly restricted to synthetic payment outcomes. These are source-code/documentation corrections; Power BI Desktop execution and MySQL 8 query execution still require environment-level validation.


## V6 API and end-to-end integration validation

- Added end-to-end API coverage for customer checkout, order tracking, administrator-only lifecycle advancement, and refreshed customer-visible order history.
- Added an ownership test proving a different customer receives `404` when requesting another customer's tracking record.
- Added analytics source validation and bounded pipeline-run pagination checks.
- Restricted `GET /api/pipeline/runs` pagination to 1–100 rows to prevent unbounded or invalid requests.
- Current automated suite: 29 tests passing in the local test environment.
- This is API-level integration using FastAPI TestClient and SQLite. It does not substitute for browser interaction, PostgreSQL/Neon, Render, or Power BI environment testing.


## V7 frontend robustness and rendering review

- Storefront now recovers from malformed persisted JSON instead of failing during script initialisation.
- Persisted cart entries are shape-checked and bounded before rendering; the product detail page applies the same defensive parsing.
- Category slugs and dashboard chart/pipeline labels are escaped before insertion into HTML templates.
- Checkout disables its submit control while a request is in flight and restores it after either success or failure, reducing accidental duplicate submissions.
- Added static frontend regression checks. These checks validate source contracts; they are not a substitute for browser-based visual and interaction testing.
- Browser automation and cross-device responsive verification remain pending.


## V8 application security hardening

- Hardened access-token decoding: maximum token length, strict Base64 decoding, HMAC signature length and comparison, JSON object validation, positive integer subject, boolean role claim, and integer expiry validation.
- Hardened password-hash verification against malformed and incorrectly sized salt/digest values.
- Restricted pipeline run history to administrators because it exposes operational execution metadata.
- Added baseline security response headers: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and `Permissions-Policy`.
- Added regression tests for malformed/expired signed tokens, password hash verification, pipeline-run access control and security headers.
- Validation: 39 automated tests passed in the local FastAPI TestClient/SQLite test environment.
- Not performed: external penetration testing, dependency vulnerability scanning, edge rate limiting, HTTPS/production infrastructure verification, browser XSS testing or independent security review.


## V9 database migration and deployment-readiness validation

- Refactored Alembic execution to use the configured SQLAlchemy engine connection rather than relying on the static URL in `alembic.ini`.
- Added schema-diff verification before adopting an unversioned legacy database. Only a schema matching SQLAlchemy metadata is stamped; partial or mismatched databases fail closed.
- Added tests for fresh migration, legacy-schema adoption with data preservation, partial-schema rejection, mismatched-schema rejection and repeated-upgrade idempotency.
- Added deployment-preflight tests for production SQLite/weak-secret rejection and development SQLite acceptance.
- Added a database migration and recovery runbook.
- Local SQLite migration tests passed. PostgreSQL DDL is compile-checked, but live Neon/PostgreSQL and MySQL migration execution and backup restoration remain unverified.


V9 full local regression suite: **46 tests passed**. The extracted release archive was integrity-checked and its migration/preflight test subset passed independently.


## V10 analytical reconciliation and reporting validation

- Added source-specific `currency_code` and `value_basis` metadata to the analytics overview API, including empty-source responses.
- Added equivalent currency/value-basis metadata to MySQL source summary, monthly trend and category views.
- Added a Power BI `Currency Code` measure.
- Dashboard KPI wording now explicitly says eligible item order value; currency formatting retains two decimal places instead of rounding monetary values to whole units.
- Added in-memory cross-source reconciliation tests covering all order statuses, source-scoped customer identity, eligible item value, AOV, cancellation rate, monthly trends, category allocation and empty-source metadata.
- Live MySQL 8 and Power BI Desktop execution remain pending.

V10 full local regression suite: **49 tests passed**. `compileall` completed successfully. This is local SQLite/in-memory and static reporting-asset validation; live MySQL 8 and Power BI Desktop remain unverified.


## V11 incremental ETL reliability validation

- Replaced the timestamp-only synthetic order watermark with a composite `(updated_at, order_id)` cursor.
- Added a backward-compatible parser for existing timestamp-only watermark values.
- Added regression coverage for a later order sharing the previous maximum timestamp; the order is now selected by the ID tie-breaker.
- Added a legacy-watermark regression test.
- Added a controlled transform-failure test proving fact writes and watermark updates roll back, the run is marked failed, and a subsequent retry succeeds.

V11 full local regression suite: **52 tests passed**. `compileall` completed successfully. The three new pipeline tests cover same-timestamp cursor handling, legacy timestamp-only watermark compatibility, and rollback/retry after a controlled transformation failure.


## V13 automated monitoring and alert evaluation

- Added tests for repeated pipeline failure thresholds, per-run rejection rates, repeated source/rule quality events, stale successful refreshes, exclusion of old events, and zero-read denominator handling.
- Verified administrator-only exposure of the monitoring payload and safe escaping of dynamic alert content in the dashboard.
- The monitoring rules are evaluated when the administrator operations endpoint is requested. This does not verify unattended scheduling or external notification delivery; neither is implemented in this phase.
- V13 regression suite: **59 tests passed** in the extracted release package, run in smaller groups because a combined long-running pytest invocation intermittently stalled in this environment.
- Python `compileall` and Node.js dashboard syntax validation passed. ZIP integrity passed.
- Live PostgreSQL/Neon, MySQL 8, deployed dashboard behaviour, external alert providers and browser visual/responsive QA remain unverified.


## V14 business reporting verification

- Added service tests for source isolation, inclusive date filtering, eligible-order status rules, distinct customer count, issue-event count, pipeline status counts and CSV output.
- Added API tests for administrator-only access, JSON/CSV response behavior, unsupported source validation and reversed date ranges.
- Added CSV formula-injection neutralization coverage for category labels.
- Added dashboard static checks through the existing frontend safety suite.
- CLI smoke test: generated one JSON and one CSV report against a fresh temporary SQLite database using the seven-day synthetic-source command.
- V14 full test inventory: 64 collected tests across 13 modules. All modules passed when run in the environment's supported smaller batches / individual module runs.
- Python source compilation and Node JavaScript syntax validation passed.
- No live PostgreSQL/Neon or MySQL 8 database, hosted deployment, external OS scheduler or browser visual test was performed.

## V15 public/admin, scheduler, archive and browser verification

- Added public/admin route separation tests and verified public analytics APIs require no admin token.
- Added authorization tests for Olist archive metadata and scheduler controls.
- Added production guard test preventing Olist CSV ingestion from Render's ephemeral filesystem.
- Added QStash JWT signature tests for issuer/subject, expiry/not-before, body hash, destination URL and current/next key rotation.
- Added scheduled run tests for daily/weekly due logic, 1–25 batch cap, deterministic idempotency, duplicate delivery and retry after a simulated partial failure.
- Added Olist compressed archive tests for exact-byte restore, SHA-256 integrity and idempotent re-archive.
- Chromium visual checks used representative mocked API responses at 1365×900 and 390×844. No browser JavaScript errors or horizontal overflow were detected in the checked marketplace, public dashboard and admin views. This is not a live service test.
- Live PostgreSQL/Neon, Render, QStash, full Kaggle download/import and public browser acceptance remain pending owner credentials/account setup.


## V15 final test inventory

- 79 collected tests across 16 test modules.
- All 79 passed when executed in three bounded batches after the final code changes (37 + 23 + 19).
- A single-process full-suite attempt exceeded the available execution window in this environment; all modules then passed in bounded batches. GitHub Actions and `make test` now run one test module per process to avoid cross-module state accumulation.
- Python source compilation and Node syntax checks are recorded separately in the V15 release evidence.
