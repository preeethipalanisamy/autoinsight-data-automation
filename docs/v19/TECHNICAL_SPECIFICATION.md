# AutoInsight V19 — Technical Specification

## Functional scope
- Marketplace customer registration, login, product browsing, cart, simulated checkout, order history, order tracking and eligible cancellation.
- Administrator management of products, inventory, sellers, customers, orders and payments.
- Source-separated business analytics, pipeline observability, data-quality monitoring, lineage reconciliation, business reports and analyst briefing.

## KPI definitions
- **Orders**: distinct analytical order facts for the selected source.
- **Eligible orders**: orders whose status is not cancelled/canceled or payment_failed.
- **Eligible item order value**: sum of order-level item values for eligible orders. This is not accounting revenue.
- **Average order value**: eligible item order value divided by eligible order count.
- **Unique customers**: distinct non-null customer keys in analytical facts.
- **Cancellation rate**: cancelled order count divided by all selected-source analytical order facts.
- **Low-stock SKU**: inventory quantity at or below configured reorder level.

## Source rules
- `AUTOINSIGHT_SYNTHETIC`: live simulated marketplace activity; INR.
- `AUTOINSIGHT_HISTORICAL`: separate pre-generated synthetic historical source; INR.
- `OLIST_HISTORICAL`: legacy historical Brazilian marketplace source; BRL, retained separately and not blended with synthetic marketplace activity.

## Data-quality rules in the pipeline
- Reject orders without line items.
- Reject negative monetary amounts.
- Preserve issue rule code, severity, affected record key and pipeline run association.
- Do not silently treat rejected rows as successful analytical facts.

## Analyst communication rules
- Every observation must be supported by a returned aggregate or recorded issue count.
- Recommendations are review prompts, not automated decisions.
- Clearly label source, currency, date range and value basis.
- Do not report conversion without visitor/session data.
- Do not report profit or margin without cost and expense data.
- Do not call simulated transactions actual commercial activity.

## API changes
- `GET /api/admin/dashboard` defaults to `AUTOINSIGHT_SYNTHETIC`.
- The response includes `analyst_briefing` with `headline`, `observations`, `recommended_actions`, `basis` and `limitations`.
- `POST /api/admin/simulator/batch` continues to return `requested` and `created` separately.
- `POST /api/admin/pipeline/run` remains administrator-only and uses non-destructive idempotent upserts.

## Data preservation
No V19 migration drops or truncates existing operational or analytical data. The ETL reconciliation logic is designed to fill missing raw/fact representations and update existing facts safely.


## Operational profiling checks
The admin profile performs SQL-side counts for orders without line items, negative order totals, orders without payment records, failed payment records, and products without inventory records. A missing payment record is explicitly a review signal rather than an automatic defect. These checks summarize current operational rows and do not export customer-level records.

## Dashboard navigation and loading
Public analytics is grouped into Overview, Sales & trends, and Product mix. Admin analytics is grouped into Overview, Pipeline, Data quality & lineage, and Business reports. Marketplace administration remains a separate workspace section. The current implementation switches visible sections client-side while retaining the combined API payload; this reduces page scrolling and avoids extra API requests, but it is not yet independent per-tab API lazy loading.
