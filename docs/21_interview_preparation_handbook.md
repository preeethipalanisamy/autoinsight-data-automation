# AutoInsight — Interview Preparation Handbook

## 1. 30-second explanation

“AutoInsight is a local-first e-commerce data automation project. I built a fictional marketplace where customers can place simulated orders, payments and stock movements are persisted in a relational database, and an incremental ETL pipeline moves new or changed orders into a source-labelled analytics layer. It has an operations dashboard for sales-style KPIs, category performance, stock alerts, pipeline runs and data-quality incidents. It also supports separate historical analysis of Olist data when the dataset is acquired.”

## 2. 1-minute explanation

“The business problem is that teams often depend on manual extraction and inconsistent reports across customer, order, product and payment systems. AutoInsight demonstrates a connected solution. The marketplace frontend calls a FastAPI backend. SQLAlchemy persists customers, products, inventory, orders, order items, payments and status events in SQLite by default, with a MySQL 8 configuration path. Checkout validates stock and uses a conditional database update so two concurrent checkouts cannot both reserve the same last units. A payment failure is recorded without reducing stock. The ETL uses an update-time watermark and a unique source/order key, so a repeat run does not duplicate facts. Olist is kept in a separate source namespace because it is historical, licensed public data, while the marketplace stream is synthetic.”

## 3. 3-minute explanation

1. **Business context:** a multi-category marketplace needs reliable reporting across orders, payments, sellers, products and stock.
2. **Application:** customers search products, filter categories, add items to their bag and submit a simulated checkout. Authentication is token-based; admins have additional permissions.
3. **Transaction safety:** order headers, item lines and payment attempt are committed in a controlled transaction. Inventory reservation is an atomic conditional SQL update. Idempotency keys prevent accidental duplicate checkout submissions. Cancellation is allowed before shipment and restores reserved stock.
4. **Lifecycle:** status history and fulfilment events record processing, shipping and delivery changes. The simulator can create demand and generate controlled payment/cancellation/quality scenarios.
5. **Data engineering:** a raw provenance snapshot is maintained for synthetic orders. The pipeline extracts changed orders after its watermark, validates, derives category/seller/customer fields, upserts the analytics fact and tracks run counts/timing. Historical Olist CSVs are separately aggregated from item/payment/review grain to order grain before they are joined, avoiding fan-out.
6. **Analytics:** source-specific APIs calculate item order value, count, average order value, unique customers, category contribution and cancellation rate. The definition explicitly avoids treating item value as recognised revenue.
7. **Reliability:** automated tests cover marketplace flows, idempotency, stock restoration, source separation and incremental reruns. MySQL and Power BI still require local verification.

## 4. Architecture and technical trade-offs

**Why FastAPI?** Typed request validation, OpenAPI documentation and a small Python API surface suit a local demonstrator.

**Why SQLAlchemy?** It keeps one relational model across the default SQLite database and a MySQL 8 connection option.

**Why SQLite first?** The project can be cloned and run without a server; MySQL remains an environment-specific target requiring integration tests.

**Why a separate analytics fact?** Operational tables are designed for order processing; analytics facts provide a stable source/order grain for repeatable reporting.

**Why source ID in the business key?** Olist order IDs and synthetic order codes belong to different namespaces. A source key prevents accidental cross-source collision and supports lineage.

**Why watermark + upsert?** Watermarks reduce repeated scanning; a unique source/order constraint provides idempotency. When an order status changes, its updated timestamp causes its existing fact to be refreshed.

**Why not call item value revenue?** The model has no tax, discount, return, recognition or accounting policy. Item values are operational order measures, not recognised revenue.

## 5. SQL questions and answers

**Q1. Why aggregate order items before joining payments?**  
An order can have multiple items and multiple payment rows. Joining raw tables first can create a many-to-many fan-out and multiply the value. Aggregate each child table to order grain, then join to orders.

**Q2. What does the source/order unique key protect?**  
It prevents multiple analytical facts for the same order within the same source. It allows an upsert when the existing order changes.

**Q3. How is cancellation rate calculated?**  
Cancelled orders divided by total orders in the same source and period, multiplied by 100. The denominator and date filter must be stated.

**Q4. Why use `NULLIF`?**  
It prevents division by zero in ratio calculations. For example: `100.0 * failed_orders / NULLIF(total_orders, 0)`.

**Q5. How do you find repeat customers?**  
Group by source and customer key, order by order timestamp and count orders; a customer with at least two orders in the observation window is a repeat customer. For cohort analytics, use a consistent observation window.

**Q6. When would you use a window function?**  
For first-order identification, ranking sellers by item value within category, cumulative monthly totals or calculating time between customer orders without collapsing the underlying rows.

**Q7. Why separate Olist payment records from payment success?**  
The source provides payment type, installments and value, not a payment gateway authorization result. It would be misleading to calculate a historical success rate from the mere existence of a payment record.

## 6. Python and ETL questions

**Q8. How does the incremental pipeline work?**  
Read the last examined source-update watermark, select newer/changed synthetic orders, validate, build source-order facts, upsert by unique key, persist raw provenance and update the watermark.

**Q9. What happens when the pipeline runs twice?**  
With no changed records, the second run reads and loads zero. If an order has changed after its prior load, it is selected again and updates its existing fact.

**Q10. What if a run fails?**  
The transaction is rolled back, a failed pipeline-run record captures the exception message, and the run can be retried after the cause is fixed. For validation rejects, the watermark advances past the examined row while the issue is retained in the quality log; correct the order and update its timestamp or deliberately rewind the watermark for a replay.

**Q11. What is idempotency?**  
Repeating a request or pipeline operation should not create duplicate business effects. Checkout uses a unique idempotency key; analytical ingestion uses a source/order uniqueness constraint and upsert.

**Q12. How do you avoid overselling?**  
Use a conditional stock decrement in the database where current stock is greater than or equal to requested quantity. A zero-row update indicates that stock changed or is insufficient; rollback the full order transaction.

**Q13. How do you handle missing values in Olist?**  
Profile first, then apply field-specific rules. A missing customer unique ID can leave the order fact intact with a warning; an order with no matched item lines is rejected from item-value analytics.

## 7. Data-quality and business case questions

**Q14. What is the difference between duplicate rows and duplicate business keys?**  
A row can differ in non-key fields while reusing the same business key. The correct duplicate check depends on the intended grain and key definition.

**Q15. Why keep rejected records visible?**  
Silent deletion hides upstream issues. A quality issue record makes the rule, severity and source key available for remediation and audit.

**Q16. What could explain a high cancellation rate?**  
Stockouts, payment friction, delivery promise issues, product mismatch, seller capacity or policy changes. Segment and validate before claiming a root cause.

**Q17. What would you investigate when order value decreases?**  
Separate order count from average order value, inspect source and date window, category/product mix, cancellation status, price/quantity changes and missing ingestion. Reconcile operational line values to analytics facts.

**Q18. What is correlation versus causation?**  
A relationship between two metrics does not prove one caused the other. A causal claim needs a credible experimental or quasi-experimental design and controls for confounding.

## 8. Security and operations questions

**Q19. How are passwords protected?**  
They are salted and hashed using PBKDF2-HMAC-SHA256, not stored as plain text. The access token is signed and expires.

**Q20. How is admin functionality protected?**  
A role dependency checks the current database user; an admin claim alone is not the only authorization check.

**Q21. What is a limitation of an in-process scheduler?**  
It stops when the app process stops and does not guarantee distributed execution or durable retries. A production implementation would use a durable job runner/queue.

**Q22. Why is MySQL listed as not verified?**  
The environment did not have a MySQL server/client, so the connection path is configured and DDL is supplied, but live integration tests cannot be claimed.

**Q23. What is still needed for Power BI?**  
Connect Power BI Desktop to the MySQL analytics layer, apply the supplied DAX, implement the six requested pages, check source filters/currency labels and validate refresh results. No tested PBIX is included.

## 9. Limitations and honest positioning

- Olist raw files were not available at build time; actual data profiling and quantitative findings remain pending.
- Olist is historical and CC BY-NC-SA 4.0; raw data is not repackaged.
- Synthetic records are generated examples and cannot justify real market recommendations.
- MySQL 8 integration, Power BI Desktop and long-duration scheduler tests are not executed.
- No cloud deployment, real payment processing, live carrier tracking or production security audit is claimed.

## 10. Mock interview rounds

### Round 1 — Analyst fundamentals

1. Explain the business problem and the difference between order count and item order value.
2. Define AOV and state its denominator.
3. Explain why Olist and synthetic values must remain separate.
4. Write SQL for monthly item order value by source.
5. Find repeat customers and explain the customer identifier.
6. Describe a data-quality issue and its business impact.
7. Explain how you would investigate increased cancellations.

**Strong-answer expectation:** clear grain, source/time filters, denominator discipline, honest limitations and business interpretation.

### Round 2 — SQL, Python and ETL implementation

1. Explain one-to-many joins and fan-out.
2. Write a query using CTEs and `ROW_NUMBER()` for first-order customers.
3. Explain how the watermark works and how changed orders are captured.
4. Demonstrate a safe upsert key.
5. Explain atomic stock decrement and rollback.
6. Explain how the Olist loader aggregates payments/reviews/items before joining.
7. Diagnose a second ETL run that unexpectedly reloads all orders.

**Strong-answer expectation:** concrete schema references, correct join grain, transaction boundary, idempotency and recovery reasoning.

### Round 3 — Business case and architecture challenge

1. Payment failures jump to 30% in a simulation. What is your first investigation?
2. The dashboard shows more orders than operational tables. How do you reconcile?
3. A product is sold after its stock reached zero. How do you reproduce and fix it?
4. The ETL job failed after partial inserts. How do you guarantee the next run is safe?
5. A manager wants Olist and current synthetic data on one chart. What safeguards do you require?
6. How would you add shipping costs and profit analysis without misleading stakeholders?
7. What would change before deploying this system to a real company?

**Strong-answer expectation:** state assumptions, inspect evidence, prioritise controls, avoid unsupported causal claims and distinguish demo architecture from production readiness.

## 11. Resume bullet examples — use only after the described work remains verifiable

- Built a FastAPI-based synthetic e-commerce marketplace with persistent customer, order, payment and inventory workflows, including idempotent checkout and stock-safe transaction rules.
- Implemented a source-aware incremental ETL pipeline with timestamp watermarks, analytical upserts, run monitoring and data-quality incident tracking.
- Developed source-separated SQL/Python KPI reporting for order value, AOV, customer activity, category contribution and cancellation monitoring.

Do not claim production deployment, MySQL-tested concurrency, Power BI PBIX delivery or quantified business impact until those activities are completed and verified.

## V15 system design discussion: scheduled work on a sleeping web service

**Question: Why use QStash instead of an in-process scheduler on Render Free?**

Render Free instances can sleep and restart, so a process-local scheduler thread cannot be relied upon to fire at a scheduled time. QStash is an external signed HTTP scheduler with retries. The app verifies the signature, processes a bounded 1–25 order batch, persists a schedule-period run record and uses deterministic order idempotency keys. This design handles duplicate deliveries and retry after partial work. The Free plan has no production SLA, so QStash logs/DLQ and the database execution history are both monitored.

**Question: How do you prevent duplicate synthetic orders after retries?**

The schedule-period key is unique for the daily date or ISO week. Each order receives a deterministic key derived from that period and its index. A successful period is ignored on duplicate delivery. Failed/stale runs can be retried; existing order keys are skipped and the final counts are reconciled from persisted orders.

**Question: How do you preserve the original Olist dataset while keeping Neon Free storage practical?**

The ingestion script profiles the nine CSVs locally, stores queryable order-grain analytics facts and selected provenance in PostgreSQL, and stores each original CSV as a gzip-compressed byte stream with SHA-256 metadata. The archive can be restored and verified. This preserves source bytes without creating a million-row generic JSON staging table, but it is not a normalized nine-table raw warehouse.
