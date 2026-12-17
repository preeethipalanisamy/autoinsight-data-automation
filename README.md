# AutoInsight Market | Marketplace Analytics & Data Automation

**Explore the walkthrough:** 

https://github.com/user-attachments/assets/24433278-32db-451a-aedb-3489f58713b3



**Live website:** [https://autoinsight-market.onrender.com](https://autoinsight-market.onrender.com)

**Project:** A synthetic e-commerce marketplace and automated analytics workflow  
**Data:** Fictional transactions, customers, sellers, payments, inventory, and fulfillment events

AutoInsight demonstrates how marketplace activity can be turned into consistent, traceable business reporting. The storefront and operational processes create simulated activity; a governed data pipeline validates and models that activity; and an analytics workspace summarizes it using explicit KPI rules.

The project is designed to show analytical thinking across the full workflow: defining the business questions, choosing the order as the analytical grain, setting eligibility rules, checking source-to-fact coverage, automating repeatable processing, and explaining what the resulting measures can and cannot support.

## Project experience

### Marketplace storefront

Customers can browse a multi-seller catalog and place simulated orders. Checkout records successful and failed payment outcomes without using a real payment service. This creates operational events for the analytics workflow to process.

![AutoInsight marketplace storefront with products across several categories](docs/images/marketplace-storefront.png)

### Analytics overview

The overview presents source-scoped order, value, average order value, snapshot coverage, monthly performance, and category mix. It is intended to help a reviewer understand the current activity and the reporting basis quickly.

![Analytics overview with business snapshot, monthly performance, and category mix](docs/images/analytics-overview.png)

The supplied analytics capture contains **one analytical order** and **₹1,905.88** in eligible item order value. It illustrates how the dashboard responds to processed data; one order is far too little evidence for a reliable trend, category conclusion, or business recommendation.

### Traceable data workflow

The workflow view exposes the stages from source collection through preparation, validation, analysis, and reporting. Counts and run evidence help distinguish a completed data process from an empty or unprocessed source.

![Data workflow stages and recorded pipeline evidence](docs/images/data-workflow.png)

### Reports and findings

Date-bounded reports reuse the dashboard’s metric rules and provide a shareable summary and CSV output. Observations are generated from displayed measures and are labeled as descriptive; they are not causal explanations or forecasts.

![Date-bounded report with KPI summary and business observations](docs/images/reports-findings.png)

### Admin order operations

Admin is the operational workspace for orders, inventory, sellers, customers, payments, manual synthetic batch generation, and pipeline runs. Separating these controls from public analytics keeps the reporting experience read-only.

![Admin view showing pipeline and batch controls alongside order operations](docs/images/admin-order-operations.png)

## How activity becomes analysis

```mermaid
flowchart LR
    A[Customer checkout] --> O[Operational orders, items, payments]
    B[Admin-generated batch] --> O
    C[Scheduled synthetic order] --> O
    O --> P[Bounded incremental pipeline]
    P --> V[Validate and map to order grain]
    V --> S[Retained source snapshot]
    V --> F[Analytics order fact]
    P --> Q[Watermark, run history, quality events]
    F --> SQL[SQL KPI and category aggregates]
    S --> R[Snapshot-to-fact reconciliation]
    SQL --> D[Analytics dashboard and report]
    R --> D
    Q --> D
```

The active analytics source is `AUTOINSIGHT_SYNTHETIC`. Each governed fact represents one order and retains the source order key. The pipeline also records a compact source snapshot so that analytical facts can be reconciled to the activity from which they were derived.

The synthetic pipeline uses SQLAlchemy with bounded database reads. A composite timestamp-and-ID cursor resumes incremental processing; uniqueness rules and upserts make repeated processing safe; reconciliation can identify missing fact or snapshot representations. Each invocation processes at most 100 orders. Validation rejects orders without line items or with negative monetary values and records quality events for review.

Business metrics are calculated with database-side SQL aggregates rather than transferring the full order history into application memory. **Pandas is not used in the active synthetic-order workflow.** It remains in an optional legacy historical-file ingestion path, separate from the live synthetic analytics source.

## KPI framework

| KPI | Definition | Business use |
| --- | --- | --- |
| Analytical orders | Count of order-grain facts in the selected source and period | Shows recorded activity volume; read alongside status mix. |
| Eligible item order value | Sum of item order values excluding cancelled and payment-failed orders | Supports a consistent view of order value under the project’s status rules. It is not accounting revenue. |
| Average order value | Eligible item order value divided by eligible orders | Helps compare basket value over time or between segments when the sample is large enough. |
| Cancellation rate | Cancelled orders divided by all analytical orders in scope | Can prompt investigation of cancellation drivers and operational friction. |
| Payment failures | Count of orders with a simulated failed payment | Helps monitor checkout outcomes in the simulation; it is not a gateway decline analysis. |
| Category mix | Eligible item value allocated to product categories | Helps identify where recorded demand is concentrated and where merchandising or stock review may be useful. |
| Snapshot coverage | Analytical facts with a matching retained order snapshot divided by fact count | Indicates whether the analytical layer can be traced to retained source evidence. |
| Low-stock SKUs | Active products at or below their configured reorder threshold | Flags inventory records for operational review; it is not a demand forecast. |

Cancelled and payment-failed orders are excluded from eligible item order value and average order value. The dashboard and reports use the same source and eligibility rules so the same period can be interpreted consistently. When there are no orders, ratio measures are not meaningful; when volumes are small, apparent percentages and category concentrations are especially unstable.

## Automation and operational logic

- Admin can manually generate a batch of 25–100 simulated orders and choose payment-failure, cancellation, and quality-training rates. Batch creation is restricted to Admin.
- A QStash callback is configured for a 30-minute interval. When continuous generation is enabled, it creates at most one idempotent synthetic order per time slot, then processes due order stages and runs incremental analytics.
- Order progression is time-gated and varies with seller service and product handling profiles. The callback processes at most 40 due lifecycle transitions per invocation.
- Successful simulated checkouts reserve inventory; failed payments do not. Eligible cancellations restore reserved stock.
- Scheduled replenishment is fictional and bounded: only low-stock items are considered, each top-up is capped at 20 units, and a three-day cooldown applies per product. These events do not represent supplier purchases.

These controls automate repeatable data collection, status progression, validation, aggregation, and reporting. They can reduce recurring manual steps, but no measured time saving or real commercial impact is claimed.

## Decisions the analysis can inform

With a larger and sufficiently varied dataset, the measures can support questions such as:

- Which categories merit a closer merchandising or inventory review?
- Are failed payments or cancellations changing over time?
- Are order values and volumes moving in the same direction?
- Which orders are eligible under the current reporting rules, and can their facts be traced to source snapshots?
- Which products have reached configured reorder thresholds and should be reviewed by an operations owner?

The dashboard is decision support, not an autonomous purchasing or strategy system. Category concentration should be checked against stock availability, margin, seasonality, and other business context before action.

## Resource-aware design

The hosted workflow favors small, bounded work: one web worker, no resident order-generation worker, at most one generated order per scheduled slot, up to 100 orders per pipeline run, compact SQL aggregates, and cached analytics responses. QStash invokes the scheduled work instead of maintaining a continuously running process.

These choices are intended to moderate Render memory use, Neon network transfer, and scheduled-message volume. They are design controls, not guarantees of staying below a provider’s free-tier allowance. Actual usage depends on traffic, database behavior, retries, and configuration and should be judged from the provider usage metrics.

## Scope and limitations

- All marketplace data and activity are synthetic. No real customers, payments, suppliers, carriers, or deliveries are involved.
- Order value is an item-level analytical measure, not recognized revenue, cash collected, profit, or margin.
- Lifecycle stages and restocks are simulations, not shipping confirmations or purchase orders.
- Findings are descriptive and rule-based. The project does not currently provide causal analysis, an experiment framework, fraud detection, or a demand forecast.
- A small simulated dataset cannot establish statistically reliable patterns. Interpret trends and rates only after enough observations have accumulated.
- The screenshots are point-in-time examples. The analytics and report screenshots show a one-order snapshot and should not be read as evidence of sustained performance.

## Technology in the analytical workflow

Python and FastAPI run the application; SQLAlchemy and PostgreSQL support operational storage, incremental fact preparation, and SQL-based analysis; Neon hosts the database; Render hosts the web service; and QStash delivers scheduled callbacks. The primary analytical techniques demonstrated are data modeling, incremental ETL, validation, reconciliation, KPI definition, aggregation, and clear communication of limits.
