# Database Design and ERD

## 1. Database strategy

One SQLAlchemy metadata model describes 15 tables. The local default is `data/autoinsight.db`; a MySQL 8 database is selected using `DATABASE_URL`. Operational records and analytics facts are logically separated within the database.

## 2. Entity relationship model

```mermaid
erDiagram
  CUSTOMERS ||--o{ ORDERS : places
  CATEGORIES ||--o{ PRODUCTS : groups
  SELLERS ||--o{ PRODUCTS : lists
  PRODUCTS ||--|| INVENTORY : stocks
  ORDERS ||--|{ ORDER_ITEMS : contains
  PRODUCTS ||--o{ ORDER_ITEMS : referenced_by
  ORDERS ||--o{ PAYMENTS : has
  ORDERS ||--o{ ORDER_STATUS_HISTORY : records
  ORDERS ||--o{ FULFILLMENT_EVENTS : records
  PIPELINE_RUNS ||--o{ DATA_QUALITY_ISSUES : raises
  ANALYTICS_ORDER_FACTS }o..o{ RAW_SOURCE_RECORDS : lineage_by_source_key
```

`analytics_order_facts` has a composite unique constraint on `source_id` and `source_order_id`; `raw_source_records` has a unique constraint on source/entity/source key. `pipeline_watermarks.pipeline_name` is unique. An idempotency key on operational orders is unique and nullable.

## 3. Table inventory

| Table | Grain | Purpose |
|---|---|---|
| customers | 1 row/customer | Account identity, hashed password, role and address locality |
| sellers | 1 row/seller | Fictional marketplace seller |
| categories | 1 row/category | Product taxonomy |
| products | 1 row/SKU | Catalogue item and seller/category links |
| inventory | 1 row/product | Current stock and reorder threshold |
| orders | 1 row/order | Header, customer, status, order value, source and idempotency |
| order_items | 1 row/order line | Product, quantity and line value |
| payments | 1 row/payment attempt | Simulated method, reference, amount and outcome |
| order_status_history | 1 row/status transition | Audit history |
| fulfillment_events | 1 row/fulfilment event | Payment/processing/shipping/delivery event |
| analytics_order_facts | 1 row/source order | Governed historical/synthetic order metrics |
| pipeline_runs | 1 row/execution | Processing volume, status and duration |
| pipeline_watermarks | 1 row/pipeline | Last successful extraction point |
| raw_source_records | 1 row/source entity key | JSON source snapshot/provenance |
| data_quality_issues | 1 row/issue | Rule, severity, record key and time |

## 4. Keys and constraints

- Surrogate integer primary keys for operational entities.
- Unique keys on customer email/code, seller code, category slug/name, SKU, order code, payment reference and inventory product ID.
- Foreign keys connect orders to customers; products to categories/sellers; inventory to products; order items to orders/products; payments and history/events to orders.
- Order item quantities must be positive.
- Product price is represented using `NUMERIC(12,2)`.
- Analytics category-value detail is stored as JSON, preserving exact category contributions within an order.

## 5. Indexing

Indexes are created on customer email/code, product SKU/name, order code/customer/status/create/update timestamp, order-item order ID, payment order ID, history/event order ID, fact source/customer/status/timestamp, pipeline status and raw source ID. These support the principal API and analytics filters.

## 6. Schema creation

`database/mysql_init.sql` creates the MySQL database. `app/models.py` is the single source of truth for tables. The application or `app.core.database.initialize_database()` creates tables. `database/mysql_analytics_views.sql` adds reporting views. `database/mysql_schema_reference.sql` is a dialect-rendered schema reference generated from the ORM models.
