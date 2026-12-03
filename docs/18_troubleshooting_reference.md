# Troubleshooting Reference

| Symptom | Likely cause | Resolution |
|---|---|---|
| `ModuleNotFoundError: app` | Command launched outside project root or wrong interpreter | `cd` to project root, activate `.venv`, run `python -m uvicorn ...` |
| Port 8000 already in use | Another process owns port | Stop the earlier process or run with `--port 8001` |
| SQLite unable to open database | Parent folder missing or permissions issue | Ensure `data/` exists and user has write permission; app creates parent for default URL |
| MySQL `Access denied` | Wrong user/password or grants | Confirm credentials and grant the DB user access to `autoinsight_db` |
| MySQL driver import failure | `pymysql` not installed | `python -m pip install -r requirements.txt` |
| MySQL unknown database | DB not created | Execute `database/mysql_init.sql`, confirm URL database name |
| Admin login rejected | `.env` password differs from assumed demo default | Check `ADMIN_PASSWORD`; for an existing account run `python scripts/set_admin_password.py` from the project root |
| Customer cannot checkout | Not authenticated or invalid/empty bag | Sign in, add an active product, verify quantity |
| Checkout returns 409 | Stock depleted/changed or idempotency key reused by another customer | Refresh catalogue; retry with a new request key; do not reuse another user's key |
| Failed payment does not reduce stock | Intended business rule | Payment failure is recorded; no stock reservation is made |
| Cancellation blocked | Order has already shipped/delivered/failed | State transition restriction is working as designed |
| Dashboard has no metrics | No orders have been generated or ETL has not run | Generate sample transactions, run the pipeline, select synthetic source |
| Second ETL loads zero | No new/changed orders since watermark | Expected idempotent behaviour; create an order or change a lifecycle status |
| Olist ingestion says files missing | CSVs not extracted to `data/raw/` or filenames differ | Use Kaggle CLI script and compare exact filenames from the missing-file message |
| Olist profile script returns exit 2 | One or more expected CSVs missing | Review `missing_files`; acquire the entire Kaggle archive |
| Olist memory use is high | Source files large, especially geolocation | The loader excludes geolocation; close other processes and ensure enough RAM; use CSV chunking as a future enhancement |
| Olist category names are untranslated | Translation CSV missing or schema differs | Add original `product_category_name_translation.csv`; profile columns before rerunning |
| Scheduled refresh stops | Host app stopped/suspended or process error | Restart server; inspect latest pipeline run; scheduled thread is process-local |
| Automatic simulation not running | Simulator was never started or app shut down | Start it from admin dashboard; inspect simulator error/status |
| Power BI connector cannot connect | MySQL not running, URL/port/firewall/grants wrong | Test DB connection independently; verify MySQL service and read permissions |
| CSS Google font not loaded | No internet access | System fallbacks are configured; layout remains functional |

## Recovery cautions

Do not delete `data/autoinsight.db`, pipeline watermarks or Olist raw files just to clear an error. Back up the database first. Do not alter order facts manually to simulate a successful data-quality fix; correct the source or transformation and rerun.


## Schema migrations

The default application startup applies pending Alembic revisions from `migrations/`. Before a schema change, back up the database, inspect `python -m alembic history`, and verify `python -m alembic current` after deployment. Do not edit an already-applied revision; create a new revision.
