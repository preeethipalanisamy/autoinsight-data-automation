# KPI and Business Metric Dictionary

All metrics must be filtered by `source_id`. Currency and business context differ between Olist (BRL historical) and AutoInsight Market (synthetic INR).

| KPI | Definition / formula | Required fields | Important limitation |
|---|---|---|---|
| Order count | Count of fact rows; the fact grain is one row per `(source_id, source_order_id)` | source ID, source order ID | Do not distinct-count `source_order_id` alone across sources because identifiers are source-scoped |
| Eligible item order value | Sum of `order_value` where status is not `cancelled` or `payment_failed` | order value, status | Not recognised accounting revenue; excludes shipping/tax/discounts |
| Average order value | Eligible item order value ÷ count of eligible orders (status not cancelled or payment_failed) | same | The implemented denominator is eligible orders only; failed/cancelled orders are excluded from both numerator and denominator |
| Unique customers | Distinct non-null `(source_id, customer_key)` pairs | source ID, customer key | Customer IDs are source-scoped; when combining sources, include `source_id` in the distinct key. Olist uses `customer_unique_id` |
| New vs repeat | First/second-or-later eligible order per customer ordered by timestamp | source ID, customer key, timestamp, status | Exclude cancelled, canceled and payment-failed orders; state the observation window and group by source |
| Orders per identified customer | Source order count ÷ distinct identified customers | customer key | Null customer identifiers excluded from customer count |
| Category item value | Sum per-category item value from `category_breakdown` | category breakdown | Olist based on `price`; synthetic based on captured line totals |
| Cancellation rate | Cancelled order count ÷ all order count × 100 | status | Use same source and time window in numerator/denominator |
| Synthetic payment failure rate | Failed payment attempts ÷ (success + failed) × 100 | payment status | Only meaningful for AutoInsight simulated attempts |
| Olist payment recorded value | Sum `payment_value` | payment value | Not equivalent to successful authorisation or item value |
| Product units ordered | Sum order-item quantity | order item quantity | Available for synthetic transactional tables; Olist item loader currently stores item-row count in `item_count` |
| Low-stock SKUs | Count of inventory rows where available quantity ≤ reorder level | current inventory | Current synthetic operational state, not historical Olist inventory |
| Processing duration | Latest pipeline end-start | pipeline run timestamps | Local runtime measure |
| Records rejected | ETL validation failures | pipeline run counters | Should be interpreted with total records read |
| Last successful refresh | Maximum successful pipeline finish timestamp | pipeline runs | A local app must be running for scheduled refresh |

## KPI implementation references

- Python: `app/services/analytics.py`
- ETL: `app/services/pipeline.py`
- MySQL views: `database/mysql_analytics_views.sql`
- SQL analysis: `analytics/analytics_queries.sql`
- Power BI measures: `dashboards/powerbi_measures.dax`

## Currency and accounting guardrails

Do not add INR and BRL amounts together. Do not call item order value gross profit, net revenue or accounting revenue. Olist payment amount can differ from item price because payment components and freight/other order charges are separate. Payment method presence in the Olist file does not prove payment authorization success.


## Cross-source aggregation implementation note

The analytical fact table has a composite uniqueness rule on `(source_id, source_order_id)`. Power BI therefore counts fact rows for order count and counts distinct `(source_id, customer_key)` pairs for unique customers. A distinct count of either identifier by itself can merge unrelated identifiers from different sources. The repeat-customer SQL uses eligible orders only and groups by both source and customer key. Payment outcome reporting is restricted to the synthetic source because Olist payment records do not represent authorisation success/failure.


## Reporting metadata and display precision

The analytics overview API returns `currency_code` and `value_basis` for each source, including sources with no loaded facts. The MySQL summary, monthly trend and category views expose the same metadata. Power BI includes a `Currency Code` measure for source-aware labels.

- `AUTOINSIGHT_SYNTHETIC` is displayed as INR (simulated INR-like values).
- `OLIST_HISTORICAL` is displayed as BRL (historical Brazilian real values).
- `value_basis` is `eligible_item_order_value`: cancelled/canceled and payment-failed orders are excluded from item value and the eligible-order AOV denominator.
- Dashboard currency values display two decimal places so stored monetary precision is not hidden by whole-unit rounding.
- Currency formatting is not currency conversion. Cross-source amounts must never be summed or compared as though they shared a currency.
