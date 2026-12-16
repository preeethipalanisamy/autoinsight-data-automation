# Technical Architecture Specification

## 1. Architecture summary

AutoInsight is a local-first, single-deployable Python service with clear application, operational-storage, ingestion, transformation and analytics boundaries. It uses FastAPI for HTTP/API delivery and SQLAlchemy 2 for database portability. SQLite is the working default; MySQL 8 is the intended configured database option.

```mermaid
flowchart LR
  C[Customer Browser] --> UI[HTML / CSS / JavaScript]
  A[Administrator Browser] --> UI
  UI --> API[FastAPI API]
  API --> AUTH[Authentication & Authorization]
  API --> TX[Order / Payment / Inventory Services]
  TX --> OP[(Operational DB)]
  SIM[Batch / Timed Simulator] --> TX
  OP --> ETL[Incremental ETL]
  OLIST[Local Olist CSVs] --> ETL
  ETL --> RAW[(Raw Provenance)]
  ETL --> FACT[(Analytics Facts)]
  FACT --> KPI[KPI / SQL Views]
  KPI --> WEB[Operations Dashboard]
  KPI --> PBI[Power BI Desktop - optional]
  ETL --> MON[Pipeline Runs / DQ Issues]
```

## 2. Components

- **Storefront:** static HTML/CSS/JavaScript; catalogue, category filters, bag, authentication and checkout.
- **API:** FastAPI routes for storefront, customers, orders, administration, simulator, pipeline and analytics.
- **Domain services:** transaction lifecycle and ETL logic isolated in `app/services/`.
- **Operational database:** customers, sellers, categories, products, inventory, orders, order items, payments, status history and fulfilment events.
- **Raw/provenance layer:** source/event key, entity name, JSON payload and ingestion timestamp.
- **Staging layer:** Pandas DataFrames in the Olist loader; transformations aggregate child records to order grain before joining.
- **Analytics layer:** source/order unique facts plus a per-order category-value JSON mapping.
- **Monitoring:** pipeline runs, watermarks and quality issues.

## 3. Main technology choices

| Concern | Choice | Rationale |
|---|---|---|
| API | FastAPI | Typed request validation and OpenAPI endpoint catalogue |
| Persistence | SQLAlchemy 2 | Single ORM model set for SQLite and MySQL |
| Local database | SQLite | No database server required for the first run |
| Target database | MySQL 8 | Relational database relevant to analyst/developer roles |
| Historical processing | Pandas | CSV profiling, joins, aggregation and date parsing |
| Synthetic generation | Python `random` + curated catalogue | Reproducible, no network dependency |
| Scheduling | Standard-library daemon threads | No additional scheduler dependency; process-lifetime only |
| Frontend | HTML/CSS/JavaScript | Simple, fast local storefront and dashboard |
| Tests | pytest + FastAPI TestClient | API and workflow integration verification |

## 4. Runtime data flow

An order is committed to operational tables before ETL is run. The pipeline selects synthetic orders whose `updated_at` exceeds the stored watermark, builds a source-order fact, upserts by `(source_id, source_order_id)`, records a raw snapshot and advances the watermark to the maximum source update timestamp examined in the run; rejected rows remain in the quality log and need an explicit replay after correction. Failed/unhandled records must not advance the watermark past their recoverable point.

Olist data uses a separate batch path. Child rows are aggregated to order grain before joining to orders, preventing item/payment/review fan-out from multiplying the order value. Olist timestamps remain historical; they are not scheduled as a live source.

## 5. Deployment topology

Local topology: browser on `127.0.0.1:8000`, FastAPI process and SQLite file (or optional MySQL). Hosted target topology: Render FastAPI web service connected to Neon PostgreSQL. The repository now includes a Render blueprint, Psycopg 3 support and Alembic migrations; actual cloud deployment still requires owner account authorization and Neon credentials.

## 6. Design trade-offs

- SQLite enables immediate execution, but MySQL locking, collation and deployment behaviour require verification against an installed MySQL 8 server.
- The initial analytics grain is one source order per row; product-level synthetic analytics can be queried from operational order-item tables.
- Category values are retained as JSON per order to avoid inaccurate equal allocation across categories.
- The pipeline scheduler uses a local process thread. It is not a durable distributed job queue.
