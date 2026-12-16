# Operational Runbook

## 1. Start the platform

From the project root:

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env`, change `APP_SECRET` and `ADMIN_PASSWORD`, then run:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open `http://127.0.0.1:8000/` for the storefront and `http://127.0.0.1:8000/dashboard` for operations. API schema: `http://127.0.0.1:8000/docs`.

## 2. Generate demonstration transactions

In a second terminal with the environment activated:

```bash
python scripts/seed_demo_transactions.py --count 250 --seed 20261202
python scripts/run_pipeline.py
```

This creates synthetic persisted orders then loads their analytics facts. It does not generate real marketplace evidence.

## 3. Start/stop the automatic simulator

Sign in to the dashboard as administrator. Use **Start automatic mode** to generate the configured transactions per tick. Use **Pause** to stop generation. A pipeline scheduler runs independently at the configured interval while the FastAPI process is running.

## 4. Run a manual pipeline refresh

Dashboard → **Run pipeline now**, or:

```bash
curl -X POST http://127.0.0.1:8000/api/admin/pipeline/run \
  -H "Authorization: Bearer YOUR_ADMIN_TOKEN"
```

A token can be obtained through `/api/auth/login` using the administrator email/password.

## 5. Ingest historical Olist

1. Download from https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce with the user's own Kaggle account.
2. Extract CSVs into `data/raw/` without renaming the required files.
3. Run `python scripts/profile_olist_dataset.py` and inspect `data/exports/olist_profile.json`.
4. Confirm source licence and attribution.
5. Sign in to dashboard, select **Ingest Olist files**, or call `POST /api/admin/olist/ingest`.
6. Select `Olist · Historical public dataset` in the analytics source selector.

## 6. Run automated tests

```bash
python -m pytest -q
```

## 7. Stop and preserve state

Stop the server with Ctrl+C. SQLite state remains in `data/autoinsight.db`. Back up the database before manually editing/resetting it. Stop/pause the simulator before creating a backup to avoid concurrent writes.

## 8. Demo order-to-report demonstration

1. Start the API.
2. Open storefront and browse categories.
3. Register or use a demo customer.
4. Add a product to bag and simulate successful checkout.
5. Confirm order status and reduced inventory.
6. Open dashboard as admin and run ETL.
7. Confirm the synthetic source order count/value changed.
8. Run a second ETL and verify no unchanged new records were loaded.
9. Trigger a quality scenario and inspect the issue list.
10. Show run metrics and source ID to the interviewer.


## Administrator credential recovery

- Set `ADMIN_PASSWORD` in `.env` before the first application start; it is only used when the initial administrator row is created.
- To rotate an existing local administrator password, run `python scripts/set_admin_password.py` and enter a new password of at least 14 characters twice.
- Set `APP_SECRET` to a unique random value of at least 32 characters before sharing the application. Changing it invalidates existing bearer tokens but does not change stored account passwords.
- `APP_ENV=production` refuses to start with the built-in development secret or default admin password.


## Common operator commands

| Command | Purpose | Expected result |
|---|---|---|
| `python scripts/seed_demo_transactions.py --count 100 --seed 20261202` | Create reproducible synthetic test orders | Prints created/paid/payment-failed totals and `AUTOINSIGHT_SYNTHETIC` |
| `python scripts/run_pipeline.py` | Run one incremental synthetic ETL pass | Prints read/loaded/updated/rejected/duplicate counters |
| `python scripts/export_analytics.py` | Export current analytical facts to CSV | Writes source-labelled exports beneath `data/exports/` |
| `python scripts/profile_olist_dataset.py` | Profile user-acquired Olist CSV files | Writes `data/exports/olist_profile.json` or reports missing required files |
| `python scripts/set_admin_password.py` | Rotate an existing administrator password | Updates only the administrator password hash after confirmation |


## Schema migrations

The default application startup applies pending Alembic revisions from `migrations/`. Before a schema change, back up the database, inspect `python -m alembic history`, and verify `python -m alembic current` after deployment. Do not edit an already-applied revision; create a new revision.


## Generate a business report

Run from the project root with the intended database environment configured:

```bash
python scripts/generate_business_report.py --source-id AUTOINSIGHT_SYNTHETIC --days 30
```

Use `--source-id OLIST_HISTORICAL` for the historical dataset, and optionally supply `--start-date YYYY-MM-DD` and `--end-date YYYY-MM-DD`. JSON and CSV outputs are written to `data/exports/business_reports/` by default. To schedule recurring file generation, configure cron or Windows Task Scheduler to invoke the script; no hosted scheduler or notification delivery is provisioned by this application.

## V15 public analytics and administrator access

- Public analytics: open `/dashboard`; it does not require administrator credentials.
- Administrator console: open `/admin`; sign in with the owner-configured admin account.
- Public aggregate endpoints are `/api/analytics/overview`, `/api/analytics/trends` and `/api/analytics/categories`.
- Management, simulator, ETL, scheduler configuration, issue detail and archive metadata endpoints remain under `/api/admin/*` and require administrator authorization.

## Configure unattended synthetic transactions

1. Create Upstash QStash and copy current/next signing keys to Render.
2. Set `QSTASH_DESTINATION_URL` to the exact public endpoint URL.
3. Save daily/weekly schedule settings in `/admin` (maximum 25 orders per run).
4. On a local machine, set `QSTASH_TOKEN`, `AUTOINSIGHT_PUBLIC_URL` and `DATABASE_URL` to the Neon connection; run `python scripts/sync_qstash_schedule.py`.
5. Confirm QStash schedule and test delivery, then inspect `/admin` execution history.
6. To disable the schedule, turn it off in `/admin` and rerun the sync script; it removes the QStash schedule.

QStash delivers signed requests and retries non-2xx responses. Application run history and deterministic order idempotency keys are authoritative. Inspect QStash logs/DLQ as well as `scheduled_transaction_runs`.

## Acquire and import Olist into Neon

Do not rely on Render `data/raw/` storage. From a trusted local machine with Kaggle CLI credentials and a Neon direct connection string in `DATABASE_URL`, run:

```bash
python scripts/acquire_profile_ingest_olist.py --accept-license --ingest-to-postgres
```

The script profiles all nine CSVs, writes `olist_profile.json` and `olist_source_manifest.json`, loads Olist order-grain facts and archives gzip-compressed source CSV bytes in PostgreSQL. Restore/verify later with:

```bash
python scripts/export_olist_source_archive.py --output-dir data/restored_olist
```

Never commit the raw files, generated exports, Kaggle token or Neon connection string.

## Live browser acceptance

Install optional browser support with `pip install -e '.[browser]'` and `playwright install chromium`. Set `AUTOINSIGHT_BASE_URL`; optionally set `AUTOINSIGHT_ADMIN_EMAIL` and `AUTOINSIGHT_ADMIN_PASSWORD` in the shell; then run `python scripts/browser_live_smoke.py`. It tests marketplace, public dashboard, admin login (if credentials provided), mobile horizontal overflow and captures screenshots under `evidence/live-browser/`.
