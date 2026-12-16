# Deployment and Environment Specification

## 1. Local environment

- Python 3.11 or later.
- SQLite for zero-service local execution.
- MySQL 8 optional through PyMySQL.
- PostgreSQL/Neon through Psycopg 3.
- Optional Playwright/Chromium for live browser verification.

## 2. Database configuration

`DATABASE_URL` selects the database:
- SQLite: `sqlite:///./data/autoinsight.db`
- MySQL: `mysql+pymysql://USER:PASSWORD@HOST:3306/autoinsight_db?charset=utf8mb4`
- PostgreSQL/Neon: `postgresql://USER:PASSWORD@HOST/DB?sslmode=require`

Use a Neon direct URL for the controlled Olist import/migration script and the appropriate pooled endpoint for the hosted web app where configured.

## 3. Environment variables

| Variable | Local default | Hosted configuration |
|---|---|---|
| `DATABASE_URL` | SQLite file | Neon PostgreSQL URL |
| `APP_SECRET` | Development placeholder | Unique Render-generated secret, at least 32 characters |
| `APP_ENV` | `development` | `production` |
| `ADMIN_PASSWORD` | Development seed password | Unique owner-supplied secret |
| `ENABLE_IN_PROCESS_SCHEDULER` | `true` | `false` |
| `ENABLE_IN_PROCESS_SIMULATOR` | `true` | `false` |
| `SEED_DEMO_CUSTOMERS` | `true` | `false` |
| `SCHEDULER_TIMEZONE` | `Asia/Kolkata` | Default timezone for first scheduler config row |
| `QSTASH_CURRENT_SIGNING_KEY` | Empty | QStash current signing key |
| `QSTASH_NEXT_SIGNING_KEY` | Empty | QStash next signing key |
| `QSTASH_DESTINATION_URL` | Empty; request URL used | Exact public `/api/scheduler/transactions` URL |
| `QSTASH_TOKEN` | Not required by app | Local-only token for `scripts/sync_qstash_schedule.py`; do not put in source or Render unless specifically needed |
| `AUTOINSIGHT_PUBLIC_URL` | Not set | Local-only base URL used by QStash sync script |

The app verifies QStash JWT signatures with both current and next keys. The schedule-creation script uses `QSTASH_TOKEN` on the operator machine; the application does not need that API token to receive signed deliveries.

## 4. Hosted access surfaces

- `/`: public marketplace.
- `/dashboard`: public read-only analytics; no admin token required.
- `/admin`: administrator sign-in and management console.
- `/api/analytics/*`: public aggregate analytics endpoints only.
- `/api/admin/*`: administrator-only endpoints.
- `/api/scheduler/transactions`: QStash-signed external delivery endpoint.

## 5. Olist source persistence

Raw Olist CSVs are acquired and profiled locally. The local script writes analytical facts and selected order provenance to Neon and archives all nine source CSV byte streams as gzip blobs in `olist_source_archives`. The archive is recoverable through `scripts/export_olist_source_archive.py`. It is not a normalized nine-table raw warehouse.

## 6. Verification status

- SQLite: automated tests and local integration tests run.
- MySQL 8: configuration prepared; live integration not verified.
- PostgreSQL/Neon: driver, migrations and import path implemented; live Neon connection not verified in this release environment.
- Render: blueprint and deployment instructions present; live deployment not performed.
- QStash: signature verification, schedule sync script and idempotent execution path implemented/tested locally; no QStash account/schedule configured.
- Browser: Chromium visual/responsive checks executed against mocked API responses; live deployment browser testing remains pending.
