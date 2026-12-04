# AutoInsight V22.0 — Single Synthetic Marketplace and Controlled Operations

## Release intent

V22 starts a fresh marketplace activity cycle around one dataset: `AUTOINSIGHT_SYNTHETIC`. Customer checkouts and administrator-generated batches feed the same incremental analytics workflow. The Admin area controls marketplace activity; the public Data to Decisions area remains read-only.

## Changes

- Removed AutoInsight Historical from active public analytics, report endpoints, and the dataset selector. Removed the historical seed script. Legacy Olist ingestion/archive code remains outside the active dashboard.
- Added an explicit clean-launch reset preview/apply command. It clears marketplace orders and dependent events plus AutoInsight synthetic/historical facts, snapshots, quality events, incremental runs, scheduled batch runs, and the synthetic watermark. It preserves unrelated Olist archive records, customers, sellers, categories, products, and administrator accounts, then restores category-appropriate opening stock.
- Kept reset out of application startup. The preview is non-destructive; applying requires both `--apply` and `--confirm-clean-reset`. Back up the target database first.
- Kept batch generation in the authenticated Admin area. A slider selects any integer from 25 through 100; the API enforces the same range. Batches use current timestamps, synthetic-only customer identities, configurable simulated payment failures and cancellations, and optional labeled quality-training events.
- Admin-generated orders enter analytics immediately through one bounded incremental pipeline pass after each batch. Customer checkouts enter on the next hourly signed QStash callback (or Admin can run the pipeline manually); each pipeline pass is capped at 100 orders.
- Quality training events are clearly named `SIMULATED_*`, stored as warnings, and do not corrupt the order, payment, or raw order snapshot. They demonstrate reporting and quality-event visibility, not live defect detection on modified transaction data.
- Updated opening inventory to repeatable category-based ranges and reorder points. The reset utility uses the same profile as new catalog seed data.
- Replaced the former recurring order-generation QStash schedule setup with one hourly QStash order-lifecycle and analytics sweep. Batch generation remains manual. Each sweep checks at most 40 due orders and processes at most 100 analytics orders; timing remains based on seller, product, category, and quantity profiles. QStash retries are limited to one in the schedule configuration.
- Preserved the colorful marketplace and analytics visual direction and the V21.1 fix that removed decorative circles covering product photography.
- Kept one Render web worker, bounded database connection settings, no in-process recurring order simulator on Render, and no additional paid service or runtime dependency.

## Usage targets and limits

- Batch generation: at most 100 orders per admin action.
- Analytics extraction: at most 100 orders per pipeline run.
- QStash lifecycle: 24 scheduled deliveries per day, one active schedule, and at most one configured retry per delivery. This leaves substantial room below the documented 1,000 free messages/day for retries and unrelated account activity.
- Lifecycle processing: at most 40 due orders per request; no per-order QStash schedule or rapid polling loop.
- Analytics dashboard: one compact SQL-aggregate endpoint with a 90-second browser cache and manual refresh; no public polling.
- Render: one web worker; no dataframe-heavy work in the order path.
- Neon: incremental order processing, bounded pages, SQL aggregates, and no full historical reload. These reduce transfer but cannot guarantee the 5 GB project allowance under unrestricted public traffic. Check Neon usage during the demo cycle.

## Deployment and data limitations

- A ZIP release does not deploy itself. Apply it in the hosting workflow and keep QStash disabled until the release is deployed, a database backup exists, the reset is reviewed/applied, and the lifecycle signing configuration is correct.
- The reset is an explicit database mutation. The printed order-ID boundary is intended for `ORDER_LIFECYCLE_MIN_ORDER_ID`; use the printed value when enabling lifecycle processing after reset.
- The first lifecycle sweep can happen up to an hour after an order stage becomes due. QStash or Render delivery failures can delay it further; inspect Upstash and Render logs.
- Synthetic activity, payment outcomes, quality training cases, and order-status timings are simulations. They are not real transactions, fulfillment promises, or carrier tracking.
- Actual Render memory peaks, Neon transfer, QStash message totals, hosted browser behavior, and live deployment status require operator monitoring; this archive makes no live deployment claims.
