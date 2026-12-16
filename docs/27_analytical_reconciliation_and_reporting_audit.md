# Analytical Reconciliation and Reporting Audit

## 1. Audit objective

Verify that AutoInsight's Python analytics API, MySQL reporting views, Power BI measures and dashboard labels describe the same business metrics, preserve source boundaries and communicate monetary units correctly.

## 2. Canonical metric definitions

The analytics fact grain is one row per `(source_id, source_order_id)`.

| Metric | Canonical rule |
|---|---|
| Order count | Count every fact row, including cancelled and payment-failed orders |
| Eligible item order value | Sum item value excluding `cancelled`, `canceled` and `payment_failed` |
| Eligible order count | Count rows excluding those same three statuses |
| Average order value | Eligible item order value divided by eligible order count |
| Unique customers | Count non-null customer identifiers within each source |
| Cancellation rate | `cancelled` or `canceled` rows divided by all order rows |
| Category item value | Sum the per-order category breakdown for eligible orders |
| Monthly trend volume | Count all order rows for the month |
| Monthly trend value | Sum eligible item order value for the month |

The term *eligible* here is an analytical inclusion rule, not a claim that an order is paid accounting revenue. Item order value excludes shipping, tax and other non-item components.

## 3. Source and currency boundaries

| Source | Currency code | Provenance |
|---|---|---|
| `AUTOINSIGHT_SYNTHETIC` | INR | Generated AutoInsight Market simulation |
| `OLIST_HISTORICAL` | BRL | Historical public marketplace dataset |

The overview API now returns `currency_code` and `value_basis` for each source even when the source has no rows. The MySQL summary, monthly trend and category views expose equivalent metadata. Power BI includes a `Currency Code` measure.

Dashboard currency formatting now displays two decimal places rather than rounding monetary measures to whole units. This is display formatting only; it does not convert currency or make the two source values additive.

## 4. Implementation alignment

- Python overview, monthly trends and category performance apply the same three excluded statuses.
- MySQL summary and monthly views use the same status rule.
- MySQL category view excludes the same statuses and expands the order-level JSON category allocation.
- Power BI eligible value and eligible order count use the same status set.
- Power BI customer counting retains the composite `(source_id, customer_key)` identity.
- Synthetic payment success/failure measures remain source-restricted; Olist payment records are not interpreted as authorisation outcomes.
- The dashboard KPI labels now say **Eligible item order value** and **Average order value**, and source currency is taken from API metadata.

## 5. Automated reconciliation evidence

`tests/test_analytics_consistency.py` creates a controlled in-memory fixture containing:
- Both sources with an intentionally identical customer key.
- Paid/delivered, cancelled, alternate-spelling `canceled`, and payment-failed statuses.
- Multiple categories within one eligible order.
- Monetary values with cents.

The test verifies order counts, eligible order counts, item value, AOV, unique customers, cancellation rate, monthly trend values, category contributions and currency metadata. A second test verifies metadata exists for empty sources. A third checks that the SQL, DAX and frontend assets retain the shared eligibility and currency conventions.

The fixture is synthetic test data. It validates calculation behaviour, not real business findings.

## 6. Limitations and remaining verification

- MySQL views have not been executed against a live MySQL 8 server in this environment.
- Power BI DAX has not been evaluated in Power BI Desktop; no `.pbix` is claimed.
- Olist source data has not been downloaded here, so no actual Olist business findings are asserted.
- The API currently materializes all facts in Python for overview/trend/category calculations. This is acceptable for the current demonstration scale but should be replaced with database-side aggregation and pagination before large-scale deployment.
- Monthly trend chart bars use independent relative scales for order volume and item value. They are comparative shapes, not a shared-axis quantitative comparison.

## 7. Release decision

The source-level semantic checks and automated in-memory reconciliation tests pass. The analytical layer is internally aligned for the tested definitions. External database and Power BI execution remain owner-environment verification tasks.
