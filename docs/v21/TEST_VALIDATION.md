# V21.1 test and resource validation

## Local checks completed

- Broad application run across lifecycle, V21 analytics, report aggregation, API integration, admin/public separation, release regressions, network-efficiency checks and pipeline behavior: **51 passed, 2 failed** because of stale test expectations (the old sign-out selector and archived Olist overview row). Both assertions were corrected; affected and related tests were rerun: **10 passed**.
- Final focused command `python -m pytest tests/test_order_fulfillment_profiles.py tests/test_v21_data_intelligence_studio.py tests/test_v20_release_regressions.py` — **16 passed** with one Starlette/AnyIO deprecation warning (43.51 seconds).
- `python -m compileall -q app tests migrations` — passed.
- `node --check app/static/dashboard.js` and `node --check app/static/public-dashboard.js` — passed.
- `git diff --check` — passed.

## Migration test limitation

The Alembic migration-safety tests could not be run: Alembic is listed in `requirements.txt` but is not installed in this verification environment, and package download attempts failed because network access was unavailable. The new migration adds seller/product profile columns and a nullable indexed order due-time column; it leaves existing orders unscheduled. Apply and verify the migration in the target environment before enabling QStash.

## Resource-oriented review

- The QStash lifecycle endpoint selects only due orders, orders by the due timestamp, and caps each request at 40 orders. It does not start an always-on worker.
- Seller service profiles, product handling profiles, category and quantity determine stable simulated timing. The due timestamp is persisted so each stage waits independently; the next status does not advance until that due time.
- Historical analytics use the compact source counts and SQL-grouped reports. The default date window now covers the historical seed's full year. No live Neon database was available to confirm that the expected rows are present there.
- Olist is removed from the public analytics selector, overview and public report endpoints. Its ingestion/archive data and admin-only archival code are not deleted.
- No paid service/API or new runtime dependency was added. The signed QStash integration remains opt-in.

## Deployment checks not performed locally

No Render deployment, Neon connection, live QStash schedule, browser session, hosted memory measurement, database-transfer measurement, or production verification was performed. After deploying, apply the migration, verify seller/product profiles and report counts, set the safe lifecycle order-ID boundary, configure the exact signed endpoint URL and QStash keys, enable one modest schedule, and observe stage transitions before relying on it.
