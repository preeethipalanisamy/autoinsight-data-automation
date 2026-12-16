# AutoInsight Market — Data Automation & Marketplace Intelligence

**Website:** [https://autoinsight-market.onrender.com](https://autoinsight-market.onrender.com)  
**Release:** V23.0.0  
**Data classification:** Synthetic marketplace simulation; no real payment or fulfillment activity

AutoInsight is an end-to-end analytics portfolio project built around a fictional e-commerce marketplace. It demonstrates how I approach the work of turning operational activity into governed, traceable, decision-ready information: define the business questions, model the transaction grain, validate records, process changes incrementally, establish KPI rules, and present results with their limitations visible.

The project combines a customer-facing storefront, an administrator operations area, an incremental data pipeline, and a read-only analytics experience. It is designed to demonstrate analytical judgment and engineering awareness together—not to imply that simulated activity represents a real business or that descriptive reporting is predictive AI.

## Project at a glance

| Area | Approach |
| --- | --- |
| Business setting | Fictional, multi-seller e-commerce marketplace with INR-denominated catalog prices |
| Active analytics source | `AUTOINSIGHT_SYNTHETIC` only |
| Transaction sources | Customer checkouts, manually generated Admin batches, and at most one synthetic order per 30-minute slot |
| Analytical grain | One governed fact per order, with category allocations and order-level lineage |
| Transform cadence | Admin batches process immediately; a signed QStash callback runs every 30 minutes for bounded order generation, lifecycle processing, and incremental analytics |
| Reporting | SQL-based order, value, monthly trend, category, quality, and pipeline measures |
| Deployment profile | FastAPI on Render, PostgreSQL on Neon, optional QStash schedule, one web worker |
| Interpretation | Descriptive analytics over synthetic data; not causal, forecast, or actual financial reporting |

## The analytical problem

An e-commerce interface produces operational records, but those records are not automatically useful for business decisions. They must be connected to a clear grain, checked for validity, reconciled to their source evidence, and aggregated using consistent metric definitions.

AutoInsight makes that workflow visible. It lets a reviewer follow an order from customer or Admin activity through its operational record, retained source snapshot, analytical fact, and dashboard/report output. It also keeps operational management in Admin and presents the public analytics area as a read-only decision workspace.

### Questions the analysis supports

- How many order facts were recorded, and how many qualify for eligible order-value reporting?
- What is eligible item order value and average order value for the selected synthetic source?
- How do order volume and eligible value move by month?
- Which product categories contribute the most eligible item order value?
- What cancellation and payment-failure activity is visible in the selected period?
- Do order facts reconcile to retained source snapshots?
- When did the incremental pipeline last run, and did it load, update, or reject records?
- How many SKUs are at or below their configured reorder points?

These are descriptive and operational questions. The project does not estimate profit because product cost and margin data are not modeled, and it does not infer causality or forecast future demand.

## End-to-end data workflow

```mermaid
flowchart LR
    C[Customer checkout] --> O[Operational orders, items, payments]
    A[Admin batch: 25–100 orders] --> O
    M[Admin: Run pipeline] --> P[Incremental pipeline]
    B[Admin batch completion] --> P
    Q[Hourly signed QStash callback] --> L[Advance due order stages]
    Q --> P
    O --> P
    P --> V[Validate and map order grain]
    V --> R[Retained raw order snapshots]
    V --> F[Analytics order facts]
    V --> W[Watermark and pipeline run history]
    V --> DQ[Recorded data-quality events]
    F --> SQL[SQL aggregates and date-scoped reports]
    R --> LIN[Snapshot-to-fact reconciliation]
    LIN --> PUB[Public Data to Decisions dashboard]
    SQL --> PUB
    W --> PUB
```

### 1. Collect operational activity

The storefront supports account registration, product browsing, and simulated checkout outcomes. A successful simulated payment records a paid order and reserves inventory. A declined payment is recorded as `payment_failed` and leaves stock unchanged. These are application simulations; no card, UPI, cash, payment processor, or real money is involved.

Administrators can generate a manually triggered batch with any whole-number size from 25 through 100. The API enforces the same bounds as the slider. Generated transactions use non-login synthetic customer profiles, active products with available stock, current timestamps, and configurable payment-failure, cancellation, and quality-training rates. Batch generation is not scheduled and is not available in public Analytics.

### 2. Preserve source evidence and build the analytical fact

The operational order tables remain the source of truth for marketplace activity. The incremental pipeline maps each order to an order-grain `analytics_order_facts` record and retains a compact `raw_source_records` snapshot for traceability. The analytical record carries the source ID, source order key, order and payment status, order value, item count, customer key, seller/category summaries, category value allocation, and relevant timestamps.

The active public source is `AUTOINSIGHT_SYNTHETIC`. AutoInsight Historical is not an active analytics source in this release. Legacy Olist archive material is outside the active public dashboard and remains separate from the synthetic marketplace.

### 3. Validate, reconcile, and record pipeline evidence

The pipeline checks that an order has line items and that order/item monetary values are non-negative. Rejected records produce source-scoped quality events rather than silently entering the governed fact layer. A batch can also emit optional `SIMULATED_*` quality-training warnings; those demonstrate the event-reporting workflow and do **not** corrupt an order or represent an ETL-detected defect in a deliberately damaged source row.

The pipeline uses a composite `(updated_at, id)` watermark and a uniqueness constraint on `(source_id, source_order_id)`. This supports repeatable upserts and avoids reloading the full order history on each run. It also reconciles missing fact/snapshot representations so late-arriving or partially missing records can be recovered. Each invocation reads no more than 100 orders and records run status, duration, counts, and error details.

### 4. Aggregate in SQL and report the definitions

The public dashboard reads a compact, source-scoped payload. Monthly trends, category allocations, and headline measures are calculated in SQL instead of transferring every fact row to the browser. Date-bounded reports include KPI definitions, observations, pipeline-run counts, and stated limitations. CSV output is available for the supported synthetic source and bounded reporting periods.

The dashboard’s workflow indicators compare order-level fact and raw-snapshot keys. This is order-level lineage and coverage—not column-level lineage or a full source-system audit trail.

### 5. Automate collection and order stages without a resident worker

Admin-generated batches run one incremental pipeline pass immediately after generation. On the hosted Render profile, in-process scheduling is disabled. A customer checkout is collected by the next 30-minute signed QStash callback; an administrator can also run the pipeline manually between callbacks. When enabled, each callback creates no more than one idempotent synthetic order for its UTC half-hour slot.

The same QStash callback checks due paid, processing, or shipped orders and advances at most 40 per request. Due times vary by seller service tier, product handling profile, category, and quantity. One callback runs every 30 minutes. It creates at most one idempotent synthetic order per slot, tops up only below-reorder inventory with a maximum of 20 units per SKU and a 3-day restock cooldown, processes up to 40 due transitions, and runs one incremental page capped at 100 orders. The callback verifies QStash signatures; continuous generation remains disabled until explicitly enabled in Render.

## KPI definitions and interpretation

| Measure | Definition used in V23 | Interpretation limit |
| --- | --- | --- |
| Analytical orders | Count of order-grain facts in the source and date scope | Includes orders later excluded from eligible value calculations |
| Eligible orders | Facts whose order status is not `cancelled`, `canceled`, or `payment_failed` | Status-based eligibility; not a settlement or accounting rule |
| Eligible item order value | Sum of order-level item values for eligible orders | INR simulation value; not revenue recognition, profit, or cash collected |
| Average order value | Eligible item order value divided by eligible orders | Zero when no eligible orders exist; not computed from failed/cancelled order values |
| Cancellation rate | Cancelled/canceled order facts divided by all analytical order facts in scope | Payment-failed orders are not counted as cancellations |
| Monthly order volume | Count of facts grouped by order month | Includes all statuses; read beside eligible value, which excludes ineligible statuses |
| Category mix | Category-level value allocations for eligible facts | Allocation comes from ordered item line values; it is not inventory sell-through forecasting |
| Snapshot coverage | Facts with a matching retained raw order snapshot divided by fact count | Null when there are no facts; order-level matching only |
| Low-stock SKUs | Active inventory rows where available quantity is at or below reorder level | Operational threshold signal, not a purchase recommendation model |

The public dashboard and business report use the same source and eligibility rules. Results should be read alongside the synthetic-data notice and pipeline freshness indicator.

## Product and operational experience

- **Marketplace:** colorful storefront, category browsing, product details, account creation, bag, simulated checkout, and order tracking.
- **Data to Decisions:** read-only analytics for the single synthetic source, with a business snapshot, trends, category performance, report findings, and a traceable workflow view.
- **Admin:** marketplace orders, products and inventory, sellers, customers, payments, manual synthetic batch generation, and pipeline operations.
- **Inventory:** opening stock and reorder levels use repeatable category-based profiles. Successful payments reserve stock; failed payments do not; eligible cancellations restore stock. Scheduled simulation can record capped, cooldown-protected fictional restocks.
- **Order lifecycle:** paid orders receive seller- and product-sensitive due times; transitions are processed only after becoming due. These simulated stages are not delivery promises or carrier tracking.

## Architecture and technology

| Layer | Components |
| --- | --- |
| Web application | Python 3.13, FastAPI, Uvicorn, Pydantic |
| Data access | SQLAlchemy ORM, Alembic migrations |
| Persistent database | PostgreSQL on Neon for the hosted deployment; SQLite is available for local development and isolated tests |
| Analytical model | `analytics_order_facts`, `raw_source_records`, `pipeline_runs`, `pipeline_watermarks`, `data_quality_issues` |
| User interface | HTML, CSS, and JavaScript storefront, Admin console, and public analytics dashboard |
| Scheduled delivery | Optional Upstash QStash signed HTTP schedule |
| Hosting | Render web service, configured for one Uvicorn worker and manual deployment |
| Testing | Pytest, FastAPI test client, isolated SQLite fixtures, and mocked external QStash signature checks |

Pandas is retained for legacy/local historical-file utilities and is imported only when that optional ingestion path is invoked. The live synthetic marketplace pipeline uses bounded SQLAlchemy reads and does not build a large dataframe.

## Resource-aware design

The hosted profile aims to leave headroom within the project’s free-tier constraints rather than run continuously at the limits:

- **Render:** one Uvicorn worker; no in-process order simulator or pipeline scheduler; bounded batch, pipeline, and lifecycle work. The design aims to fit the 512 MB instance, but actual memory peaks must be checked in Render metrics.
- **Neon:** incremental reads, a maximum of 100 analytical orders per run, source-scoped queries, compact SQL aggregates, and a 90-second dashboard cache. These choices reduce transfer; they cannot guarantee usage below a monthly allowance under unrestricted public traffic.
- **QStash:** one active half-hour schedule means 48 planned deliveries per day, with at most one retry configured per delivery. Retries and other QStash activity also use the account quota, so leave a buffer and monitor the Upstash usage panel.
- **No public polling:** the analytics view is read-only and uses manual refresh with HTTP caching; it does not continuously poll for new data.

These are design safeguards, not measured guarantees. Monitor Render memory, Neon transfer, and QStash delivery/message usage while the public site is in use.

## Local setup

### Requirements

- Python 3.13 (the Render blueprint pins 3.13.5)
- Git, if cloning the repository
- A local SQLite database for a quick development run, or a PostgreSQL connection string for a deliberately configured database

### Windows PowerShell

From the repository root—the folder containing `app`, `scripts`, and `requirements.txt`:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Review `.env` before starting. The example uses local SQLite and development settings. Keep `.env` local; it is excluded from Git. Never put production database credentials, `APP_SECRET`, administrator passwords, QStash tokens, or signing keys in the README or repository.

Start the application:

```powershell
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/` for the marketplace, `/dashboard` for public analytics, and `/admin` for marketplace operations. `/ready` checks whether the configured database is reachable. On a fresh local development database, the application initializes the schema and reference catalog at startup.

### Run tests

```powershell
python -m pytest
```

The automated tests cover API integration, payment and inventory behavior, pipeline idempotency and reconciliation, source validation, bounded batches, report consistency, reset scope, order-lifecycle timing/bounds, QStash schedule configuration, and UI safety checks. Test fixtures use an isolated SQLite database; QStash signature verification is mocked in the callback test. Passing local tests does not establish that a particular Render deployment, Neon branch, or live QStash schedule is configured correctly.

## Administration and clean-start reset

Admin batch generation is manual and bounded to 25–100 requested orders. The resulting orders may include simulated payment failures, cancellations, and labeled quality-training events. Always inspect the API response and pipeline run before retrying a batch; the orders may already have committed if subsequent analytics processing failed.

V23 is designed to start on a **new Neon database**. The old project database remains untouched when Render uses the new connection string. On first startup, migrations and reference data are created; order history starts empty. Follow [the new database deployment guide](docs/v23/NEW_DATABASE_DEPLOYMENT.md). Do not run the clean-reset utility against the old Neon database for this launch.

The optional clean-start utility is still an explicit operation for a database you deliberately choose to reset. It previews by default:

```powershell
python scripts/reset_marketplace.py
```

Applying the reset requires both flags:

```powershell
python scripts/reset_marketplace.py --apply --confirm-clean-reset
```

Back up the intended database first and verify the local `DATABASE_URL` points to the intended Neon project and branch. The reset clears marketplace orders and dependent events, AutoInsight synthetic/historical analytical activity and incremental state, and scheduled batch history. It preserves customers, sellers, categories, products, administrator accounts, inventory rows, and unrelated Olist archive records; product stock is restored from the category-based opening profile. The output includes an order-ID activation boundary for lifecycle configuration. The reset does not alter Render settings or delete QStash schedules.

## Deployment notes

`render.yaml` describes the Python web service, health check, one-worker start command, and production environment settings. It has `autoDeploy: false`, so a GitHub upload does not itself deploy the release. Use the intended branch and trigger a manual Render deployment, then check build/runtime logs and `/ready`.

QStash remains inactive until the signed destination, current/next signing keys, enable flags, and order boundary are set in Render. For a new database, set the lifecycle boundary to `0`. The sync script installs a single callback schedule at the configured interval (30 minutes by default) and retires the old V22 hourly schedule. The QStash API token is used locally by `scripts/sync_qstash_schedule.py`; it does not belong in Render or GitHub. See the V23 deployment guide for exact sequencing.

- [V22 technical architecture](docs/v22/TECHNICAL_ARCHITECTURE.md)
- [V23 technical architecture](docs/v23/TECHNICAL_ARCHITECTURE.md)
- [V23 new Neon database deployment](docs/v23/NEW_DATABASE_DEPLOYMENT.md)
- [V23 release notes](docs/v23/RELEASE_NOTES.md)
- [Execution and troubleshooting reference](docs/v22/EXECUTION_TROUBLESHOOTING.md)
- [V22 release notes](docs/v22/RELEASE_NOTES.md)
- [Interview preparation](docs/v22/INTERVIEW_PREPARATION.md)

## What this project demonstrates

This project is intended to show how I connect analytical choices to operational constraints:

1. **Start with a decision question.** Separate marketplace operations from public business reporting and identify which measures help a reviewer interpret performance.
2. **Choose and enforce the grain.** Model one fact per order, preserve source keys, and document how order-level values relate to item/category detail.
3. **Make metric rules explicit.** Exclude failed and canceled orders from eligible value, define AOV from eligible orders, and avoid labeling simulated order value as realized revenue or profit.
4. **Treat quality and lineage as part of the analysis.** Retain snapshots, reconcile them to facts, record rejected records and training events, and expose pipeline freshness and run outcomes.
5. **Design for repeatable processing.** Use a composite watermark, uniqueness constraints, reconciliation, and bounded pages rather than repeated full-history reloads.
6. **Communicate limits with the result.** Mark the dataset synthetic, keep the public view source-specific, and state where the analysis is descriptive, operational, or simulated.
7. **Account for the environment.** Keep workers and batches bounded, avoid public polling, and monitor database transfer, memory, and scheduled-message usage.

## Limitations and interpretation

- All marketplace orders, customers, sellers, products, payments, quality-training cases, and fulfillment events are fictional or simulated.
- No live payment gateway, fraud model, shipping carrier, geocoding, email/SMS notification, or real-time customer address workflow is connected.
- QStash advances simulated status stages based on configured time profiles; it does not prove a package shipped or arrived.
- The reports are descriptive and rule-based. There is no machine-learning forecast, causal analysis, experimentation framework, or profit calculation.
- Snapshot coverage is order-level; data quality events are an event history, not a count of currently open defects.
- Application code and local tests do not verify current cloud environment variables, external account quotas, or live deployment state.

These limits are deliberate: the project prioritizes a defensible, end-to-end analyst workflow over unsupported claims about real-world business performance.
