# Project Limitations and Future Enhancements

## 1. Current limitations

1. Olist CSVs were not available during the build, so no actual Olist data profiling or empirical findings were produced.
2. The Olist loader creates one order-level fact and a category-value map. It does not yet ingest the geolocation table or build a full normalized historical warehouse.
3. The Olist loader's `item_count` is item-row count, while synthetic item count is total units. Compare only after harmonizing this semantic difference.
4. Olist review score is averaged at order level; review text sentiment is not implemented.
5. Olist payment type/value is recorded, not payment authorization success/failure.
6. Synthetic stock is current operational state; Olist does not provide historical inventory snapshots.
7. The pipeline scheduler and simulator are in-process threads, not durable workflow orchestration.
8. SQLite is verified; MySQL 8 is configured but not tested in the build environment.
9. Power BI Desktop was not available; no `.pbix` file is delivered. SQL views, M and DAX templates are supplied.
10. The browser storefront uses local demo identities and local-storage bearer tokens; this is not production authentication design.
11. Payment, fulfilment and cancellation are simulations only. There is no real payment, shipping, warehouse or email service.
12. Product artwork uses CSS/typographic category marks rather than externally licensed product photography.
13. Load, penetration, accessibility and cross-browser testing have not been completed.

## 2. Future enhancements (priority order)

| Priority | Enhancement | Business/technical reason |
|---|---|---|
| P1 | MySQL 8 integration suite and concurrent checkout tests | Verify deployment target and oversell protections |
| P1 | Actual Olist source profile plus full historical analysis | Replace evidence placeholders with reproducible findings |
| P1 | Power BI PBIX and page-level QA | Complete the desktop BI handover |
| P2 | Historical status/delivery and review fact tables | Support delivery SLA and satisfaction analysis |
| P2 | Chunked Olist ingestion and staging tables | Improve memory use and visibility for larger loads |
| P2 | Durable scheduler (e.g. APScheduler/worker service) | Persist execution behaviour across app restart |
| P2 | Administrator audit log and richer seller/customer/product audit workflows | Expand operational governance |
| P3 | Returns, discounts, tax and shipment cost model | Improve order-value and margin semantics |
| P3 | Product-level analytics fact and customer cohort model | Support deeper product/customer questions |
| P3 | Real CI workflow, coverage threshold and security scan | Automate regression checks |
| P3 | Secure-cookie authentication, rate limiting and password reset | Production hardening |

## 3. Definition of done still requiring external verification

The acceptance items requiring MySQL, actual Olist and Power BI remain open. This is intentional and explicit; the project must not be presented as fully validated against those external environments until the corresponding work is performed.


## Additional deployment reference

See `22_public_cloud_deployment_guide.md` for the Render + Neon hosted deployment architecture, provider constraints, configuration, verification and owner actions.


### Historical fulfilment analytics

Olist delivery lead time and on-time delivery are not currently available as AutoInsight KPIs. Although the raw public dataset contains order lifecycle timestamps, the present ingestion model does not persist the delivery milestones in `analytics_order_facts`. Adding these KPIs requires a deliberate schema migration, timestamp quality rules, ETL mapping, tests, and revised dashboard measures. Until then, do not infer delivery performance from purchase dates or order status alone.

## V15 release limitations

- Render + Neon deployment has not yet been completed/verified in this release environment.
- QStash signature verification, schedule synchronization code and local retry/idempotency tests are implemented; no live QStash account or schedule is configured.
- Olist acquisition/profile/Neon import workflow is implemented; actual Kaggle acquisition and Neon import await owner credentials and licence acceptance.
- Olist source CSVs are archived as gzip blobs in PostgreSQL and analytical facts are order-grain; nine normalized raw SQL staging tables are not created.
- Chromium visual checks used mocked API responses. Live deployed browser checks remain pending.
- Free Render, Neon and QStash tiers are demonstration constraints, not production service-level guarantees.
