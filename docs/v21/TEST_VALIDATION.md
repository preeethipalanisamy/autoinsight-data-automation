# V21 test and resource validation

## Local validation

The following local checks were run before opening the pull request:

- `python -m pytest tests/test_v21_data_intelligence_studio.py tests/test_v20_release_regressions.py tests/test_v18_network_efficiency.py` — **14 passed** (one Starlette/AnyIO deprecation warning).
- `python -m compileall -q app scripts migrations` — passed.
- `node --check` for `dashboard.js`, `store.js`, `product.js` and `public-dashboard.js` — passed.
- `git diff --check` — passed.

The Studio source checks confirm it consumes the combined administrator payload, exposes the bounded pipeline action, reuses the current profile and issue summaries, and creates reports only on request. Existing V18 tests cover aggregate dashboard payloads and the cached public response. These checks do not prove live database egress or hosted process memory.

## Resource-oriented review

- Synthetic pipeline page size remains 100 records per execution with the timestamp/ID watermark.
- Studio refresh does not add API requests beyond the existing administrator dashboard refresh and serialized marketplace management fetches.
- No browser polling timer, server worker, new dependency, materialized report table or schema migration was introduced.
- Trend, category, overview, profile and lineage calculations continue to use the existing compact SQL queries and grouped results.
- Full historical Olist ingestion remains dataframe-based and is not a safe way to repeatedly refresh large source files on a 512 MB service without additional bounded processing work.

## Deployment checks not performed locally

No Render deployment, Neon connection, database migration, live browser session, real database-transfer measurement or Render RSS measurement is represented as completed. After a separate deployment, verify `/health`, `/ready`, administrator login, a single Studio refresh, one bounded pipeline execution, report CSV download, Neon network transfer, and Render memory under representative load.
