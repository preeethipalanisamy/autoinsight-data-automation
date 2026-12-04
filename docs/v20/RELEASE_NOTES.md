# AutoInsight V20 — Stabilization and experience release

## Storefront
- Fixed the missing product-list loader that prevented product cards from rendering.
- Added retry and empty-result states so product loading cannot remain indefinitely in a generic loading state after an API error.
- Added lazy-loaded externally hosted product photography with a local visual fallback.
- Product detail pages now use product photography instead of relying only on symbolic glyphs.
- Removed the duplicate Sign out control from My Orders.
- Authentication now treats the server-validated `/api/auth/me` response as authoritative rather than trusting stale local user metadata.
- Transient order-history API failures no longer automatically clear a valid customer session.
- Added explicit close handling and Escape-key support for dialogs and drawers.

## Administrator experience
- Added distinct Analytics Workspace and Marketplace Management destinations.
- Marketplace management no longer appears beneath every analytics tab.
- Health endpoint now reports the release version from `VERSION`.

## Simulated order lifecycle
- Added an optional, bounded, QStash-signature-verified order lifecycle endpoint.
- It uses deterministic seller/category service profiles and writes transitions through the existing order lifecycle service.
- It is disabled by default and requires an explicit minimum order-ID boundary, so existing test and historical orders are not unexpectedly advanced.
- Render Free sleep may delay execution; this is a simulation, not real courier tracking.

## Resource controls
- No always-on worker or in-process polling loop was added.
- Lifecycle processing is capped at 40 candidate orders per invocation.
- Product images are delivered by an external image CDN and loaded lazily; this avoids storing image binaries in Neon but still consumes visitor bandwidth.
- No database reset, destructive migration, or seed-on-production change was introduced.

## Validation status
- JavaScript syntax checks: passed for storefront, product detail and admin dashboard scripts.
- Python compile checks: passed for application, scripts and migrations.
- Focused tests: 25 passed for V20 regressions, existing frontend safety and marketplace tests; 6 API integration tests passed; 22 security, migration, analytics, network-efficiency and scheduler tests passed.
- Full repository suite: not completed in a single run within the available execution window.
- Live Render, Neon, QStash and browser interaction verification: pending user deployment and environment configuration.
