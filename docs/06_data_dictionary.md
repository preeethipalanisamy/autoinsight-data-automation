# Data Dictionary

## 1. Conventions

- `id`: internal surrogate primary key.
- `source_id`: source namespace (`AUTOINSIGHT_SYNTHETIC` or `OLIST_HISTORICAL`).
- `*_at`: timestamps stored as database datetime values and exposed in ISO text by the API.
- Monetary fields are `NUMERIC(12,2)` unless noted; Olist values are in Brazilian real (BRL), synthetic marketplace values are illustrative INR.
- `category_breakdown`: JSON object of category name to sum of item values within the order.

## 2. Key fields

| Table | Field | Meaning |
|---|---|---|
| customers | customer_code | Internal customer identifier |
| customers | email | Unique login email |
| customers | password_hash | PBKDF2-SHA256 password hash; never plaintext |
| customers | is_admin / is_active | Role and account state |
| sellers | seller_code / seller_name | Fictional seller identifier/name |
| categories | slug / name | Stable category key and display name |
| products | sku / name / price | Product business identifier, label and current unit price |
| products | category_id / seller_id | Product classification and seller foreign keys |
| inventory | quantity_available | Current synthetic stock quantity |
| inventory | reorder_level | Threshold for low-stock status |
| orders | order_code | Human-readable order identifier |
| orders | customer_id | Customer FK |
| orders | status | Current lifecycle state |
| orders | total_amount | Sum of order-line value; no shipping/tax |
| orders | source_id | Business source namespace |
| orders | idempotency_key | Unique request replay protection, nullable |
| order_items | quantity / unit_price / line_total | Order line quantity and captured price at checkout |
| payments | method / amount / status | Simulated payment details |
| order_status_history | from_status / to_status / note | Auditable lifecycle transition |
| fulfillment_events | event_type / location | Operational event and simulated location label |
| analytics_order_facts | source_order_id | Original source order identifier |
| analytics_order_facts | customer_key | Source-native customer identifier; not cross-source join key |
| analytics_order_facts | order_value | Item value, excluding cancelled/payment-failed orders in eligible-value KPI |
| analytics_order_facts | payment_status / payment_value | Recorded payment label and total payment amount |
| analytics_order_facts | review_score | Olist average order review score; null for synthetic orders |
| analytics_order_facts | item_count | Total units/line count as populated by source transformation; Olist loader currently counts item rows, synthetic facts sum quantities |
| analytics_order_facts | order_timestamp | Source order purchase/creation time |
| analytics_order_facts | source_updated_at | Change timestamp used by incremental extraction for synthetic source |
| pipeline_runs | records_read/loaded/updated/rejected | Processing measures; loaded means inserted, updated means matched existing fact |
| pipeline_watermarks | last_value | ISO timestamp watermark for the named incremental pipeline |
| raw_source_records | entity_name/source_key/payload | Selected raw event snapshot and lineage fields |
| data_quality_issues | rule_code/severity/details/record_key | Data-quality issue metadata |

## 3. Olist source columns used

| CSV | Columns used | Purpose |
|---|---|---|
| `olist_orders_dataset.csv` | `order_id`, `customer_id`, `order_status`, `order_purchase_timestamp` | Order grain, status and timestamp |
| `olist_order_items_dataset.csv` | `order_id`, `product_id`, `seller_id`, `price` | Item value, item count and category breakdown |
| `olist_customers_dataset.csv` | `customer_id`, `customer_unique_id` | Repeat-customer identifier |
| `olist_order_payments_dataset.csv` | `order_id`, `payment_value`, `payment_type` | Recorded payment total and existence |
| `olist_products_dataset.csv` | `product_id`, `product_category_name` | Category mapping |
| `olist_sellers_dataset.csv` | `seller_id` | Source seller reference file; detailed seller profile is not projected into the first fact model |
| `olist_order_reviews_dataset.csv` | `order_id`, `review_score` | Average review score per order |
| `product_category_name_translation.csv` | category source name, English name | Optional translation to English |

The geolocation file is not loaded in this version. Exact row counts, null rates, duplicate keys and date bounds must be read from the user's locally downloaded dataset by `scripts/profile_olist_dataset.py`; no raw Olist files were available in this build session.

## 4. Semantic cautions

`order_value` means order-item value, not recognized accounting revenue. Olist item `price` excludes freight; payment amount can include different source components and is not substituted for item value. Olist payment type/method is not an authorization success flag. A source-specific customer identifier is not globally unique across the two datasets. Historical timestamps are not live timestamps.
