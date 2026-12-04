# V21 execution and troubleshooting reference

## Run locally

1. Install the project dependencies from `requirements.txt` in a Python environment.
2. Configure a local SQLite `DATABASE_URL`, a unique `APP_SECRET` and administrator credentials. Do not use production credentials for local tests.
3. Start the app with `python -m uvicorn app.main:app --reload` and open `/` for the marketplace.
4. Open `/dashboard` for **Data to Decisions**. Select a dataset, review its KPI snapshot and workflow evidence, then set dates and generate a report or CSV.
5. Open `/admin`, sign in as an administrator, and use Marketplace management for orders, products/inventory, sellers, customers or payments. Use the controlled batch and incremental pipeline actions when needed.

## Troubleshooting

- **Data to Decisions has no facts for a source:** confirm the selected source and whether its initial ingestion/seed step has been completed. A zero result is shown as zero; it is not treated as evidence that records exist.
- **No workflow run is shown:** no source-specific pipeline run was recorded. A run can be triggered only by an administrator from `/admin`.
- **Snapshot coverage is below 100%:** inspect the selected source’s lineage counts. Coverage matches order-level snapshots to analytical facts; it is not field-level lineage.
- **Recorded quality events are non-zero:** these are historical issue events and do not mean every issue is currently open. The public page intentionally omits affected record keys.
- **A report is rejected:** use start date on or before end date and keep the range within 366 days. Reports process one source at a time and do not mix INR and BRL.
- **Admin orders appear incomplete:** the order list is capped at the latest 300 records. The summary counts cover the full table; they do not mean all historical order rows are rendered in the browser.
- **Admin refresh takes time:** only the selected management tab loads; other lists are fetched when opened. There is no background polling loop.
- **Render memory or Neon transfer rises during Olist ingestion:** the older CSV ingestion path still uses dataframes and preloads existing target keys. Avoid repeated historical ingestion and check database usage before retrying.
- **Hosted pages look unchanged:** `render.yaml` has auto-deploy disabled. Confirm the intended V21 code is deployed before testing hosted pages.

## Operational boundaries

Data to Decisions is a public read-only workflow and analytics view. It returns aggregate source metrics, latest run counters, quality-event counts and lineage counts; it exposes no customer records or record-level issue details. It does not trigger ingestion, batch generation or the pipeline.

Marketplace administration remains authenticated and operational. Synthetic batches are manually triggered and capped at 250; incremental processing is manually triggered and capped at 100 orders per run. Reports are generated on demand and are not persisted as report-history rows.
