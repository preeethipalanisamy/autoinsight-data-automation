# AutoInsight V21 — Data Intelligence Studio and marketplace refresh

## Product changes

- Added the Data Intelligence Studio to the administrator analytics workspace. It presents a guided profile → prepare and validate → inspect quality and lineage → analyze and share workflow.
- Studio status uses the existing compact, authenticated administrator dashboard response. It does not download order facts to the browser or make a second set of profiling and lineage requests.
- Added a manual incremental pipeline action in the Studio. It calls the existing pipeline, which reads at most 100 synthetic orders per execution and advances its composite timestamp/ID cursor.
- Linked profile, quality and report steps to their existing administrator views and controls. Reports remain generated on request and are not persisted as a new dataset.
- Refined the marketplace and administrator visual system with responsive workflow cards, clearer hierarchy, stronger action states, rounded surfaces and restrained forest-green contrast. Existing navigation, checkout, analytics and marketplace management controls remain in place.

## Resource policy

- No paid APIs, paid services, new runtime packages, recurring worker, database schema migration or new persistence layer were added.
- SQL-side aggregates and existing dashboard payloads remain the basis for analytical views. The pipeline remains bounded and incremental.
- The Olist CSV ingestion path still uses pandas dataframes and preloads existing target keys. V21 does not invoke or expand that path. Its memory profile should be revisited before using it for a large historical refresh on the 512 MB Render instance.
- Actual Neon transfer use and Render peak RSS require a live deployment and cannot be inferred from local checks.

## Validation record

See `TEST_VALIDATION.md` for commands and observed results. Live Render, Neon, browser acceptance and hosted memory/transfer measurements are not asserted by this release.
