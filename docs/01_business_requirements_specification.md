# AutoInsight — Business Requirements Specification

**Document status:** Baseline aligned to the implemented 0.1.0 build  
**Business owner:** AutoInsight project owner  
**Business scenario:** Fictional multi-category marketplace  

## 1. Business context

AutoInsight models a marketplace that needs a consistent view of orders, products, sellers, customers, payments and fulfilment. The demonstration addresses fragmented transaction data, manual reporting, inconsistent KPI definitions and slow reflection of operational changes in analytics.

The environment has two deliberately separate sources: (1) AutoInsight Market, an original synthetic marketplace with persistent transactions; and (2) Olist, an anonymised historical public dataset used for retrospective analysis when locally acquired.

## 2. Business objectives

1. Let a customer browse products and place a simulated order.
2. Persist marketplace activity with referential integrity and clear status history.
3. Extract new and changed transactions without rebuilding the full analytics layer.
4. Detect selected data-quality problems and retain issue history.
5. Present comparable, source-labelled KPIs without mixing historical and synthetic records.
6. Let an administrator operate the simulator, stock, orders and data pipeline.

## 3. Stakeholders and decisions

| Stakeholder | Information need | Decision supported |
|---|---|---|
| Marketplace manager | Order volume, item value, category mix | Demand and assortment review |
| Operations manager | Order lifecycle, stock alerts, cancellations | Fulfilment and replenishment review |
| Finance/business analyst | Order value and simulated payment outcomes | Transaction reconciliation and exception review |
| Data analyst | KPI definitions, source lineage, quality incidents | Report reliability and business interpretation |
| Administrator | Users, products, inventory, pipeline state | Day-to-day platform operation |

All stakeholders and marketplace activity are fictional for this project.

## 4. Scope

**Included:** catalogue, categories, seller associations, customer registration/login, cart, simulated checkout, inventory reservation, simulated payment outcomes, order cancellation, status history, fulfilment events, batch/automatic/scenario generation, ETL, source-level analytics, quality monitoring, API, responsive UI and handover documentation.

**Historical scope:** Olist orders, order items, customers, payments, products, sellers, reviews and optional category translation. Geolocation is intentionally not included in the initial order-level KPI model.

**Excluded:** real money movement, real customer data, real-time Olist access, third-party payment gateway, physical logistics integration, production cloud hosting, commercial use of Olist data, and a generated Power BI `.pbix` file.

## 5. Business process

1. Customer searches and selects available products.
2. Customer registers/signs in and submits checkout.
3. The API validates items and stock, creates order and payment records, and records an outcome.
4. Successful simulated payment reserves stock atomically and moves the order to `paid`; failed payment is recorded without reducing inventory.
5. Cancellation is allowed only before dispatch and restores reserved stock.
6. A lifecycle action records processing, shipment and delivery events.
7. The incremental pipeline extracts orders changed after its watermark, writes raw provenance and upserts analytical facts.
8. Dashboard KPIs are recomputed from source-specific facts.

## 6. Assumptions and definitions

- All AutoInsight Market customers, products, orders, payments, prices and stock levels are synthetic.
- Amounts are displayed in INR for the fictional marketplace and have no external price reference.
- Synthetic `order_value` is the sum of order-item line totals; it excludes shipping, tax, discounts and accounting adjustments because these are not modelled.
- Olist `order_value` is the sum of item `price` values, excluding freight. Olist payment values are a separate recorded payment measure.
- Cancelled and payment-failed orders are excluded from eligible item order value but remain in order-count denominators unless a KPI explicitly says otherwise.
- `customer_key` is source-specific. The sources are never joined to each other as though their customer IDs represented the same people.

## 7. Acceptance evidence

The 0.1.0 build includes automated tests for catalogue, authentication, successful/failed checkout, stock validation, cancellation stock restoration, idempotency, incremental rerun behaviour, source separation, scenario incident capture and Olist upsert using a small synthetic fixture. Full end-to-end manual acceptance with MySQL and Power BI remains an environment-level handover activity.


## Additional deployment reference

See `22_public_cloud_deployment_guide.md` for the Render + Neon hosted deployment architecture, provider constraints, configuration, verification and owner actions.
