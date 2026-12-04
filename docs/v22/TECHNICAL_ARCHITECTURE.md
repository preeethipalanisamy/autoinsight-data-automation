# V22 Technical Architecture

## Activity and analytics path

There is one active analytics source, `AUTOINSIGHT_SYNTHETIC`.

```text
Customer checkout ─┐
                   ├─> orders + line items + simulated payment ─> bounded incremental pipeline
Admin batch ───────┘                                              ├─> raw_source_records
                                                                  ├─> analytics_order_facts
                                                                  └─> pipeline_runs / quality events
Public Data to Decisions ─> compact SQL aggregates and source lineage
```

The Admin batch API requires an authenticated administrator and validates 25–100 records. It draws generated orders from non-login synthetic customer identities only, reuses a bounded product catalogue read, and accepts only available stock. Payment failure and cancellation probabilities are configurable. The event timestamps use current application time rather than backdated historical windows.

An optional low-rate quality-training event records a `SIMULATED_*` warning tied to the batch's pipeline run. It leaves the operational order, payment, and snapshot intact; it is an explicitly simulated reporting signal, not an ETL-detected defect in mutated source data.

## Incremental analytics

`run_incremental_pipeline` reads at most 100 synthetic orders using an `(updated_at, id)` cursor and a reconciliation path for missing facts/snapshots. It upserts facts and raw order snapshots in the same source scope. The manual batch triggers one pipeline pass, which is sufficient for a clean launch with a maximum batch of 100. The Admin Run pipeline action remains available for backlog recovery. Public dashboard metrics are computed in SQL and returned as a compact payload.

## Order lifecycle and QStash

Paid orders receive a due timestamp from seller service tier, product handling profile, category modifier, quantity modifier, and a stable order/item hash. After each successful transition, a new due timestamp is assigned for the next stage. The signed QStash endpoint queries only due orders after the activation boundary and processes at most 40 per request. The same hourly callback then runs one incremental analytics page, capped at 100 orders, so customer checkouts are reflected without a resident Render scheduler or public polling.

V22 uses one hourly QStash schedule, not one message per order or status. The schedule checks due database rows, runs bounded incremental analytics, and invokes a compact HTTP handler. It is disabled by default and is independent of manual batch creation. A maximum of one QStash retry is configured in the sync script. This design stays far below the free message allowance in ordinary operation while leaving room for delivery retries and other account traffic.

## Clean launch reset

`app.services.clean_reset.reset_marketplace_to_launch_state` performs the transactional reset. `scripts/reset_marketplace.py` initializes schema, ensures reference data for a fresh installation when applying, previews counts by default, and requires two explicit flags to apply. It deletes activity in foreign-key-safe order, clears AutoInsight synthetic/historical ETL state while preserving unrelated Olist archive facts and snapshots, restores category-based stock, disables the old recurring batch config, and prints the last pre-reset order ID for the QStash safety boundary.

The script does not alter hosted environment variables or contact QStash. Database backups and later deployment actions remain operator responsibilities.

## Resource profile

- Render: one Uvicorn worker, existing compact connection pool, no dataframe-based code in the live marketplace workflow, and no active in-process order simulator on Render. The legacy local Olist ingestion path imports pandas only when explicitly invoked; production rejects that path.
- Neon: bounded order batches and fact pages, aggregate SQL, limited API payloads, no historical full reload, and 90-second browser caching on the dashboard endpoint.
- QStash: one hourly schedule and 40-row processing cap; no per-order scheduled messages and no high-frequency poller.
- Public analytics: read-only, one source, no client-side row export; CSV reports are generated from bounded date ranges and SQL aggregates.

Resource ceilings are design targets, not a guarantee against arbitrary public traffic. Actual plan usage must be checked in Render, Neon, and Upstash dashboards.
