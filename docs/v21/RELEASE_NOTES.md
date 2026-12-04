# AutoInsight V21.1 — Analytics, fulfilment and storefront corrections

## What changed

- Widened the default business report window to 366 calendar days, covering the one-year synthetic historical dataset. The workflow summary now makes the snapshot-versus-fact mismatch visible, and the latest-run label is source-specific. If both stored counts are zero in Neon, run the idempotent historical seed script against the intended database.
- Removed the Olist historical archive from the public analytics selector, overview, reports, and public source endpoints. Legacy Olist ingestion/archive code and its stored data are not deleted.
- Removed the decorative circle overlays from product-photo cards and product details; category labels remain readable without covering the photo.
- Added seller service profiles and product handling profiles, stored an indexed next-stage due timestamp on each new paid order, and added the corresponding Alembic migration. Deterministic simulated timing varies by seller profile, product profile, category, and quantity. The due-order query filters by due time before applying its 40-order cap, so not-yet-due orders do not occupy the batch.
- Added admin controls for seller service and product handling profiles. Existing marketplace records are assigned seeded profiles by the migration; future records can be configured in Marketplace management.
- Kept fulfilment automation disabled by default. The signed QStash endpoint now processes only due post-activation orders. `render.yaml` declares the required opt-in variables; an operator must set a safe order-ID boundary and create the external 10-minute QStash schedule.

- Reworked the marketplace landing page with a brighter multi-colour palette, clearer collection hierarchy and stronger product-card and purchase actions. Visual cues follow common commerce patterns such as prominent product imagery, scannable pricing, clear shopping actions and a consistent accent system; the implementation remains original and uses the existing CSS and product assets.
- Replaced the limited public analytics view with **Data to Decisions**. The read-only page includes a source-specific business snapshot, trend and category views, a six-stage workflow map (source, collect, clean/prepare, validate, analyse, report), source-level pipeline evidence, lineage coverage, aggregate quality-event counts and a report/CSV workflow.
- Added public, source-specific report and CSV endpoints. Reports enforce a maximum 366-day range and calculate KPIs, monthly trends and category totals with SQL aggregates rather than loading all fact rows into application memory.
- Simplified the administrator page to marketplace operations: compact operational counts, on-demand orders/products/sellers/customers/payments management, a bounded synthetic-batch control and the incremental pipeline control. Analytical charts, quality views and report controls no longer appear in admin.
- Changed admin list loading to occur by selected tab instead of downloading every list on login. Removed recurring admin dashboard polling; refreshes are user-triggered.
- Added source-scoped workflow metrics from SQL aggregates. Public workflow output contains counts and latest run metrics only; it does not include order-level records, customer details or quality-issue record keys.
- Preserved the existing incremental synthetic pipeline cap of 100 orders per run, timestamp/ID cursor, SQL-side analytics aggregation, one-worker Render configuration and low connection pool.

## Resource and service constraints

- No paid API, paid service, runtime dependency or background worker was added. One migration adds the fulfilment profiles and due-time index/column; it leaves existing orders unscheduled.
- Public report date ranges are capped at 366 days, and report summaries use database-side grouping and aggregation.
- Admin marketplace totals use one SQL statement of scalar counts. Management records load only when the user opens the relevant admin tab.
- The legacy Olist file ingestion remains a separate local workflow that uses pandas dataframes and preloads target keys. V21 does not invoke or expand that ingestion path.
- Actual Neon egress, Render peak memory and hosted browser behavior require live deployment checks and are not claimed as verified.

- Fulfilment timing is a transparent simulation policy, not a promise based on real seller SLA data, addresses or carrier tracking. The QStash schedule and Render variables require operator setup and have not been configured or verified in a live deployment.

## Design references

Design choices were informed by commerce guidance on product imagery, scannable product details, prominent shopping actions, and consistent, legible colour systems: [Shopify product-page guidance](https://www.shopify.com/blog/product-page) and [Shopify theme design best practices](https://shopify.dev/docs/storefronts/themes/best-practices/design). AutoInsight uses its own layout, colours and copy.

## Validation

See `TEST_VALIDATION.md` for the exact local checks and observed results.
