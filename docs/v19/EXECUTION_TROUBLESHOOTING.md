# AutoInsight V19 — Execution and Troubleshooting Handbook

## Local setup
1. Use Python 3.13 where available.
2. Create and activate a virtual environment.
3. Install `requirements.txt`.
4. Configure environment variables in a local, untracked `.env` file; never commit secrets.
5. Run migrations with `alembic upgrade head`.
6. Start the app with `uvicorn app.main:app --reload`.
7. Verify `/health` and `/ready` before testing the UI.

## Production deployment sequence
1. Review the source archive and run local tests.
2. Commit/push V19 to GitHub only after the release is approved by the project owner.
3. Keep Render Auto-Deploy disabled; deploy manually from the Render dashboard.
4. Confirm Render uses the intended Neon pooled `DATABASE_URL`.
5. Check Render deploy logs and `/ready`.
6. Sign in as administrator and inspect source selection, dashboard briefing and pipeline history.
7. Run one pipeline reconciliation and compare raw/fact/order counts before generating additional test data.
8. Verify Neon storage, compute and network transfer after the test.

## Safe V18-to-V19 reconciliation
- Do not reset or delete the watermark.
- Do not truncate orders, raw snapshots or analytics facts.
- First record counts for `orders`, `raw_source_records` (`entity_name='orders'`) and `analytics_order_facts` for `AUTOINSIGHT_SYNTHETIC`.
- Run the bounded pipeline once.
- Compare the count of missing raw snapshots and missing facts before and after.
- Existing analytics facts should be updated, not duplicated; the unique source/order identity should remain stable.
- If counts diverge, stop repeated runs and inspect the latest `pipeline_runs.message`, `data_quality_issues`, and affected order codes.

## Common issues
- **Dashboard shows no values**: confirm the source selector is `AUTOINSIGHT_SYNTHETIC` for marketplace activity. Historical sources are intentionally separate and may contain no rows.
- **Pipeline loads zero rows**: verify whether rows are already reconciled; inspect the raw/fact lineage counts before assuming failure.
- **Late-arriving records**: confirm the record is missing a raw snapshot or analytics fact. V19 reconciliation explicitly checks those gaps.
- **Readiness fails**: inspect database connectivity and migration logs; do not repeatedly restart without understanding the error.
- **502 responses**: inspect Render logs around the exact timestamp, instance, memory and request path. A single screenshot without the timestamp is insufficient to establish a root cause.
- **Neon usage rises**: stop manual batch generation, inspect repeated pipeline execution and query volume, then compare compute, storage and transfer metrics.
- **Memory pressure**: avoid parallel workers and large unbounded imports. Record peak RSS during the representative workflow.

## Security precautions
Never paste passwords, password hashes, bearer tokens, cookies, `APP_SECRET`, QStash signing keys or full database connection strings into chat, logs or source control.
