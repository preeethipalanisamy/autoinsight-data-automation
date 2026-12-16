# Olist Acquisition, Profiling and Persistent PostgreSQL Ingestion

## 1. Source

Dataset: `olistbr/brazilian-ecommerce` on Kaggle, commonly referred to as the Brazilian E-Commerce Public Dataset by Olist. The project uses the historical 2016–2018 dataset. It is not a current feed and does not represent AutoInsight Market's synthetic INR transactions.

Review the dataset's current CC BY-NC-SA 4.0 licence before download, use or redistribution. Attribution and non-commercial/share-alike obligations apply. Do not commit the raw files or Kaggle credentials.

## 2. Acquisition prerequisites

- A Kaggle account with permission to access the dataset.
- Kaggle CLI installed locally (`python -m pip install kaggle`).
- Kaggle API authentication configured on the operator's machine. Do not paste the token into ChatGPT or commit it.
- A Neon PostgreSQL database and a local `DATABASE_URL` pointing to the intended persistent database for the ingestion run.
- Sufficient local disk and memory to profile the full CSV collection.

## 3. One-command acquisition, profile and ingest

From the project root:

```bash
python -m pip install -e .
python -m pip install kaggle
python scripts/acquire_profile_ingest_olist.py --accept-license --ingest-to-postgres
```

The command downloads the official Kaggle dataset into `data/raw/`, extracts it, requires all nine expected CSV files, profiles them, writes local profile/manifest outputs, applies migrations and imports to PostgreSQL.

If the dataset was downloaded manually or is already present:

```bash
python scripts/acquire_profile_ingest_olist.py --skip-download --accept-license --ingest-to-postgres --raw-dir data/raw
```

To profile without database ingestion:

```bash
python scripts/acquire_profile_ingest_olist.py --skip-download --accept-license --profile-only --raw-dir data/raw
```

The script refuses the ingestion stage unless `DATABASE_URL` uses PostgreSQL. It does not print the connection string.

## 4. Profile outputs

- `data/exports/olist_profile.json`
- `data/exports/olist_source_manifest.json`

The manifest includes source dataset slug, acquisition timestamp, licence reminder, file byte sizes, row counts and SHA-256 hashes. The profiler checks columns/dtypes, missingness, duplicate rows, duplicate/null keys, date validity/ranges, numeric ranges, review-score bounds and six relationships (orders/customers, items/orders/products/sellers, payments/orders, reviews/orders).

No actual row counts or quality findings should be quoted until the operator has run the script against the acquired dataset and reviewed these outputs.

## 5. Persistent PostgreSQL storage model

The ingestion writes:
- `AnalyticsOrderFact`: queryable order-grain facts for `OLIST_HISTORICAL`.
- `RawSourceRecord`: selected order-level provenance snapshots used by existing lineage reconciliation.
- `DataQualityIssue` and `PipelineRun`: recorded validation issues and ingestion execution metrics.
- `OlistSourceArchive`: nine original CSV files stored as gzip-compressed binary payloads in PostgreSQL, with SHA-256, row/column counts and byte-size metadata.

The archive preserves exact source CSV bytes and can be restored with verification:

```bash
python scripts/export_olist_source_archive.py --output-dir data/restored_olist
```

The nine source CSVs are preserved in a compressed archive table, not expanded into nine normalized SQL staging tables. `AnalyticsOrderFact` is the queryable analytical target. Geolocation is retained in the source archive and profiled; it is not converted into order-level facts.

## 6. Why import from a local machine

Render Free filesystems are ephemeral. The script reads local CSVs and connects directly to Neon PostgreSQL; it does not copy source data to the Render instance. After import, the source archive and analytical facts remain in Neon across Render restarts/redeploys.

The hosted `/api/admin/olist/ingest` endpoint deliberately returns HTTP 409 in production with instructions to use this local-to-Neon path.

## 7. Re-run behavior and reconciliation

The ingestion is an order-grain upsert keyed by `(source_id, source_order_id)`. Re-running the same source updates existing facts rather than duplicating them. The source archive upserts by `(source_id, file_name)` and updates its hash/contents when a source CSV changes.

After ingestion:
1. Review the profile JSON and manifest.
2. Review the returned ingestion counters and `PipelineRun`.
3. Review `DataQualityIssue` records.
4. Confirm the nine archive entries through the admin Olist archive panel/API.
5. Reconcile fact counts, eligible item order value and source-specific BRL labeling.
6. Export the archive and verify SHA-256 if a restoration check is required.

## 8. Verification status

Automated tests verify Olist order-grain upsert behavior, compressed source-file persistence, SHA-256 preservation, archive re-upsert, admin-only archive metadata and production refusal of ephemeral Render CSV ingestion. The full Kaggle download and live Neon import have not been executed in this environment because no Kaggle credentials or Neon connection string are available. No Olist data findings or hosted row counts are claimed.
