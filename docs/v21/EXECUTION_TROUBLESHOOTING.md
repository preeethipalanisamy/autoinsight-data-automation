# V21 execution and troubleshooting reference

## Run locally

1. Use the project Python environment and install the pinned ranges in `requirements.txt`.
2. Configure a local SQLite `DATABASE_URL`, a unique `APP_SECRET`, and an administrator password. Do not use production credentials for local tests.
3. Start with `python -m uvicorn app.main:app --reload` and open `/admin`.
4. Sign in as an administrator, choose the intended source and open **Data Intelligence Studio**.
5. Review the profile state, run the incremental pipeline only when appropriate, inspect quality and lineage, and use Business reports to generate a date-bounded report.

## Troubleshooting

- **Studio shows READY but no run exists:** no pipeline has completed yet. The profile and analytics summaries can still be reviewed. Run the pipeline manually to process eligible marketplace orders.
- **Pipeline reports records remain:** each invocation is intentionally capped at 100 orders. Run another manual execution when needed; the composite cursor resumes work. Avoid a rapid repeated schedule.
- **A quality check says REVIEW:** open Data quality & lineage and inspect the check name, issue rule and source-to-target reconciliation. Historical quality events can include resolved issues; they are event history, not necessarily current defects.
- **Report action returns a date error:** ensure start date is on or before end date and that the selected source is supported.
- **Admin dashboard refresh is slow:** it loads one compact analytics bundle and serially loads marketplace management lists. Avoid adding repeated manual refreshes while an existing request is running.
- **Render memory or Neon transfer rises during Olist work:** the legacy CSV ingestion still uses dataframe joins and full target-key preloads. Stop repeated historical re-ingestion and inspect source scope and database usage before trying again.
- **Hosted assets look stale:** Render auto-deploy is disabled in `render.yaml`; confirm the intended branch is deployed before testing. No deployment is implied by this release branch.

## Operational limits

Studio status is derived at refresh time; it is not a persisted workflow run or scheduler. A report is generated when requested and is not saved as a report-history record. Synthetic pipeline work is incremental and bounded; the historical Olist loader has a distinct local acquisition/import path.
