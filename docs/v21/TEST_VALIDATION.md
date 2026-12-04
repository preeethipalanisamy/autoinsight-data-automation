# V21 test and resource validation

## Local validation

The following checks were run on the packaged V21 source:

- `python -m pytest tests/test_v21_data_intelligence_studio.py tests/test_business_reporting.py tests/test_api_integration.py tests/test_public_admin_split.py tests/test_v20_release_regressions.py tests/test_v18_network_efficiency.py` — **28 passed** with one Starlette/AnyIO deprecation warning (152.61 seconds).
- `python -m compileall -q app tests` — passed.
- `node --check app/static/dashboard.js` and `node --check app/static/public-dashboard.js` — passed.
- `git diff --check` — passed.

The tests cover the public data workflow and report endpoints, admin authorization and operational scope, report aggregation, API integration, public/admin separation, release regressions, and existing network-efficiency safeguards. The checks do not measure live database egress or hosted process memory.

## Resource-oriented review

- Synthetic pipeline execution remains capped at 100 records per run.
- The Data to Decisions screen uses the existing compact dashboard payload and aggregate workflow counts. Detailed reports are requested on demand and use grouped SQL results rather than loading the full analytical fact history into application memory.
- Marketplace admin requests a compact aggregate summary and loads one management tab at a time. The page does not add a recurring polling timer.
- No paid service, new dependency, background worker, report persistence table, or schema migration was introduced.
- Full historical Olist ingestion remains dataframe-based; repeated large historical imports should be avoided on a 512 MB service without additional bounded processing work.

## Deployment checks not performed locally

No Render deployment, Neon connection, live browser session, hosted resource measurement, or production verification was performed. After deploying separately, verify health endpoints, administrator login, one public workflow refresh, one bounded pipeline execution, report CSV download, Neon transfer, and Render memory under representative load.
