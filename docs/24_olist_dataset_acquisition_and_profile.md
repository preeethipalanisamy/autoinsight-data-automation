# Olist Dataset Acquisition, Profiling and PostgreSQL Import

## 1. Source and scope

- Dataset: `olistbr/brazilian-ecommerce` (Kaggle, Brazilian E-Commerce Public Dataset by Olist).
- Period: historical 2016–2018; it is not live commerce data.
- Currency: BRL; never combine with synthetic AutoInsight Market INR values.
- Licence: review the current Kaggle CC BY-NC-SA 4.0 terms before use or redistribution; preserve attribution and non-commercial/share-alike obligations.

## 2. Nine expected CSV files

1. `olist_orders_dataset.csv`
2. `olist_customers_dataset.csv`
3. `olist_order_items_dataset.csv`
4. `olist_order_payments_dataset.csv`
5. `olist_order_reviews_dataset.csv`
6. `olist_products_dataset.csv`
7. `olist_sellers_dataset.csv`
8. `olist_geolocation_dataset.csv`
9. `product_category_name_translation.csv`

## 3. Acquisition, profile and import command

Run on a trusted local machine. Configure Kaggle CLI authentication locally; do not share or commit its token. Set `DATABASE_URL` to the intended Neon PostgreSQL direct connection string for this controlled import.

```bash
python -m pip install -e .
python -m pip install kaggle
python scripts/acquire_profile_ingest_olist.py --accept-license --ingest-to-postgres
```

For a dataset already downloaded into a local folder:

```bash
python scripts/acquire_profile_ingest_olist.py --skip-download --accept-license --ingest-to-postgres --raw-dir data/raw
```

For profiling only, without database import:

```bash
python scripts/acquire_profile_ingest_olist.py --skip-download --accept-license --profile-only --raw-dir data/raw
```

The script refuses the ingestion stage unless `DATABASE_URL` uses PostgreSQL. It never prints connection secrets.

## 4. Profiling checks

The profiler records:
- Row/column counts, column names and inferred dtypes.
- Missing-value counts and duplicate full rows.
- Duplicate/null business-key rows where a key is defined.
- Date parsing failures and min/max ranges.
- Numeric parsing failures, negative counts and min/max values.
- Review-score bounds.
- Orphans for orders/customer, items/order/product/seller, payments/order and reviews/order.

The geolocation table has no assumed unique row key. ZIP prefix is not treated as a unique location identifier.

## 5. Local profile and source manifest outputs

- `data/exports/olist_profile.json`
- `data/exports/olist_source_manifest.json`

The manifest records source slug, timestamp, file sizes, row counts and SHA-256 hashes. No numeric findings should be published until the real files have been acquired and these outputs reviewed.

## 6. PostgreSQL ingestion and raw-source preservation

The import stores:
- Queryable order-grain facts in `AnalyticsOrderFact` under `OLIST_HISTORICAL`.
- Selected order-level lineage snapshots in `RawSourceRecord`.
- Validation issues and run counters in `DataQualityIssue` and `PipelineRun`.
- Exact original CSV bytes, compressed with gzip, in `olist_source_archives`, one archive row per source file with SHA-256, row/column counts and original/compressed sizes.

The nine original CSVs are preserved as compressed binary source archives in PostgreSQL, not expanded into nine normalized SQL staging tables. The order-grain analytics fact table is the queryable analytical target. Geolocation remains in the source archive and profile; it is not converted into order-grain facts.

Restore the exact source files and verify their hashes with:

```bash
python scripts/export_olist_source_archive.py --output-dir data/restored_olist
```

## 7. Re-run and reconciliation

- Fact upsert key: `(source_id, source_order_id)`.
- Source archive upsert key: `(source_id, file_name)`.
- Re-running the same source updates existing facts/archive rows rather than duplicating them.
- Review `PipelineRun`, `DataQualityIssue`, archive file count, hashes and source-specific dashboard values after import.
- Item price, freight and payment value remain distinct concepts; item order value is not accounting revenue or profit.

## 8. Hosted environment rule

Do not place raw CSVs on Render and assume they persist. Render Free has an ephemeral filesystem. The production `/api/admin/olist/ingest` endpoint returns HTTP 409; use the local script to connect directly to persistent Neon PostgreSQL. The script reads local CSVs, but writes the facts and compressed source archives to Neon.

## 9. Verification status

Local automated tests cover order-grain upsert, archive compression, exact-byte restoration, SHA-256 verification, archive re-upsert, admin-only archive metadata and production refusal of ephemeral Render ingestion. Full Kaggle acquisition and live Neon import remain pending until the owner configures Kaggle CLI access and Neon connection settings. No real dataset findings or hosted row counts are asserted before that run.
