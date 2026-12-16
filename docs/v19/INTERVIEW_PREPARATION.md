# AutoInsight V19 — Interview Preparation Handbook

## 1. Explain the project in one minute
AutoInsight is a marketplace-backed analytics system. It generates synthetic customer orders, payments and inventory movements, then moves operational orders through a controlled ETL pipeline into raw and analytical layers. It provides business KPIs, trends, category performance, data-quality monitoring, lineage reconciliation, business reports and plain-language recommendations. The architecture uses FastAPI, SQLAlchemy, PostgreSQL/Neon, static JavaScript dashboards and Render.

## 2. Why separate operational and analytical data?
Operational tables represent the current transactional workflow and enforce business operations such as payment status and stock. Analytical facts provide a stable, source-labelled grain for aggregation and reporting. Separation avoids making every dashboard query traverse transactional joins and supports quality and lineage controls.

## 3. Explain the late-arriving-record defect
V18 used `updated_at` as a composite high-water cursor. The synthetic batch generator rewrote `updated_at` to a simulated historical event time. When a batch arrived after the cursor had advanced, its timestamp could be older than the cursor and the row was skipped. V19 preserves the simulated business timestamp in `created_at`, keeps `updated_at` as the real change timestamp, and reconciles rows missing either a raw snapshot or an analytical fact. This avoids resetting the cursor and uses idempotent upserts.

## 4. Why keep both raw snapshots and analytical facts?
The raw snapshot is a compact record of the source order at ingestion time. The analytical fact is the transformed order-level representation used for business reporting. Comparing their keys supports order-level lineage and detects gaps. It is not full field-level lineage.

## 5. What does idempotency mean here?
The pipeline identifies a fact by source ID and source order ID. If the fact already exists, it updates the existing record; otherwise it inserts. Raw snapshots use source ID, entity name and source key. Re-running ETL should not create duplicate order facts.

## 6. How is data quality handled?
Orders without line items and negative monetary values are rejected and recorded with a rule code, severity, details and record key. Quality events remain inspectable rather than silently disappearing. Additional source profiling and quarantine capabilities should be added only with explicit validation rules and bounded storage.

## 7. Explain the main KPIs
Eligible item order value excludes cancelled and payment-failed orders. Average order value divides eligible item order value by eligible order count, not all orders. Cancellation rate is cancelled orders divided by all analytical orders for the selected source. None of these values should be called profit or accounting revenue.

## 8. How does the analyst briefing work?
It is deterministic rules-based commentary built from source-specific KPI aggregates, category performance, quality issue counts and low-stock counts. Each statement is tied to a measured value. It avoids unsupported conversion, margin, profit and forecast claims. The benefit is transparent communication; the limitation is that it is not a causal model or an AI agent.

## 9. Why are sources not combined?
AutoInsight synthetic marketplace activity is INR and belongs to a fictional operational workflow. Olist is historical Brazilian marketplace data in BRL. Combining them would produce misleading totals and currency comparisons. Each source remains separately labelled.

## 10. Why not store images in Neon?
Binary images inflate database storage and backups and are not analytical records. A CDN or object store is more appropriate. Neon should store a stable image URL and optional metadata, not image bytes.

## 11. How do you control free-tier resources?
Use one web worker, bounded extraction, narrow database queries, database-side aggregation, low-frequency polling, lazy loading where implemented, and external image hosting. Measure Render RSS and Neon compute/transfer rather than assuming the design is within quota.

## 12. What are the key limitations?
The marketplace is synthetic; simulated payment outcomes are not real payments. Conversion analysis needs session/visitor data. Profit needs costs and expenses. Forecasting needs validated time-series data and evaluation. Full production acceptance requires live PostgreSQL reconciliation, memory profiling, security checks and monitoring.

## 13. What would you improve next?
Introduce an explicit immutable ingestion sequence or reconciliation queue for higher-volume late arrivals, field-level lineage, configurable validation profiles, external product image hosting, fully lazy independent dashboard endpoints, cohort analysis after sufficient longitudinal customer data, and load-tested alert thresholds.
