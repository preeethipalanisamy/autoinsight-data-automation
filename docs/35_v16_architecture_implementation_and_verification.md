# V16 Architecture, Implementation and Verification

## 1. Release objective

V16 retires unattended synthetic transaction generation and addresses the V15 hosted-memory failure by replacing full-table ORM materialisation in the main analytics endpoints with database aggregation and bounded result processing.

## 2. Synthetic transaction operating model

- Real storefront activity remains event-driven. Customer registration, checkout attempts, payment outcomes, order changes and inventory updates are persisted as activity occurs.
- Synthetic transaction batches are created only after an authenticated administrator explicitly triggers generation.
- The administrator chooses a daily, weekly or monthly simulated date window, a start date, a batch size (1–250), payment failure rate and cancellation rate.
- The selected period controls simulated event timestamps; it is not a recurring schedule.
- Every generated transaction remains tagged `AUTOINSIGHT_SYNTHETIC`. Synthetic outcomes must not be described as genuine customer behaviour.
- Continuous in-process simulator start and the legacy QStash synthetic-transaction endpoint return HTTP 410. The old QStash sync utility exits with a retirement notice. Existing historical scheduler tables are retained for backward-compatible database safety; V16 does not use them to generate transactions.
- Controlled scenario execution remains an administrator-triggered operation and is capped at 250 records per request.

## 3. Memory-efficiency changes

- Overview KPI metrics are calculated with SQL `COUNT`, `SUM` and `COUNT(DISTINCT ...)` expressions.
- Monthly trend metrics are grouped and aggregated in SQL; PostgreSQL uses `to_char`, while SQLite test databases use `strftime`.
- Category breakdown JSON is processed from a SQL projection using `yield_per=500`; complete ORM fact objects are not loaded.
- Inventory KPIs are database counts rather than a full inventory-table materialisation.
- Operations retrieves product names only for the small set of displayed low-stock inventory records rather than loading the entire product catalogue.
- Manual synthetic generation is bounded to 250 transactions per request. The endpoint returns the actual period boundaries and outcome counts.
- Render remains configured with in-process scheduler and simulator disabled.

## 4. Admin and API changes

- Removed recurring schedule configuration/history from the administrator page.
- Replaced the previous batch controls with period, period-start and bounded batch-size controls.
- Removed automatic simulator start/pause controls.
- Admin login text no longer references a local `.env` file or internal setup documentation.
- Non-JSON API failures now report the HTTP status and indicate that the service may be restarting, rather than displaying only `Unexpected response`.
- Analytics source selection initializes from the actual selector value to avoid a mismatch between the visible source and API query.

## 5. Data and migration safety

No database migration is required for the V16 code changes. Existing Olist historical records and scheduler history are not deleted. Olist remains a distinct historical source and AutoInsight-generated records remain separately identified.

## 6. Local verification

The following checks were run during V16 preparation:

- Python compilation: `python -m compileall -q app scripts tests` — passed.
- All 77 automated tests passed when executed in three bounded groups to avoid a long-running single pytest process in this environment. The groups covered analytics/API/reporting/configuration/frontend/manual batches (26), marketplace/migrations/monitoring/Olist ingestion and profiling (28), and incremental pipeline/public-admin/QStash retirement/security (23).
- Manual batch tests cover daily/weekly/monthly date-window behavior, successful bounded generation, rejection of batch size 251 and invalid period names.
- Legacy recurring scheduler and continuous simulator endpoints are explicitly tested as retired.
- ZIP integrity and SHA-256 checksum verification passed. Python compilation, JavaScript syntax validation and editable package installation passed.

The complete automated test inventory has therefore passed across the three test invocations. Render/Neon live deployment, memory usage under the actual 512 MB instance, and browser acceptance against the hosted URL have not been verified by this local test run.

## 7. Operator workflow

1. Customers use the storefront normally; genuine application events are persisted as they happen.
2. Administrator opens `/admin` and authenticates.
3. Administrator selects Daily, Weekly or Monthly and optionally chooses a start date.
4. Administrator sets a batch size no greater than 250 and outcome rates, then clicks Generate batch.
5. The app persists synthetic records with timestamps in the selected simulated window.
6. Administrator triggers the ETL pipeline to process newly arrived source records.
7. Dashboard and reports refresh from the analytical facts.

## 8. Remaining acceptance work

- Run the full test suite and record the final count.
- Run the browser mock/live smoke checks after the final UI changes.
- Deploy V16 to Render only after the local release candidate passes.
- Confirm Render `/health`, `/ready`, analytics endpoints and administrator dashboard remain stable under the hosted memory limit.
- Confirm the new manual batch workflow against Neon and verify ETL loads its records with the correct synthetic source ID and simulated dates.
- Confirm no old QStash recurring schedule remains active in the external account. The V16 endpoint rejects old deliveries, but the operator should delete any pre-existing schedule from the QStash console or via the provider's account controls.
