# Dashboard Specification

## 1. Included operational dashboard

Route: `/dashboard` (administrator authentication required for control and operations endpoints).

### Page sections

1. **Source selector:** AutoInsight Market synthetic or Olist historical.
2. **KPI cards:** eligible item order value, order count, average order value and unique customers. Monetary cards use the selected source's currency metadata and display two decimal places.
3. **Monthly trend:** order volume and item order value, shown as relative-height bars within the selected source.
4. **Category mix:** item value by category using the per-order category breakdown.
5. **Pipeline execution table:** run type/status, read/loaded/updated/rejected counts and duration.
6. **Quality incidents:** recent rule code, severity and record detail.
7. **Simulator:** batch size, payment failure/cancellation rates, automatic start/pause and controlled scenario selector.
8. **Olist connector:** local CSV ingestion trigger and provenance warning.

## 2. Storefront

Route: `/`. It provides category browse, search, price sorting, bag/cart, registration/login, simulated checkout and account order history/tracking.

## 3. Filter and semantic requirements

- Source selection is mandatory when comparing historical Olist with synthetic marketplace data.
- Do not aggregate different currencies into one measure. API and SQL reporting surfaces carry source currency and value-basis metadata.
- Distinguish order count from eligible order value.
- Use source-specific customer keys.
- Show historical time context for Olist and simulation labels for synthetic scenarios.
- Display the last successful refresh time and pipeline execution history.

## 4. Power BI handover

Power BI Desktop was not available in the build environment, so no `.pbix` file is claimed. The package includes `database/mysql_analytics_views.sql`, `dashboards/powerbi_connection.m`, `dashboards/powerbi_measures.dax` and this page specification. Create the PBIX on a Windows machine with Power BI Desktop and a reachable MySQL 8 server. A CSV export or SQLite inspection can be used if MySQL/Power BI is unavailable.

## 5. Suggested Power BI pages

1. Executive Overview — source filter, order count, eligible item value, AOV, unique customers.
2. Sales & Order Trends — monthly order volume/value, category value.
3. Customer & Product — repeat customer split, product items and customer frequency when source fields are available.
4. Seller & Operations — seller volume, status distribution and cancellations.
5. Inventory & Fulfilment — synthetic current stock levels. Olist delivery-duration analysis is not implemented in the current analytics fact: delivery timestamps are not yet retained by the ingestion model.
6. Data Quality & Pipeline — run history, rejected rows, duplicate events and last successful refresh.


## Marketplace administration workspace

The restricted dashboard includes administrator tabs for order lifecycle progression, product creation/editing and stock/reorder updates, seller registration/activation, customer access status and payment outcome inspection. The API enforces administrator role checks; product and seller deactivation preserve historical transaction references instead of deleting records.


## Olist fulfilment metric boundary

The current Olist order fact retains purchase timestamp and order status, but does not retain the delivered, estimated-delivery, or carrier-handoff timestamps needed to calculate delivery lead time or lateness. The current dashboard must not display Olist delivery-duration or on-time-delivery KPIs. Those measures become eligible for implementation only after the source timestamps are added to the analytical model, validated, and covered by migration and ETL tests.

## V15 public/admin route split

- Public read-only dashboard: `/dashboard` (`public-dashboard.html`, `public-dashboard.js`). It uses aggregate analytics APIs only and does not require an administrator token.
- Protected administrator console: `/admin` (`dashboard.html`, `dashboard.js`). It retains the login screen and calls administrator-protected APIs for ETL, pipeline operations, quality issue details, simulator, scheduled transactions, reports and record management.
- Public analytics source selector switches between synthetic INR and historical Olist BRL. It never combines source currencies.
