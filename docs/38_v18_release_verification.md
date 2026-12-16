# AutoInsight V18 — Release Verification

## Release classification

**PARTIALLY VERIFIED — local application tests passed; production Neon transfer behaviour remains unverified.**

## Test command

`PYTHONPATH=. python -m pytest -q tests/test_v18_network_efficiency.py tests/test_analytics_consistency.py tests/test_api_integration.py`

Result: **13 passed**.

Additional focused regression command:

`PYTHONPATH=. python -m pytest -q tests/test_v18_network_efficiency.py tests/test_api_integration.py tests/test_public_admin_split.py tests/test_analytics_consistency.py`

Result: **17 passed**.

Static checks:
- `python -m compileall -q app` — passed.
- `node --check app/static/dashboard.js` — passed.
- `node --check app/static/public-dashboard.js` — passed.

A full repository test run was attempted with `PYTHONPATH=. python -m pytest -q` but did not finish within the five-minute execution window. It printed 47 progress dots before timeout. This is not a full-suite pass and requires follow-up isolation of the slow/hanging test(s).

## V18 focused coverage

- Public dashboard bundle returns overview, trend and category data together.
- Public dashboard response advertises a 45-second cache lifetime.
- Admin bundle requires administrator authentication.
- Non-admin customer is forbidden from admin bundle.
- Unknown public source is rejected.
- GZip content negotiation is enabled.
- Existing API integration, public/admin access and analytics consistency regressions pass in the focused test run.

## Not verified

- Production Render deployment.
- New Neon project connectivity.
- Actual Neon egress reduction in GB.
- Browser-level real user experience under production traffic.
- Complete full-suite test run.
- Performance under concurrent production load.

## Safety

No GitHub push, Render deployment, Neon connection, database migration, data deletion or production data modification was performed during V18 packaging.
