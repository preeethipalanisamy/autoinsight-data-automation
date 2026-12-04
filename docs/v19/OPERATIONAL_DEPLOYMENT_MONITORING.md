# AutoInsight V19 — Operations, Deployment and Monitoring

## Deployment ownership
The project owner performs GitHub pushes and Render deployments. The application blueprint sets `autoDeploy: false` to align with the manual release process.

## Health checks
- `/health`: process health endpoint.
- `/ready`: readiness endpoint including database readiness.
- Render deploy logs: application startup, Alembic migration and Uvicorn startup.

## Monitoring checklist
- Render: deploy status, restart history, HTTP 5xx around observed timestamps, peak memory/RSS and response latency.
- Neon: storage, compute hours, network transfer, connection count and query performance.
- Application: pipeline run status/duration/read/load/update/reject counts; data-quality issue events; raw-to-fact reconciliation; active low-stock items.

## Resource guardrails
- Render memory hard limit: 512 MB. Operational target: below 400 MB; this is a target and must be verified with measurements.
- Use one worker and bounded ETL.
- Avoid generating large batches repeatedly. Manual generation is limited by request validation to at most 250 orders per batch.
- No continuous in-process simulator or scheduler is enabled in production by default.
- Do not use Neon as an image/blob store.

## Release acceptance
A release is not considered production-verified until the user deploys it and the live health, pipeline reconciliation, storefront and admin workflows are checked against the production database. Local automated tests do not substitute for this live validation.
