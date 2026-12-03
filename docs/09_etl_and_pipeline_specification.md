# ETL and Pipeline Specification

## 1. Purpose

Transform persistent transaction records and historical Olist files into source-labelled order facts for repeatable reporting.

## 2. Logical layers

- **Raw:** original Olist CSVs remain user-managed in `data/raw/`; selected synthetic order snapshots are persisted in `raw_source_records`.
- **Staging:** Olist CSVs are read with Pandas and aggregated to order grain; synthetic orders are ORM records selected by update timestamp.
- **Cleaned:** type conversions, timestamp parsing, joins, category translation, monetary checks, customer-key checks and rejected-row issue records.
- **Analytics:** `analytics_order_facts`, unique on `(source_id, source_order_id)`, and a JSON category-value breakdown.

## 3. Synthetic incremental extraction

1. Read watermark `synthetic_orders`.
2. Select `AUTOINSIGHT_SYNTHETIC` orders using a composite `(updated_at, id)` cursor: later timestamps are included, and rows sharing the last timestamp are included when their order ID is greater than the saved ID.
3. Load order items/payments and resolve category/seller names.
4. Validate item presence and non-negative amounts.
5. Create or update the analytical fact using its source/order key.
6. Insert/update raw provenance for the order key.
7. Advance the composite watermark to the maximum `(updated_at, id)` cursor examined in the run, including records rejected into the quality log, to avoid retrying the same invalid row forever. The stored cursor is `ISO_TIMESTAMP|ORDER_ID`. Older timestamp-only watermarks are accepted as a legacy format and safely resume with ID zero, which can reprocess same-timestamp rows idempotently.
8. Save counts, duration, status and message in `pipeline_runs`.

A second unchanged run returns zero records read/loaded/updated. The ID tie-breaker prevents a later order with the same timestamp as the previous run's maximum from being skipped. An order lifecycle transition updates `updated_at`, so the order is selected again and the existing fact is updated rather than duplicated.

## 4. Olist historical loading

The loader reads seven required analytical CSVs and an optional category translation file. The separate profiler expects all nine published files, including geolocation, but the first order-fact loader deliberately excludes geolocation because the current order-level KPI model does not need coordinates. Order-item rows are joined to products and aggregated to order and order/category grain. Payments and reviews are separately aggregated to order grain before joining to avoid fan-out. The order-value measure is based on item `price` and deliberately excludes `freight_value`; freight is available in the source and must be analysed as a separate logistics charge rather than silently added to item value. Customer unique ID is brought in via customer ID; Olist status `canceled` is standardised to `cancelled`. The resulting data is upserted by the Olist source/order identifier.

The loader is a batch process, not a real-time stream. It requires local data files. The first order fact records its historical purchase timestamp as the source timestamp. Re-ingestion updates existing facts and increments `records_updated`.

## 5. Idempotency and recovery

- Unique fact source/order key prevents duplicate analytical orders.
- Unique raw source/entity/key prevents duplicate raw source snapshots.
- Watermark provides an incremental extraction boundary.
- Operational idempotency keys protect repeated checkout submissions.
- Pipeline run status captures exceptions; error text is stored for diagnosis.
- Data writes are committed after a processing pass; a failed transaction is rolled back.

## 6. Scheduling

The FastAPI process starts a pipeline thread using `PIPELINE_INTERVAL_SECONDS` (default 60 seconds; minimum 15 seconds). Manual execution is available from the dashboard or admin API. The host must remain running. A local app stopped or sleeping cannot refresh data.

## 7. Pipeline metrics

- `records_read`: source rows/orders examined.
- `records_loaded`: new analytics facts inserted.
- `records_updated`: existing facts refreshed.
- `records_rejected`: order records withheld from analytics due to explicit validation; rejected rows remain in `data_quality_issues`.
- `duplicates_skipped`: duplicate source rows dropped by their documented Olist business keys; this counter is not a proxy for fact updates.

A rejected synthetic order is not automatically retried after the watermark advances. Correct the source/order and move its `updated_at` forward, or deliberately lower the watermark to replay the affected range. Olist ingestion is a full-file upsert and can be rerun after correcting the local CSVs.
- `duration_seconds`: measured run duration.
