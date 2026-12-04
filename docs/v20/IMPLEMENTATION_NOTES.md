# AutoInsight V20 implementation notes

## Storefront reliability
- Restored the missing `loadProducts` implementation used by storefront initialization, search, sort and retry.
- Added bounded, lazy-loaded product photography using external image URLs; Neon stores no image binaries.
- Added an explicit empty state and retry action rather than leaving a permanent loading message.
- Removed the duplicate sign-out action from the My Orders panel.
- Prevented stale local user metadata from being treated as an authenticated session before `/api/auth/me` validates the token.
- Added Escape and explicit close handling for overlays and dialogs.

## Admin workspace navigation
- Separated Analytics Workspace from Marketplace Management.
- Marketplace management is no longer rendered beneath every analytics tab.

## Resource constraints
- Product images are external and lazy-loaded; image delivery still uses visitor bandwidth, not Neon database storage/transfer.
- Product listing remains a single bounded API request, with a short-lived browser cache hint.
- No new always-on worker, database polling loop, or recurring batch generator was added.

## Order lifecycle automation
- Automatic lifecycle advancement is intentionally not enabled by default in this release. Render Free web services can sleep, so an in-process timer cannot guarantee execution. A reliable lifecycle processor requires an authenticated external scheduler and a defined order-ID activation boundary so existing historical/test orders are not unexpectedly advanced. Do not enable it until the QStash schedule and lifecycle policy are configured and tested.

## Optional scheduled order lifecycle
- Added a bounded, signature-verified QStash endpoint at `POST /api/scheduler/order-lifecycle`.
- It advances only `paid`, `processing`, and `shipped` orders whose database ID is greater than `ORDER_LIFECYCLE_MIN_ORDER_ID`.
- Seller/category IDs select deterministic simulated fulfilment intervals; each transition uses the existing status-history and fulfillment-event service.
- It processes at most 40 orders per invocation and is disabled unless explicitly enabled.
- Required Render variables: `ORDER_LIFECYCLE_ENABLED=true`, `ORDER_LIFECYCLE_MIN_ORDER_ID=<current maximum orders.id before creating new test orders>`, `ORDER_LIFECYCLE_DESTINATION_URL=<exact public endpoint URL>`, plus QStash current/next signing keys. Configure an external QStash schedule at a modest cadence (e.g. every 5 minutes).
- Set the minimum order ID to the current maximum `orders.id` immediately before enabling the scheduler. Never leave it at the default zero on a database containing existing orders.
- This is a simulated fulfilment lifecycle, not live courier integration. Render Free sleep can delay transitions until the next scheduler invocation; no exact real-time SLA is promised.
- Every invocation has one bounded database query and at most 40 transition commits; avoid more frequent schedules on the free database tier.
