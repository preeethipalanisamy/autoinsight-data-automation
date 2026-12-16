# Data Quality and Validation Specification

## 1. Quality dimensions

Completeness, uniqueness, validity, referential integrity, temporal consistency, monetary consistency, status consistency and source lineage are the target dimensions.

## 2. Implemented controls

| Rule | Trigger | Action |
|---|---|---|
| `ORDER_WITHOUT_ITEMS` | Synthetic order has no line items | Reject analytics fact and record error |
| `NEGATIVE_ORDER_VALUE` | Negative synthetic item/total amount | Reject analytics fact and record error |
| `ORDER_WITHOUT_LINE_ITEMS` | Olist order has no matched item rows | Reject that fact and record error |
| `MISSING_CUSTOMER_MAPPING` | Olist customer unique ID is unresolved | Retain order with null customer key; add warning |
| `INVALID_REVIEW_SCORE` | Olist review mean outside 1–5 | Add issue and exclude the invalid review score from the fact |
| `DUPLICATE_SOURCE_EVENT` | Controlled repeated source-key scenario | Log the simulated detection against an existing key; do not create a second fact |
| `MISSING_CUSTOMER_KEY` | Controlled missing-field scenario | Log a simulated validation rejection; do not create an analytics fact |
| `INVALID_NEGATIVE_AMOUNT` | Controlled negative-value scenario | Log a simulated validation rejection; analytics facts remain unchanged |
| `SIMULATED_STOCK_DEPLETION` | Stock-depletion scenario | Zero a product's available stock and record warning |
| `SIMULATED_PROCESSING_DELAY` | Delayed-processing scenario | Attach simulated delay event and quality warning |

The duplicate, missing-field and invalid-value scenario controls are controlled incident injections for demonstration and monitoring; they do not corrupt or insert malformed operational transactions. Olist duplicate source rows are actually dropped using their table-specific business keys during historical ingestion.

## 3. Application-level validations

- Positive order quantities, limited to 25 per line.
- Positive product prices at API creation.
- Active product validation.
- Inventory sufficiency check and conditional stock decrement.
- Unique email/SKU/order/payment/source-key constraints.
- Allowed payment methods and payment outcomes.
- Order transition state map.
- Customer/admin role enforcement.
- Idempotency replay must belong to the same customer.

## 4. Data quality issue structure

`data_quality_issues` stores pipeline run ID where available, source ID, severity, rule code, explanatory details, record key and created timestamp. The administrator operations API returns the latest 20 issue details and full-history aggregates by severity, source and rule. These aggregates count issue events, not distinct affected records. The scenario controls can generate safe simulated incidents without corrupting business facts.

## 5. Profiling Olist

After downloading the dataset, run `python scripts/profile_olist_dataset.py`. It writes `data/exports/olist_profile.json` for all nine expected CSVs: row/column counts, names, inferred dtypes, null counts, duplicate rows, duplicate business keys, null keys, date ranges, invalid date values, numeric ranges, negative monetary/numeric values, review-score range checks and six key referential-integrity checks. It also records the historical purchase period. The profiler uses the actual local data; the build package includes no fabricated profile metrics. Geolocation ZIP prefixes are not treated as unique keys because multiple coordinates can share a prefix.

## 6. Reconciliation

`analytics/analytics_queries.sql` contains an order-item-to-fact reconciliation query for synthetic records. The comparison is at order grain and checks item value and unit count. For Olist, profile and aggregate source tables before assessing row counts; customer, payment, review and item tables naturally have different grains.

## 7. Lineage monitoring\n\nThe administrator operations API includes an order-grain reconciliation between retained `orders` raw snapshots and analytics facts. It reports exact unmatched counts using the composite source/order key. This is partial order-level provenance only: it does not represent complete Olist source-table retention or field-level lineage. See `docs/28_data_quality_intelligence_and_lineage.md` for field definitions and interpretation.\n\n## 8. Recovery approach

Correct source/configuration problems, keep the raw source files unchanged, rerun the pipeline and confirm inserted/updated/rejected counts. Rebuild the local SQLite database only after backing it up; do not delete raw source files or issue history as a first-line troubleshooting measure.
