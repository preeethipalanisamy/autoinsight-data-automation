# AutoInsight V18 — Network Transfer Efficiency and Performance

## Release purpose

V18 reduces avoidable data transfer between Neon PostgreSQL, the FastAPI service on Render, and users' browsers. It is a performance and cost-control release. It does not change the business purpose of AutoInsight, replace the database provider, migrate production data, or reset any database.

The immediate operational trigger is the exhausted 5 GB monthly Neon network-transfer allowance. The Neon console screenshot identifies this as network transfer, not database storage. The database-size chart showed approximately 150 MB for the selected database and approximately 175 MB across databases at the time of the screenshot. These are screenshot estimates, not a current database measurement.

## Implemented changes

1. **Compressed HTTP responses:** FastAPI GZip middleware compresses eligible responses of at least 500 bytes (compression level 6). This reduces Render-to-browser transfer. It does not directly guarantee an equivalent reduction in Neon egress, because database-to-application traffic is a separate network leg.
2. **Combined public analytics endpoint:** `GET /api/analytics/dashboard?source_id=...` returns overview, trends and categories in one response. The public dashboard no longer makes three separate analytics calls for one refresh.
3. **Combined protected admin analytics endpoint:** `GET /api/admin/dashboard?source_id=...` returns overview, trends, categories and operations in one authenticated response. Existing individual endpoints remain for compatibility.
4. **Short public cache:** the combined public endpoint sets `Cache-Control: public, max-age=45, stale-while-revalidate=30`. The browser can reuse a recent response instead of requesting it again immediately. A data update may therefore take up to the cache window to appear; manual refresh requests a fresh representation subject to normal browser cache semantics.
5. **Less frequent admin polling:** automatic refresh interval changed from 30 seconds to 120 seconds and is paused while the document is hidden. Returning to the tab triggers a refresh.
6. **Less frequent public polling:** the public dashboard does not run a background polling timer; it refreshes on initial load, source selection, explicit refresh and return to a visible tab.
7. **Database-side category aggregation:** PostgreSQL expands and aggregates JSON category allocations in SQL, returning at most 12 category rows to Python instead of transferring every analytical fact's category JSON to the application. SQLite uses `json_each` for local tests. A portable streaming fallback remains for other dialects.
8. **Request diagnostics:** request logs include response content length when available, content encoding, duration and process RSS. Streamed/unknown content length is explicitly marked; this is not a direct Neon egress meter.

## Important distinction: two network legs

- **Neon egress:** Neon database to Render application. This is the allowance implicated by the Neon warning. The database-side SQL aggregation and avoiding redundant database calls are the key V18 controls for this leg.
- **Application egress:** Render application to browser. GZip, compact combined responses, caching and less frequent refreshes reduce this leg. Do not assume all Render-to-browser bytes are counted as Neon network transfer.

## What is not claimed

- No exact historical breakdown of the 5 GB usage is available from the supplied screenshots.
- No exact percentage or GB saving is claimed until production traffic is measured.
- GZip is not a substitute for reducing rows read from Neon.
- Existing V17 individual analytics endpoints are retained, so third-party clients using them are not automatically consolidated.
- Management list endpoints are not yet fully cursor-paginated in this release; the current admin interface still loads bounded lists from its existing endpoints. Further pagination can be a later measured optimization.
- Neon production behaviour and actual egress savings cannot be verified locally without connecting to the user's Neon project. No production database was accessed or modified.

## Verification performed

The focused V18 and regression test command is recorded in the release report. Local SQLite tests verify payload shape, source validation, admin authorization and GZip negotiation. They do not simulate Neon billing or prove production egress reduction.

## Deployment and cache behaviour

Deploy V18 only to a separate/new Neon project after the owner chooses that path. Do not point V18 at the exhausted project as part of this release test. The public analytics cache is short-lived and contains only public aggregate analytics. Admin dashboard responses are authenticated and are not marked publicly cacheable.

## Operational monitoring after deployment

For the first several days, record:
- Neon monthly network transfer and daily increments.
- Render request volume and latency.
- Admin/public dashboard refresh frequency.
- Largest API response content lengths where available.
- Slow database statements and rows scanned/returned, using Neon query monitoring where available.

Compare usage over equivalent traffic periods before attributing a reduction to V18. Account for visitors, test activity, scheduled ETL and data refresh frequency.
