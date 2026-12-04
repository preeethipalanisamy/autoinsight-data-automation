# AutoInsight V19 — Release Notes

## Release intent
V19 strengthens AutoInsight as a governed, business-oriented analytics product. It is designed to explain what the data says, what it does not say, and which practical business checks should follow. The analyst briefing is deterministic and traceable to source-specific dashboard aggregates; it is not an LLM and does not invent findings.

## Implemented in this V19 working build
- Incremental ETL now reconciles operational orders missing either an analytics fact or raw order snapshot, even when their `updated_at` value is behind the existing watermark. This repairs the V18 late-arriving-record pattern without resetting the watermark or deleting data.
- Synthetic batch generation now separates simulated business-event time (`created_at`) from real record-change time (`updated_at`).
- The batch endpoint reports requested and created counts separately; the UI already displays the created count.
- Admin dashboard source defaults to `AUTOINSIGHT_SYNTHETIC`, and the API default matches. Historical sources remain selectable.
- Admin dashboard adds SQL-side operational data profiling (line-item completeness, negative totals, payment-record presence, product/inventory linkage and failed-payment counts).
- Public and admin analytics gain clearly labelled section tabs; marketplace management remains a separate area. The current combined dashboard API payload is retained to avoid multiplying API calls.
- Admin dashboard adds a plain-language analyst briefing with observations, recommended review actions, evidence values and limitations.
- Refresh button now communicates its loading state and reports refresh errors in the dashboard status line.
- Storefront removes the redundant Categories navigation and category filter strip while retaining category data in the database and admin catalogue.
- Customer order history has a separate My orders navigation destination; account action is sign-in/sign-out only.
- Payment-failed orders no longer offer normal fulfilment tracking, and failed checkout feedback uses a failure symbol rather than the success symbol.
- Duplicate sign-out control in order history removed.
- Render blueprint `autoDeploy` is set to false to match the manually controlled deployment workflow.

## Important limitations / not represented as completed
- No live Render deployment has been performed from this working build.
- No live Neon database repair has been run. The first V19 pipeline run is expected to reconcile missing V18 rows using non-destructive upserts; verify counts before and after.
- Full regression suite has not completed in one invocation due execution time limits. See `TEST_VALIDATION.md`.
- Product photography is not yet wired to a hosted image CDN. Current catalogue imagery remains the existing lightweight placeholder artwork. Do not store binary product images in Neon.
- Public and admin analytics are still served as bundled dashboard responses; visual section navigation/lazy API loading is not yet a full split into independent endpoint requests.
- Unified sign-in across customer/admin entry points and cross-customer tracking isolation remain additional verification items.

## Deployment policy
Build and inspect locally first. User manually uploads the release to GitHub and deploys through Render. Keep Render Auto-Deploy disabled. Update only the `DATABASE_URL` in Render when intentionally switching databases; never run a destructive database reset.
