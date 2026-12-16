# Public Analytics and Administrator Access Separation

## 1. Route model

| Route | Audience | Authentication | Capability |
|---|---|---|---|
| `/` | Everyone | None | Marketplace catalogue and customer workflow |
| `/dashboard` | Recruiters, visitors, customers | None | Read-only analytics for one selected source at a time |
| `/admin` | Administrators | Admin sign-in | ETL, data quality, pipeline operations, simulator, reports, scheduler and management |

The public dashboard uses `/api/analytics/overview`, `/api/analytics/trends` and `/api/analytics/categories`. These endpoints return aggregate analytical values, not customer contact details or operational management records.

The administrator console uses `/api/admin/*` endpoints. Those routes continue to use the `require_admin` dependency. The public dashboard does not load the administrator JavaScript or call management, simulator, scheduler, ETL or quality-incident APIs.

## 2. Source and currency separation

- `AUTOINSIGHT_SYNTHETIC` is simulated marketplace data, reported in INR.
- `OLIST_HISTORICAL` is a separate historical Brazilian dataset, reported in BRL.
- The selector switches the complete dashboard source; metrics from the two sources are never added together.
- Public KPI labels describe eligible item order value, not accounting revenue or profit.

## 3. Security checks

Automated API tests verify:
- `/dashboard` serves the public dashboard without the admin login form.
- `/admin` serves the administrator login page.
- Public aggregate analytics endpoints work without a bearer token.
- `/api/admin/operations`, scheduler settings and Olist archive metadata reject anonymous requests and customer tokens.
- Olist local-file ingestion is refused in production so a Render ephemeral filesystem cannot be mistaken for persistent data storage.

The admin HTML shell is reachable so the sign-in form can render. Actual management data and actions remain protected by server-side API authorization; client-side hiding is not treated as a security boundary.

## 4. Browser verification

V15 visual checks used Chromium at 1365×900 and 390×844 with representative mocked API responses. Screenshots are stored in `evidence/browser_visual_mock/`. No JavaScript errors or horizontal overflow were detected in the checked marketplace/public dashboard/mobile layouts. This is frontend visual evidence only, not a live server/browser acceptance test.

For live testing after deployment, use `scripts/browser_live_smoke.py` with `AUTOINSIGHT_BASE_URL` and, optionally, admin credentials supplied through environment variables. Never store those credentials in the repository.
