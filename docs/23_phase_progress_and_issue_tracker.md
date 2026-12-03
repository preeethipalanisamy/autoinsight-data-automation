# Phase Progress and Issue Tracker

**Status date:** 2026-12-02 (Olist profiling enhancement pass)

## Phase status

| Phase | Scope | Status | Evidence / remaining work |
|---|---|---|---|
| 1 | Existing implementation audit | Complete | 69-file ZIP inspected; baseline suite independently rerun |
| 2 | Architecture and database redesign | In progress | PostgreSQL URL support, Psycopg dependency, PostgreSQL DDL compilation test, Alembic initial migration and existing-schema adoption added; Neon connection still needs credentials |
| 3 | Marketplace implementation | Existing baseline complete | Existing checkout, payment, inventory, customer and admin API tests pass; browser visual audit remains |
| 4 | Transaction simulator | Partially complete | Manual/batch/scenario flows exist; continuous simulator remains process-local and is disabled in hosted blueprint |
| 5 | Historical ingestion and ETL | Partially complete | Synthetic ETL tested; Olist mapping tested with fixtures; actual Olist files still need acquisition and profiling |
| 6 | Analytics and dashboard | Partially complete | API-driven KPIs and dashboard exist; source facts tested; no `.pbix` artifact |
| 7 | Professional UI refinement | Pending verification | Existing HTML/CSS/JS inspected; browser/device visual QA not yet possible |
| 8 | Testing and debugging | In progress | 26 automated tests pass, including PostgreSQL dialect DDL compilation, hosted simulator guard and empty-customer scenario handling; production-mode SQLite migration smoke passed |
| 9 | Public cloud deployment | Scaffold prepared | Render blueprint and Neon configuration guide exist; actual deployment requires GitHub/Neon/Render authorization |
| 10 | Documentation and handover | In progress | 25 documents now present; revise all operational/interview material after cloud verification |

## Verified test evidence

- Existing automated suite: 18 tests passed before cloud-readiness changes.
- Revised automated suite: 24 tests passed after adding PostgreSQL URL and DDL checks, hosted simulator guard, empty-customer scenario handling and database readiness coverage.
- Separate production-mode smoke: migration, health, readiness, administrator login and production demo-customer exclusion passed on SQLite.
- Existing ZIP extraction and file inventory verified.
- PostgreSQL/Neon, Render, MySQL 8 and Power BI Desktop remain unverified.

## Latest implementation pass

- Added a deployment preflight script to reject SQLite in production and validate secret/database configuration without printing credentials.
- Added a PostgreSQL dialect DDL compilation test across the SQLAlchemy model metadata. This validates generated schema compatibility, not a live database connection.
- Added a regression test confirming continuous in-process simulator startup is rejected when disabled for hosted deployment.
- Added a safe conflict response when a transaction scenario is requested before any active customer accounts exist.
- Current suite: 26 passed.

## Open issues

| ID | Priority | Issue | Required next action |
|---|---|---|---|
| AI-01 | Critical | No authorized GitHub repository connection | Owner creates or selects repository and authorizes Render |
| AI-02 | Critical | Neon database credentials unavailable | Owner creates Neon project and adds its connection string to Render |
| AI-03 | High | Psycopg runtime could not be installed in isolated test environment because outbound package access is blocked | Install project dependencies and test a real Neon connection |
| AI-04 | High | Continuous simulator and scheduler are process-local | Keep disabled in hosted mode; decide whether a separate durable worker is justified |
| AI-05 | High | Actual Olist dataset has not been downloaded/profiled | Acquire from Kaggle under the dataset terms and run the supplied profile/ingestion scripts |
| AI-06 | Medium | Browser visual QA not completed | Verify in desktop and mobile browsers after local/public deployment |
| AI-07 | Medium | Power BI `.pbix` not built | Open the provided connection and DAX assets in Power BI Desktop and verify refresh |
| AI-08 | Medium | Public abuse controls need a final review | Add/verify rate limits and account protection before broad public sharing |

## Owner actions

1. Create or select the GitHub repository.
2. Create a Neon PostgreSQL project.
3. Authorize Render to access the repository.
4. Set the Neon connection string and a unique administrator password in Render.
5. Deploy the Render blueprint and share the deployment logs/URL for verification.
6. Download Olist locally if historical ingestion is to be demonstrated.

Do not share database passwords or application secrets in chat.

## Olist profiling enhancement

- Replaced the initial seven-table profiler with a nine-table profiler covering all expected published CSVs.
- Added row/column counts, dtypes, null counts, duplicate keys, date ranges, numeric anomaly checks, review-score validation and six foreign-key orphan checks.
- Added two profiler tests: complete nine-table fixture with deliberate anomalies, and missing-file reporting.
- Updated ETL/data-quality/lineage documentation to distinguish the nine-file source from the narrower order-grain ingestion model.
- Added `docs/24_olist_dataset_acquisition_and_profile.md` and `docs/25_deployment_readiness_checklist.md`.
- Latest full test suite: 26 passed after the nine-table profiler changes. Actual Kaggle files remain unavailable in this isolated workspace; no real Olist profile metrics are claimed.


### Cross-source KPI correctness review (V5 change)

- Corrected Power BI order count to count fact rows at the declared composite source/order grain.
- Corrected Power BI unique-customer count to distinct `(source_id, customer_key)` pairs, excluding null customer keys.
- Cancellation measures now include both `cancelled` and `canceled` status spellings.
- Repeat-customer SQL now counts eligible orders only and retains source separation.
- Payment-outcome SQL now filters to the synthetic source and recorded `success`/`failed` outcomes; Olist payment records are not treated as authorisation outcomes.
- Validation: automated tests and source-level consistency checks are run for this package revision; no actual Olist business results are asserted.


### Dashboard scope correction (V5 change)

- Corrected the dashboard specification to state that Olist delivery-duration reporting is not implemented because delivery milestone timestamps are not retained in the current analytics fact.
- Added an explicit limitation and implementation prerequisites. No delivery KPI is claimed or inferred from incomplete fields.


### API integration audit (V6 change)

- Added API integration tests for the customer checkout-to-tracking lifecycle and administrator-authorized status progression.
- Added cross-customer tracking access isolation coverage.
- Added invalid analytics source and pipeline-run pagination validation.
- Capped public pipeline run listing at 100 records per request.
- Validation result: 29 automated tests passed using FastAPI TestClient with SQLite.
- Pending environment verification: browser UI, PostgreSQL/Neon, Render deployment, and Power BI Desktop.


### Frontend robustness audit (V7 change)

- Hardened browser-persisted cart parsing against invalid or malformed localStorage values.
- Escaped category slugs and dynamic dashboard chart/pipeline labels before HTML rendering.
- Added checkout in-flight submit protection and recovery on failed requests.
- Added four static frontend regression checks.
- Browser-based interaction, visual regression, accessibility and mobile viewport testing remain pending.


### Application security hardening (V8 change)

- Token parsing now validates token length, signature, strict Base64 payload, claim types and expiry before loading the account.
- Password verification now rejects malformed stored hash values and unexpected salt/digest sizes.
- Pipeline run history now requires administrator access.
- Added baseline browser security response headers.
- Added six security regression tests. Full local suite: 39 tests passed.
- Pending before public production exposure: edge rate limiting, dependency audit, HTTPS/managed-secret verification, secure cookie/session architecture review, CSP design, penetration test and operational backup/access review.


### Database migration reliability (V9 change)

- Alembic now runs through the configured application engine connection.
- Legacy schema adoption is guarded by a full metadata comparison; partial and mismatched unversioned databases are rejected rather than guessed.
- Added isolated migration tests for fresh setup, legacy adoption/data retention, fail-closed partial/mismatch handling and repeated-upgrade idempotency.
- Added production deployment preflight tests and a database migration/recovery runbook.
- Pending: live Neon/PostgreSQL and MySQL 8 migration validation, provider backup/restore drill, and hosted startup verification.

- V9 verification: full local suite **46 passed**; extracted ZIP integrity passed; extracted-package migration/preflight subset passed.


### Analytical reconciliation and reporting audit (V10 change)

- Defined a canonical metric inclusion rule across API, SQL and DAX: exclude `cancelled`, `canceled` and `payment_failed` from eligible item value/AOV denominator; retain all rows in order count; cancellation rate counts both cancellation spellings.
- Added source-aware currency and value-basis metadata to API and MySQL reporting views; added a Power BI currency measure.
- Dashboard now labels eligible item order value explicitly and displays monetary precision to two decimal places.
- Added controlled cross-source reconciliation tests, including duplicate customer identifiers across sources and mixed order outcomes.
- Added `docs/27_analytical_reconciliation_and_reporting_audit.md`.
- Pending external validation: live MySQL 8 view execution, Power BI Desktop measure evaluation and real Olist ingestion.

- V10 verification: full local suite **49 passed**; `compileall` passed. MySQL 8 and Power BI Desktop runtime verification remain pending.


### Incremental ETL reliability and recovery audit (V11 change)

- Replaced timestamp-only extraction boundary with composite `(updated_at, id)` cursor to prevent same-timestamp records being skipped.
- Preserved compatibility with existing timestamp-only watermark values; legacy resume uses ID zero and may safely reprocess prior tied rows.
- Added regression tests for tied timestamps, legacy cursor compatibility, failed-run rollback and successful retry.
- Updated ETL specification and QA report.
- External multi-worker concurrency/locking and live PostgreSQL transaction behaviour remain pending environment validation.

- V11 verification: full local suite **52 passed**; `compileall` passed. Extracted package will be checked before release. Live multi-worker/PostgreSQL concurrency remains unverified.


### Data quality intelligence and lineage audit (V12 change)

- Extended the administrator operations API with full-history quality issue aggregates by severity, source and rule, while retaining the latest 20 issue details as a separate feed.
- Added exact order-grain reconciliation between retained raw order snapshots and analytics facts using source ID and order key; unmatched counts use database outer joins.
- Added explicit provenance scope and coverage semantics. This does not claim full Olist source-row retention or field-level lineage.
- Added administrator authorization and aggregate/reconciliation integration coverage.
- Pending: dashboard presentation of these new aggregate fields, real Olist reconciliation after local dataset acquisition, and live PostgreSQL/MySQL validation.


### Automated monitoring and alert evaluation (V13 change)

- Added configurable 24-hour monitoring rules for repeated pipeline failures, per-run rejection rate, recurring source/rule incidents and stale successful refreshes.
- Exposed alert evaluations through the administrator-only operations API and rendered an active-alert panel in the dashboard.
- Added explicit threshold settings and a delivery limitation disclosure. The current implementation evaluates on dashboard/API refresh; it does not persist alert states or send external notifications.
- Added tests for alert conditions, stale/old data handling, zero-read runs, authorization and safe dynamic rendering.
- Pending: browser visual QA, external notification integration, unattended worker scheduling, and hosted database verification.


### Automated business reporting (V14 change)

- Added a shared reporting service for source-separated business performance reports.
- Added administrator-only JSON and CSV report endpoints with inclusive date ranges and source validation.
- Added dashboard date controls, report preview and authenticated CSV download.
- Added a CLI generator that writes JSON and CSV artifacts and can be scheduled using the host OS scheduler.
- Reports include KPI definitions, monthly trends, top categories, quality issue event counts, pipeline run status counts and deterministic observations.
- Explicitly retained INR/BRL separation and labelled item order value as neither accounting revenue nor profit.
- Pending: actual scheduled host execution, deployment database testing and browser visual verification.

### V15 release-readiness changes (2026-12-03)

- Split public read-only analytics (`/dashboard`) from administrator console (`/admin`). Public dashboard uses only aggregate read APIs; admin controls remain protected.
- Added persisted daily/weekly synthetic transaction schedule configuration and run history.
- Selected Upstash QStash Free after checking cold-start compatibility, signed delivery, retry support and free-tier response limits. Added current/next signing-key verification, schedule synchronization script, bounded batch limit and day/week/order idempotency.
- Added local Olist acquisition/profile/Neon ingestion workflow, SHA-256 source manifest, compressed exact CSV archive in PostgreSQL and archive restore/verification script.
- Hosted Olist upload endpoint now refuses production execution against Render's ephemeral filesystem.
- Added Playwright live-browser smoke script and Chromium mocked-API visual evidence for desktop/mobile layouts.
- Pending owner actions: GitHub repository authorization, Render + Neon setup, QStash account/signing keys/schedule, Kaggle dataset download/licence acceptance, full Olist import, live browser checks and public deployment evidence.
- V15 is not marked final handover until these live checks pass.
