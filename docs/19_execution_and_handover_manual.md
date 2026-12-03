# Execution and Handover Manual

## 1. Delivered entry points

| Resource | Location |
|---|---|
| Storefront | `http://127.0.0.1:8000/` |
| Operations dashboard | `http://127.0.0.1:8000/dashboard` |
| OpenAPI | `http://127.0.0.1:8000/docs` |
| Health check | `http://127.0.0.1:8000/health` |
| API application | `app/main.py` |
| Database models | `app/models.py` |
| Incremental ETL | `app/services/pipeline.py` |
| Marketplace rules | `app/services/marketplace.py` |
| Analytical API | `app/services/analytics.py` |
| Tests | `tests/` |

## 2. Demo identities

- **Administrator:** `admin@autoinsight.local` — password equals `ADMIN_PASSWORD` in `.env`; development fallback is `ChangeThisAdminPassword!2026`.
- **Demo customer:** `demo.customer1@autoinsight.local` — password `CustomerDemo!2026`.
- 24 fictional customers are seeded for simulation. Register a new account to demonstrate sign-up.

The demo admin password is a development fallback. Set `ADMIN_PASSWORD` before the first start or rotate an existing account with `python scripts/set_admin_password.py`. Replace `APP_SECRET` before sharing or exposing the system. Demo customer credentials exist only for local demonstration.

## 3. Environment and startup sequence

1. Install Python 3.11+.
2. Create/activate virtual environment.
3. Install `requirements.txt`.
4. Copy `.env.example` to `.env`, set a unique `APP_SECRET` (32+ characters) and change `ADMIN_PASSWORD` before the first application start.
5. Start server with `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload`.
6. The app creates the schema and initial categories/sellers/products/demo accounts.
7. Optional: run `python scripts/seed_demo_transactions.py --count 250`.
8. Execute `python scripts/run_pipeline.py` or use dashboard control.

## 4. Database selection

SQLite is the tested out-of-box option. MySQL 8 is configured using `DATABASE_URL` but needs local database installation and integration verification. See the Deployment Specification and `database/mysql_init.sql`.

## 5. Olist source acquisition

No Olist raw data is included in this handover. Follow the source acquisition instructions, check the dataset licence and run the profiling script before ingestion. Geolocation is intentionally excluded from the current fact model.

## 6. Business KPI interpretation

The central amount KPI is **eligible item order value**. It is not accounting revenue. Olist values remain BRL and historical; synthetic values are INR-like demo values. Do not combine them. Olist payment records do not expose a payment authorization success flag.

## 7. Verified versus pending

**Verified:** application imports; schema creation in SQLite; 18 automated tests passed; checkout/stock/payment/idempotency/cancellation behaviour; incremental rerun; Olist ingestion transformations with a synthetic CSV fixture; 25 synthetic-order local smoke run (23 paid, 2 payment-failed); first ETL loaded 25 facts and second unchanged ETL run loaded 0; public and administrator API smoke endpoints returned HTTP 200.

**Pending user environment verification:** real Olist profiling and ingestion; MySQL 8 connection and concurrent test; Power BI Desktop visual build; long-running scheduler checks; interactive browser testing (local Chromium navigation was blocked by this execution environment); Windows-specific browser/driver testing.

## 8. Ownership and next decisions

The project owner should retain local database backups and Kaggle credentials, choose whether to use SQLite or install MySQL, acquire Olist under their Kaggle account, and build/refresh the PBIX in Power BI Desktop. The codebase and documentation are packaged independently of the raw Olist dataset.


## Database schema migrations

The application uses Alembic revisions under `migrations/`. The default application startup applies pending migrations. A complete existing database created by the original `create_all()` implementation is adopted at the initial revision. For manual operations use:

```bash
python -m alembic current
python -m alembic history
python -m alembic upgrade head
```

Always back up a persistent database before applying a new migration.

## Hosted deployment

See `docs/22_public_cloud_deployment_guide.md` for the Render + Neon deployment procedure and free-tier limitations. Do not use SQLite for the hosted service because the Render Free filesystem is ephemeral.
