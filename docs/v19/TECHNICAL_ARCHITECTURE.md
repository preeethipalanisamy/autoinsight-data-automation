# AutoInsight V19 — Technical Architecture

## System boundary
AutoInsight is a fictional marketplace and analytics demonstration. Orders, payment outcomes, sellers, customers and inventory are synthetic operational records. The analytics layer is separate from the operational marketplace and is populated by a governed ETL process.

## Runtime components
- **FastAPI**: REST API, authentication, marketplace and administrator routes.
- **SQLAlchemy**: ORM and database access.
- **Neon PostgreSQL**: managed persistent relational database. The application uses a pooled PostgreSQL connection URL in production.
- **Static HTML/CSS/JavaScript**: storefront, public analytics and restricted administrator console.
- **Render Free web service**: one Uvicorn worker; constrained memory environment.
- **Alembic**: schema migrations.

## Data flow
1. Customer actions create operational rows in `orders`, `order_items`, `payments`, `inventory`, and status/event tables.
2. Administrator-triggered batch generation creates synthetic orders with business event timestamps assigned to the selected simulation period.
3. `updated_at` remains the real record-change/ingestion timestamp; it must not be overwritten with the historical simulated event timestamp.
4. Incremental ETL reads a bounded page of synthetic orders, validates line items and monetary values, writes an order-level raw snapshot to `raw_source_records`, and upserts the governed row in `analytics_order_facts`.
5. Data-quality failures are recorded in `data_quality_issues`; pipeline execution metadata is recorded in `pipeline_runs`; the high-water cursor is stored in `pipeline_watermarks`.
6. Analytics queries calculate source-specific KPIs, trends, category mix, quality summaries and lineage reconciliation.
7. The analyst briefing converts supported aggregates into plain-language observations and review actions. It explicitly excludes unsupported conversion, profit, margin and forecast claims.

## ETL recovery design
The composite watermark remains a fast cursor for newly changed rows. The query also includes rows for which either the raw order snapshot or analytics fact is missing. This is a bounded, idempotent reconciliation path: existing fact and raw rows are updated rather than duplicated. The current extraction cap is 100 orders per invocation; additional backlog remains eligible for a later run.

This repairs late arrivals behind an already advanced watermark without resetting the watermark. A future high-volume implementation may add a dedicated reconciliation queue or explicit ingestion sequence, but should not increase unbounded polling.

## Resource controls
- Render Free has a 512 MB memory ceiling; target steady-state process memory below 400 MB, measured under representative load.
- One Uvicorn worker is retained to constrain process memory.
- ETL reads at most 100 orders per run and Olist ingestion selects only supported columns.
- Category allocations are aggregated in PostgreSQL for PostgreSQL deployments.
- Do not store product image binaries in Neon; use a CDN/object host and store only URLs once an image source is selected.
- Avoid unnecessary background jobs, frequent polling and duplicate data copies.
- Use the Neon pooled connection URL and review storage, compute and transfer usage after each meaningful release.

## Trust boundaries
- Admin APIs remain protected by server-side role verification.
- Public analytics is read-only and should not expose customer PII.
- Client-side role flags are never authorization evidence.
- Never place database credentials, signing keys, session tokens or password hashes in source control or screenshots.
