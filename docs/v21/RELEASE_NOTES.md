# AutoInsight V21 — Marketplace refresh and Data to Decisions

## What changed

- Reworked the marketplace landing page with a brighter multi-colour palette, clearer collection hierarchy and stronger product-card and purchase actions. Visual cues follow common commerce patterns such as prominent product imagery, scannable pricing, clear shopping actions and a consistent accent system; the implementation remains original and uses the existing CSS and product assets.
- Replaced the limited public analytics view with **Data to Decisions**. The read-only page includes a source-specific business snapshot, trend and category views, a six-stage workflow map (source, collect, clean/prepare, validate, analyse, report), source-level pipeline evidence, lineage coverage, aggregate quality-event counts and a report/CSV workflow.
- Added public, source-specific report and CSV endpoints. Reports enforce a maximum 366-day range and calculate KPIs, monthly trends and category totals with SQL aggregates rather than loading all fact rows into application memory.
- Simplified the administrator page to marketplace operations: compact operational counts, on-demand orders/products/sellers/customers/payments management, a bounded synthetic-batch control and the incremental pipeline control. Analytical charts, quality views and report controls no longer appear in admin.
- Changed admin list loading to occur by selected tab instead of downloading every list on login. Removed recurring admin dashboard polling; refreshes are user-triggered.
- Added source-scoped workflow metrics from SQL aggregates. Public workflow output contains counts and latest run metrics only; it does not include order-level records, customer details or quality-issue record keys.
- Preserved the existing incremental synthetic pipeline cap of 100 orders per run, timestamp/ID cursor, SQL-side analytics aggregation, one-worker Render configuration and low connection pool.

## Resource and service constraints

- No paid API, paid service, runtime dependency, schema migration, worker or new persistent report store was added.
- Public report date ranges are capped at 366 days, and report summaries use database-side grouping and aggregation.
- Admin marketplace totals use one SQL statement of scalar counts. Management records load only when the user opens the relevant admin tab.
- The legacy Olist file ingestion remains a separate local workflow that uses pandas dataframes and preloads target keys. V21 does not invoke or expand that ingestion path.
- Actual Neon egress, Render peak memory and hosted browser behavior require live deployment checks and are not claimed as verified.

## Design references

Design choices were informed by commerce guidance on product imagery, scannable product details, prominent shopping actions, and consistent, legible colour systems: [Shopify product-page guidance](https://www.shopify.com/blog/product-page) and [Shopify theme design best practices](https://shopify.dev/docs/storefronts/themes/best-practices/design). AutoInsight uses its own layout, colours and copy.

## Validation

See `TEST_VALIDATION.md` for the exact local checks and observed results.
