# AutoInsight V17 — Implementation and Release Specification

## Release intent

V17 is an incremental hardening release based on the V16 production observations. The active product workflow is a fictional INR marketplace with event-driven transactional records, a separately labelled synthetic historical analytical dataset, incremental ETL, quality controls and dashboards.

## Source architecture

| Source ID | Purpose | Lifecycle | Currency | Notes |
|---|---|---|---|---|
| `AUTOINSIGHT_HISTORICAL` | Pre-generated historical analytical baseline | One-time, idempotent initialization | INR | 1,000 synthetic order-grain facts; clearly labelled simulation; separate from transactional marketplace orders |
| `AUTOINSIGHT_SYNTHETIC` | Current marketplace activity | Event-driven + administrator-triggered batches | INR | Real application interactions, simulated payment outcomes and customer accounts |
| `OLIST_HISTORICAL` | Legacy archive | Retired from active V17 selection/workflow | BRL | Existing Neon rows are retained; no destructive migration is included |

The historical generator inserts facts and raw lineage in batches of 100. It does not fabricate transactional orders, inventory movements, or actual payments. It uses pre-seeded synthetic customer profile keys. This distinction is deliberate: historical analytical observations are not represented as live customer purchases.

## Synthetic customer profiles

Application initialization creates 24 `CUS-SYN-*` profiles when they do not already exist. These are data identities for synthetic transaction attribution, not public demo-login accounts. They receive an unshared random password hash; no common password is distributed. Normal customer registration and authentication remain available. The simulator selects across active non-admin customers, including these profiles and registered customers.

## Memory and transaction hardening

- Batch generation preloads the active product catalogue and inventory relationships once per request instead of querying the full catalogue for each order.
- The incremental pipeline retrieves at most 100 eligible orders per invocation. Its composite timestamp/ID watermark resumes subsequent pages on later runs.
- Historical fact generation commits at most 100 rows per transaction and is idempotent by source/order key.
- The existing marketplace order creation transaction remains the authority for stock validation and atomic stock decrement. Cached catalogue data is only used to choose candidates; order creation revalidates inventory in SQL.
- No migration deletes Olist rows, customers, orders, facts, raw records, or quality incidents.

## Authentication and sign-out

- Administrator sign-out already existed in V16 and remains available.
- Customer sign-out clears the browser's customer token and cached user identity, updates the account label, closes account overlays and returns the storefront to signed-out state.
- Access tokens are stateless JWTs; browser sign-out removes the local token but does not revoke a token copied elsewhere. Server-side token revocation is outside this release's current auth model.

## Operational behaviour

- `/health` reports application version `0.2.0`.
- `/ready` remains a database reachability check.
- Olist ingestion remains blocked on hosted production environments; Olist is not the active historical source for V17.
- Continuous synthetic transaction generation remains retired. Batch generation remains explicitly administrator-triggered.

## Validation status

Verified locally for this package:

- Python compilation: passed (`compileall` over application, scripts and tests).
- JavaScript syntax: passed for storefront, admin dashboard and public dashboard scripts.
- Focused automated tests: 36 passed across the V17 hardening, manual batch, marketplace, incremental pipeline and frontend safety test modules. The modules were run separately because a combined invocation exceeded the execution window; the full repository suite is not claimed as passed.
- Historical initializer: tested against a disposable SQLite database. First run inserted exactly 1,000 facts and 1,000 raw lineage rows; second run inserted zero duplicates and retained exactly 1,000 facts.
- Bounded ETL: a dedicated test verifies a 105-order backlog is processed as 100 rows followed by 5 rows.

No production deployment, Render memory-stability result, or live Neon migration is claimed by this document. The 1,000-row historical initializer must be run once from a trusted machine with the intended `DATABASE_URL` after deploying the V17 application and confirming the synthetic customer profiles exist.

## Deployment safety

1. Keep Render Auto-Deploy disabled until the release package is reviewed and committed by the project owner.
2. Do not reset, drop, truncate, or recreate the Neon database.
3. Deploy the application code first and verify `/health`, `/ready`, customer/admin sign-in, and marketplace browsing.
4. Run `python -m scripts.seed_synthetic_history` once from a trusted local environment configured for the existing Neon database.
5. Verify exactly 1,000 `AUTOINSIGHT_HISTORICAL` facts and raw lineage records; rerunning the initializer must insert zero duplicates.
6. Run one incremental pipeline execution and verify live synthetic records still load independently.
7. Verify historical and live source selectors, customer selection across generated orders, and customer sign-out.
8. Monitor Render events. Do not increase batch sizes if an OOM event occurs.

## Known limitations and outstanding verification

- The 512 MB Render Free limit has not been proven stable by this code change; production memory profiling is required.
- Synthetic historical facts are analytical seed data, not transactional `orders` rows. Their source is clearly distinguished to prevent confusing them with marketplace transactions.
- Customer sign-out is client-side token removal, not cryptographic JWT revocation.
- The full automated suite must complete successfully before this package is considered release-ready.
