# Data Quality Intelligence and Lineage

## 1. Purpose

This phase adds an administrator-facing summary of data quality incidents and a source-to-analytics order-grain reconciliation. It builds on the existing `data_quality_issues`, `raw_source_records`, `analytics_order_facts` and `pipeline_runs` tables without changing their schemas.

## 2. Administrator API

`GET /api/admin/operations` now includes:

- `quality_summary.total_issues`: all recorded quality incidents, not only the recent display window.
- `quality_summary.by_severity`: full-history issue counts grouped by severity.
- `quality_summary.by_source`: full-history issue counts grouped by source.
- `quality_summary.by_rule`: up to 25 most frequent source/rule/severity combinations.
- `quality_summary.displayed_recent_issue_count`: number of recent issue records included in the existing detail list (maximum 20).

The existing `quality_issues` array remains a recent-detail feed. It is intentionally not treated as the complete incident history. All summary data is behind the existing administrator dependency; unauthenticated and ordinary customer requests are rejected.

## 3. Order-grain lineage reconciliation

The API now returns `lineage_reconciliation`, grouped by source:

- `raw_order_snapshots`: count of retained raw records whose entity is `orders`.
- `analytics_facts`: count of analytical order facts.
- `facts_without_raw_snapshot`: analytical facts with no matching raw order snapshot.
- `raw_snapshots_without_fact`: raw order snapshots with no matching analytical fact.
- `coverage_percent`: percentage of analytical facts with a matching raw order snapshot; null when there are no facts.
- `provenance_scope`: explicit description of the retained evidence.

Matching uses the composite natural key `(source_id, source_order_id)` against `(source_id, entity_name='orders', source_key)`. The two unmatched counts are calculated with database outer joins, not inferred by subtracting aggregate totals.

## 4. Lineage limitations

This is order-level snapshot reconciliation, not full source-row lineage or field-level lineage.

- Synthetic ingestion retains a selected order snapshot (order code, status, total amount, timestamps and customer code).
- Olist ingestion retains selected order provenance (`order_id`, order status, customer ID and source filename). The source CSVs remain user-managed and are not copied wholesale into the application database.
- The Olist source tables have different grains (orders, items, payments, reviews, customers, products and sellers). This order-level comparison does not claim that every source row is represented by one order fact.
- A matching snapshot proves the presence of a retained order key, not that every fact attribute can be reconstructed from the stored payload.

## 5. Operational interpretation

Investigate non-zero unmatched counts before treating a refresh as fully reconciled. A fact without a raw snapshot may indicate incomplete provenance retention or an earlier ingestion path. A raw snapshot without a fact may indicate rejected, filtered or not-yet-processed source data. Use pipeline run status and quality issue details to investigate; do not automatically delete or rebuild records based only on these counts.

Quality issue aggregates are counts of recorded issue events, not necessarily counts of distinct affected business records. A single record may generate multiple rules, and repeat ingestion can create further issue events.

## 6. Verification

Automated integration coverage seeds a controlled test issue, one raw order snapshot and one matching fact; it checks the severity/rule summary, exact matching counts and the 100% test-fixture coverage result. It also verifies that anonymous and customer roles cannot read the administrator operations endpoint.

No actual Olist dataset profile, production quality rate, business finding or external deployment result is asserted by this documentation.
