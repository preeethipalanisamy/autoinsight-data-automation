# V23 Technical Architecture

## Runtime flow

```text
New Neon database
  └─ Render startup: Alembic migrations + reference catalogue/customer seeds
      └─ QStash signed callback (every 30 minutes)
          ├─ one idempotent synthetic order for the UTC slot
          ├─ simulated low-stock replenishment (bounded and cooldown protected)
          ├─ up to 40 due order lifecycle transitions
          └─ incremental analytics page (up to 100 orders)
               ├─ raw order snapshots + order-grain analytics facts
               └─ compact SQL aggregates → public dashboard and reports
```

## Continuous order generation

`app/services/continuous_marketplace.py` generates at most one order for each UTC schedule slot. A `continuous_order_slots` row claims the slot before work begins, and the order has a deterministic idempotency key. A callback retry therefore reuses the same order rather than creating another. The customer query is restricted to synthetic customer identities and capped at 50; the active product catalogue query is capped at 60. Each new order chooses one to three in-stock products and uses the existing simulated payment and cancellation behavior.

The process is disabled unless `CONTINUOUS_ORDERS_ENABLED=true`. QStash is configured for one callback schedule, defaulting to every 30 minutes. The interval can be 10, 12, 15, 20, 30, or 60 minutes. Start at 30 minutes (48 planned deliveries/day). Five-minute scheduling is intentionally unsupported in this release. Each QStash retry consumes another message.

## Inventory simulation

Successful checkout atomically decrements inventory; failed payment does not. Eligible cancellation restores reserved units. Before the scheduled order, the service scans at most 60 active products in low-stock order. For each SKU at/below reorder level, it tops stock toward 30 units, adding at most 20 units per event, and only if the SKU has not had a simulated restock in the preceding three days. A unique slot/SKU event key makes this idempotent. `/api/admin/inventory/restocks` exposes a bounded, authenticated event history. These events are fictional and do not indicate a supplier purchase.

## QStash callback and pipeline

The existing signed `/api/scheduler/order-lifecycle` endpoint orchestrates continuous order generation, due lifecycle processing (maximum 40 rows), and the existing incremental pipeline (maximum 100 order rows). No resident Render worker or per-order QStash messages are used. The result reports counts and slot outcome. `app/services/pipeline.py` maps orders to analytics facts and raw snapshots; SQL aggregate functions produce dashboard metrics.

## Fresh database and data isolation

Deploy V23 using a new Neon project and connection string. On first start, Alembic creates the schema and the application seeds categories, sellers, the 60-item synthetic catalogue, opening inventory, and non-login synthetic customer profiles. There are no imported order records in this new database. The existing Neon database is not modified. `docs/v23/NEW_DATABASE_DEPLOYMENT.md` gives the sequence.

## Free-tier controls and limits

- Neon transfer is the primary monitoring concern. Each callback uses small bounded reads/writes; analytics queries remain SQL aggregates, and dashboard responses remain cached/compact. These safeguards reduce expected transfer but cannot guarantee that public traffic stays under 5 GB/month.
- Render stays one Uvicorn worker and 512 MB free memory; work is synchronous, bounded, and avoids dataframe processing in the live path.
- QStash default: 48 scheduled deliveries/day, at most one retry each; free quota published as 1,000 messages/day. Keep retries and other QStash workloads in the budget.
- Monitor actual Neon transfer, compute, Render RSS/request logs, and QStash deliveries after deployment. Reduce schedule rate or disable generation if measured use rises faster than expected.
