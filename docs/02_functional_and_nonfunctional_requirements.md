# Functional and Non-Functional Requirements

## 1. Functional requirements

| ID | Requirement | Implemented evidence |
|---|---|---|
| FR-01 | Browse, search, filter and sort active products | `GET /api/products`; storefront |
| FR-02 | Register customers and authenticate users | `/api/auth/register`, `/api/auth/login` |
| FR-03 | Submit checkout with valid product IDs and quantities | `POST /api/orders` |
| FR-04 | Record simulated payment success/failure | `payments` table; checkout outcome selector |
| FR-05 | Prevent overselling with atomic stock decrement | Conditional SQL `UPDATE` during successful checkout |
| FR-06 | Prevent duplicate checkout submissions | Unique `idempotency_key`; customer ownership check |
| FR-07 | Restrict cancellations to pre-dispatch stages | `cancel_order` state rules; stock restoration |
| FR-08 | Record order status and fulfilment history | `order_status_history`, `fulfillment_events` |
| FR-09 | Generate synthetic transactions in batches | `POST /api/admin/simulator/batch` |
| FR-10 | Start/pause periodic synthetic activity | `/api/admin/simulator/start`, `/stop` |
| FR-11 | Run controlled operational/data-quality scenarios | `/api/admin/simulator/scenario` |
| FR-12 | Incrementally load changed synthetic orders | `/api/admin/pipeline/run`; watermark |
| FR-13 | Ingest Olist order-grain facts from local CSVs | `/api/admin/olist/ingest` |
| FR-14 | Keep source provenance and raw order snapshots | `raw_source_records`, `source_id` |
| FR-15 | Report source-separated KPIs/trends/categories | `/api/analytics/*` |
| FR-16 | Inspect pipeline runs and quality issues | `/api/admin/operations`, `/api/pipeline/runs` |
| FR-17 | Maintain products, catalogue availability and stock through the admin workspace | `/api/admin/products`, `/api/admin/inventory/{id}` |
| FR-18 | Manage sellers, customer access, orders and payment visibility | `/api/admin/customers`, `/sellers`, `/orders`, `/payments` |
| FR-19 | Reproduce environment using configuration | `.env.example`, `requirements.txt`, execution manual |
| FR-20 | Execute automated verification | `tests/` and pytest configuration |

## 2. Non-functional requirements

| ID | Requirement | Design/verification |
|---|---|---|
| NFR-01 | Local-first and no paid service dependency | FastAPI, SQLAlchemy, SQLite/MySQL, local static assets |
| NFR-02 | MySQL 8-compatible persistence | SQLAlchemy models and MySQL 8 driver/configuration; not runtime-tested here |
| NFR-03 | Secure password storage | PBKDF2-HMAC-SHA256 with per-user salt and 240,000 iterations |
| NFR-04 | Signed, expiring access tokens | HMAC-SHA256 token, 12-hour expiry |
| NFR-05 | Admin-only operational endpoints | Role dependency and 403 tests/inspection |
| NFR-06 | Data correctness | Constraints, input validation, transaction rules and ETL quality checks |
| NFR-07 | Idempotent incremental processing | Unique source/order key and watermark |
| NFR-08 | Traceable failures | Pipeline run and data-quality issue tables |
| NFR-09 | Explainable KPIs | Metric dictionary and SQL/DAX files |
| NFR-10 | Reproducible start-up | Local scripts; app creates database schema |
| NFR-11 | No secrets in repository | `.env` ignored; `.env.example` placeholders/demo values only |
| NFR-12 | Honest source separation | `AUTOINSIGHT_SYNTHETIC` / `OLIST_HISTORICAL` |

## 3. Known constraints

The automatic process runs only while the host application is running. The Olist data files are not bundled. Power BI Desktop is not available in the build environment; SQL views, DAX measures and connection instructions are provided instead of claiming a tested `.pbix` dashboard.
