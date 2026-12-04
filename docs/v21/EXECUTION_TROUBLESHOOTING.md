# V21 execution and troubleshooting reference

## Run locally

1. Install the project dependencies from `requirements.txt` in a Python environment.
2. Configure a local SQLite `DATABASE_URL`, a unique `APP_SECRET` and administrator credentials. Do not use production credentials for local tests.
3. Start the app with `python -m uvicorn app.main:app --reload` and open `/` for the marketplace.
4. Open `/dashboard` for **Data to Decisions**. Select live simulated activity or historical simulation, review its KPI snapshot and workflow evidence, then generate a report or CSV. The initial report range covers the previous 366 calendar days so it includes the one-year synthetic history.
5. Open `/admin`, sign in as an administrator, and use Marketplace management for orders, products/inventory, sellers, customers or payments. Use the controlled batch and incremental pipeline actions when needed.

## Troubleshooting

- **Historical simulation has no facts:** the dashboard distinguishes raw snapshots from analytical facts. If both are zero, check the Neon database URL and whether `python scripts/seed_synthetic_history.py` was run against that database. The script is idempotent and inserts missing synthetic history in batches; never run it with production credentials unless that is the intended database.
- **Historical report looks empty:** report generation now defaults to a full 366-day window, matching the generated history span. Use the source-specific workflow view to compare stored snapshot and fact counts. A non-zero snapshot count with zero facts indicates an ingestion/seed mismatch that requires repair before reports can populate.
- **No workflow run is shown:** no source-specific pipeline run was recorded. A run can be triggered only by an administrator from `/admin`.
- **Snapshot coverage is below 100%:** inspect the selected source’s lineage counts. Coverage matches order-level snapshots to analytical facts; it is not field-level lineage.
- **Recorded quality events are non-zero:** these are historical issue events and do not mean every issue is currently open. The public page intentionally omits affected record keys.
- **A report is rejected:** use start date on or before end date and keep the range within 366 days. Reports process one source at a time. The archived Olist dataset is no longer selectable in public analytics.
- **Admin orders appear incomplete:** the order list is capped at the latest 300 records. The summary counts cover the full table; they do not mean all historical order rows are rendered in the browser.
- **Admin refresh takes time:** only the selected management tab loads; other lists are fetched when opened. There is no background polling loop.
- **Render memory or Neon transfer rises during Olist ingestion:** the older CSV ingestion path still uses dataframes and preloads existing target keys. Avoid repeated historical ingestion and check database usage before retrying.
- **Hosted pages look unchanged:** `render.yaml` has auto-deploy disabled. Confirm the intended V21 code is deployed before testing hosted pages.

## Operational boundaries

Data to Decisions is a public read-only workflow and analytics view. It returns aggregate source metrics, latest run counters, quality-event counts and lineage counts; it exposes no customer records or record-level issue details. It does not trigger ingestion, batch generation or the pipeline.

Marketplace administration remains authenticated and operational. Synthetic batches are manually triggered and capped at 250; incremental processing is manually triggered and capped at 100 orders per run. Reports are generated on demand and are not persisted as report-history rows.

## Simulated order fulfilment

Order automation is opt-in and runs through the signed `POST /api/scheduler/order-lifecycle` endpoint. For Render, apply the included schema migration first. Then read the current maximum `orders.id` from the intended Neon database, set `ORDER_LIFECYCLE_MIN_ORDER_ID` to that value, set `ORDER_LIFECYCLE_DESTINATION_URL` to the exact public endpoint URL, copy QStash current/next signing keys, set `ORDER_LIFECYCLE_ENABLED=true`, and create one QStash schedule to call the endpoint every 10 minutes. Keep the feature disabled until these values and the destination signature are verified. One 10-minute schedule makes 144 normal deliveries per day before retries; review the current provider plan and other QStash usage before enabling.

Orders store a next-stage due timestamp. The scheduler selects only due orders, in due-time order, and advances at most 40 per call. Existing orders keep a null due time after migration so history is not silently advanced; only new paid orders receive the simulated schedule. Seller service profiles (express, standard, economy), product handling profiles (standard, fragile, bulky, made to order), category, and quantity determine deterministic simulated intervals. Same-day shipment is possible for suitable combinations; delivery typically follows over multiple days. These are fictional estimates, not carrier promises. Render Free may sleep and restart, so the schedule can be delayed. Manual admin advancement remains available as an explicit override.
