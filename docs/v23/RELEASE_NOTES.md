# AutoInsight V23.0.0 Release Notes

## Fresh launch

V23 targets a new Neon database. The existing Neon database and its historical orders are not reset or modified by this package. On the first Render startup against an empty database, Alembic applies the schema and the application seeds the 60-product catalogue, sellers, categories, inventory opening levels, and synthetic customer identities. There are no prior orders in that new database.

## Scheduled simulation

The single signed QStash callback is scheduled every 30 minutes. When enabled, each UTC half-hour slot creates at most one synthetic order. The slot ledger and order idempotency key prevent duplicate creation when QStash retries. Each callback also checks at most 40 due order transitions and runs one incremental analytics page capped at 100 orders.

Successful simulated purchases reduce stock, failed payments do not, and eligible cancellations restore stock. At a low-stock threshold, the callback may record a simulated top-up of at most 20 units for a SKU, to a target of 30, with a three-day cooldown. The Admin-only endpoint `/api/admin/inventory/restocks` returns recent replenishment events. This is fictional inventory behavior, not supplier integration.

Continuous generation defaults to disabled in `render.yaml`. Enable it only after the new database is connected, migrations and startup are successful, and QStash signing keys are configured. The QStash sync script creates the half-hour schedule with one retry maximum. The expected load is 48 scheduled deliveries per day before retries; retries count against the QStash quota.

## Storefront updates

- Header Analytics navigation opens `/dashboard` directly, with an additional analytics call-to-action in the hero.
- Product detail imagery now maps the complete set of catalogue image keys used by the storefront. Unknown image keys fall back to the neutral box image rather than the shoe image.

## Resource notes

The scheduled design intentionally creates low-volume activity. It uses one callback, one order at most per slot, bounded lifecycle work, a bounded incremental pipeline, aggregate analytics SQL, and small capped catalogue/customer reads. These controls reduce expected usage but do not guarantee that a Neon project remains under its monthly transfer allowance. Measure Neon transfer and compute after deployment before changing the interval or volume.
