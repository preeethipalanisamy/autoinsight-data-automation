# Public Cloud Deployment Guide — Render + Neon + QStash

## 1. Deployment topology

- **Application:** Render Free Web Service (FastAPI, one Uvicorn worker).
- **Database:** Neon PostgreSQL; Render is not the persistent data store.
- **Scheduler:** Upstash QStash Free schedule delivers signed HTTP requests to the application.
- **Public surfaces:** `/` marketplace and `/dashboard` read-only analytics.
- **Protected surface:** `/admin` login and administrator-only management/ETL/simulator controls.
- **Health:** `/health` liveness and `/ready` database readiness.
- **Local development:** SQLite remains the zero-setup default.

The Render blueprint is `render.yaml`. It does not provision Neon or QStash accounts and contains no credentials.

## 2. Free-tier operating constraints

Render Free web services spin down after 15 minutes without inbound traffic and have an ephemeral filesystem. A sleeping service may take about one minute to wake. The hosted application therefore must use Neon for all persistent state and must not depend on a process-local thread to run unattended work.

Neon Free currently lists 100 CU-hours per project per month, 1 GB of storage per project and compute scale-to-zero after inactivity. QStash Free currently lists 1,000 messages/day, 10 active schedules and up to 15 minutes for an HTTP response. QStash retries failed deliveries and signs each request. Free plans do not provide a production uptime SLA; quotas and terms can change.

Provider references (verify current console limits before deployment):
- https://render.com/docs/free
- https://render.com/docs/deploy-fastapi
- https://neon.com/pricing
- https://upstash.com/pricing/qstash
- https://upstash.com/docs/qstash/features/schedules
- https://upstash.com/docs/qstash/features/retry
- https://upstash.com/docs/qstash/howto/signature

## 3. Create Neon PostgreSQL

1. Create a Neon project in a region reasonably close to Render's Singapore region.
2. Create or select the application database and role.
3. Keep a **direct** connection string for controlled migrations and the local Olist import script. Use TLS (`sslmode=require`).
4. Use a pooled connection string for the web service if provided by Neon; verify the app's connection behavior after deployment.
5. Keep the connection strings private. Never paste them into chat or commit them.

The application normalizes `postgres://` and `postgresql://` URLs to the Psycopg 3 SQLAlchemy dialect.

## 4. Prepare GitHub source

1. Extract the release ZIP and create/choose the `autoinsight-data-automation` Git repository.
2. Confirm `.env`, Kaggle credentials, QStash tokens, raw data, database files, caches and evidence exports are not committed.
3. Commit source, migrations, docs and `render.yaml`.
4. Connect the repository to Render.

## 5. Create the Render service

1. In Render, choose **New → Blueprint** or create a Web Service from the repository.
2. Apply `render.yaml` and choose the Free plan.
3. Configure:
   - `DATABASE_URL`: Neon PostgreSQL connection string.
   - `ADMIN_PASSWORD`: unique owner-controlled password.
   - `APP_SECRET`: generated unique secret (minimum 32 characters).
   - `QSTASH_CURRENT_SIGNING_KEY` and `QSTASH_NEXT_SIGNING_KEY`: copied from the QStash console.
   - `QSTASH_DESTINATION_URL`: exact deployed URL, e.g. `https://<service>.onrender.com/api/scheduler/transactions`.
4. Keep `ENABLE_IN_PROCESS_SCHEDULER=false`, `ENABLE_IN_PROCESS_SIMULATOR=false`, and `SEED_DEMO_CUSTOMERS=false`.
5. Deploy and inspect build/runtime logs.

Alembic applies pending migrations on startup. Do not use SQLite for the hosted service.

## 6. Configure QStash unattended transactions

1. Create an Upstash account and enable QStash Free.
2. Copy the current and next signing keys into Render as `QSTASH_CURRENT_SIGNING_KEY` and `QSTASH_NEXT_SIGNING_KEY`.
3. Set `QSTASH_DESTINATION_URL` to the exact public endpoint URL. This is checked against the signed `sub` claim.
4. Sign in at `/admin` and configure daily or weekly execution, IANA timezone, time, batch size (maximum 25), payment-failure rate and cancellation rate. Save the settings.
5. On a trusted local machine, set `DATABASE_URL` to the same Neon database, `QSTASH_TOKEN` to your QStash API token and `AUTOINSIGHT_PUBLIC_URL` to the Render base URL. Then run:

```bash
python scripts/sync_qstash_schedule.py
```

The script creates or updates the stable schedule ID `autoinsight-synthetic-transactions`. If scheduled generation is disabled in the admin settings, rerunning the script deletes the QStash schedule. The QStash token is used locally and is not stored in Render.

QStash schedule details:
- Destination: `https://<service>.onrender.com/api/scheduler/transactions`
- Method: POST
- Body: `{}`
- Cron: displayed in the admin panel, including `CRON_TZ=...`
- Retries: 3
- Delivery authentication: QStash `Upstash-Signature` JWT, verified against both signing keys and the raw request body.

The endpoint processes the bounded batch synchronously so QStash sees a success only after the database run has succeeded. A failed run returns a retryable non-2xx response. The database stores a unique day/week idempotency key and deterministic per-order idempotency keys; duplicate delivery cannot create duplicate orders. Each execution is also recorded in `scheduled_transaction_runs`.

QStash is an external dependency. Its free plan has no production SLA. Inspect QStash logs/DLQ and the application's persisted run history; do not equate a configured schedule with a proven successful execution.

## 7. Acquire, profile and ingest Olist into Neon

Do not upload the raw CSVs to Render or depend on Render's ephemeral `data/raw` folder. Use the local-to-Neon script from a trusted machine:

```bash
python -m pip install -e .
python -m pip install kaggle
# Configure the Kaggle CLI locally using your own Kaggle account token.
# Set DATABASE_URL to the Neon direct PostgreSQL URL.
python scripts/acquire_profile_ingest_olist.py --accept-license --ingest-to-postgres
```

The script downloads `olistbr/brazilian-ecommerce`, validates the nine expected CSVs, profiles missingness/duplicates/keys/dates/numeric ranges/relationships, writes a JSON profile and SHA-256 source manifest locally, runs migrations and ingests order-grain analytical facts into Neon. It also stores gzip-compressed copies of all nine original CSV files in the `olist_source_archives` PostgreSQL table. `AnalyticsOrderFact` remains the queryable order-grain analytical target; the source archives preserve the exact CSV bytes but are not nine normalized SQL tables.

To restore the archived CSVs from Neon and verify each SHA-256:

```bash
python scripts/export_olist_source_archive.py --output-dir data/restored_olist
```

The Kaggle source is subject to its current dataset licence. Review the CC BY-NC-SA 4.0 terms, attribution and non-commercial restrictions before use or redistribution. Do not commit the CSVs, archive blobs or Kaggle token.

## 8. Public deployment verification checklist

Do not call the application publicly deployed until each check has been run against the actual Render URL and Neon database:

1. `/health` responds successfully.
2. `/ready` confirms PostgreSQL connectivity.
3. `/` loads products and supports registration/login.
4. `/dashboard` loads without admin credentials and only calls public read APIs.
5. `/admin` displays the login screen; management APIs reject anonymous and customer tokens.
6. A customer can place a simulated checkout; order, payment and inventory changes persist in Neon.
7. Admin ETL can run and update analytics facts.
8. A restart/redeploy does not lose customers, orders, facts, source archives or scheduled run history.
9. QStash test delivery produces a persisted scheduled run; duplicate delivery is ignored; failed delivery retries safely.
10. Run `scripts/browser_live_smoke.py` against the live URL and inspect desktop/mobile screenshots and browser console errors.

## 9. Known constraints and owner actions

- Render Free is a portfolio/demo hosting target, not a production SLA.
- QStash Free has quotas and no production SLA.
- The local Olist acquisition/import script requires a locally configured Kaggle CLI and Neon credentials.
- Actual Render/Neon deployment, QStash account/schedule creation and public browser verification require owner account authorization.
- The repository and deployment credentials were not available to this build environment at V15 creation; no public URL or live service result is claimed.

Never send database passwords, Kaggle API tokens, QStash API tokens or signing keys in chat.
