# V22 Execution and Troubleshooting Reference

## Safe clean launch

1. Back up the intended Neon database and confirm the app is pointed to the same Neon project and branch.
2. Run `python scripts/reset_marketplace.py`. This applies pending schema migrations, reports the records the reset would remove, and does not apply the clean reset.
3. Review the target database and preview. Apply only when the counts and target are correct: `python scripts/reset_marketplace.py --apply --confirm-clean-reset`.
4. Save the printed `lifecycle_activation_order_id_boundary` value. The reset preserves the product/seller/customer/admin reference records and restores all product stock using the catalog's category profile.
5. Confirm operational orders and the AutoInsight synthetic/historical fact, snapshot, quality, incremental-run, and watermark counts are zero. Olist archive rows may remain. Confirm product and inventory records remain and have stock.
6. Deploy V22 through the hosting workflow. The included Render blueprint has `autoDeploy: false`; a repository upload alone does not prove deployment.
7. Keep `ORDER_LIFECYCLE_ENABLED=false` until the deployed callback and QStash signatures are verified. Keep manual generation in Admin; there is no recurring batch generation.

The reset script is deliberately separate from app startup. Running the app does not delete marketplace records.

## QStash order-lifecycle setup

Use one hourly QStash schedule to invoke the signed `/api/scheduler/order-lifecycle` endpoint. It processes at most 40 due order transitions and then runs one incremental analytics page capped at 100 orders. This is how customer checkouts reach analytics on Render while in-process scheduling remains off. It does not generate orders.

In Render, set `ORDER_LIFECYCLE_ENABLED=true`, the reset's `ORDER_LIFECYCLE_MIN_ORDER_ID` boundary, `ORDER_LIFECYCLE_DESTINATION_URL` to the exact public URL plus `/api/scheduler/order-lifecycle`, and the current/next QStash signing keys. Keep the app's public endpoint HTTPS-only. On a trusted local operator machine, set `QSTASH_TOKEN`, `AUTOINSIGHT_PUBLIC_URL`, the matching destination, `ORDER_LIFECYCLE_ENABLED=true`, the same order boundary, and `SCHEDULER_TIMEZONE`; then run `python scripts/sync_qstash_schedule.py`.

To disable lifecycle scheduling, set the local `ORDER_LIFECYCLE_ENABLED=false` and run the sync script; it removes both the V22 lifecycle schedule and the legacy recurring synthetic-batch schedule. The QStash token stays local and must not be pasted into chat, committed, or placed in Render.

The schedule makes 24 planned deliveries a day, with one configured retry. Monitor the Upstash usage panel because retries and other QStash products in the same account also consume quota. A delayed transition may be up to about one hour late before delivery/network latency.

## Admin-generated batches

Open Admin and sign in. Select any integer between 25 and 100 on the batch slider. Payment failure, cancellation, and quality-training rates are adjustable in bounded ranges. The API enforces count limits regardless of the page controls.

Generated batches use synthetic customer profiles, current timestamps, in-stock products and simulated payment methods. Real visitors' registered accounts are used for their own checkouts, not assigned randomly to generated activity. A successful simulated payment reserves inventory. A failed payment does not deduct stock. Cancellations restore applicable stock.

After order generation, V22 runs one incremental analytics page of up to 100 eligible orders. Customer checkouts are collected on the next hourly signed QStash callback; until then, Admin can use Run pipeline. The API result reports both the batch count and pipeline result. If the pipeline reports an error, orders may already have been created; inspect Admin order and pipeline records before retrying the batch. Use the separate Run pipeline control only to resume pending records, not to recreate the batch.

## Reset scope

The reset clears operational orders and their payment, order-item, status-history, and fulfillment-event rows; AutoInsight synthetic and historical analytics facts and raw snapshots; their quality events and incremental pipeline runs; the synthetic watermark; and old scheduled transaction run history. It preserves unrelated Olist archive facts, snapshots, and metadata, along with customer identities, products, inventory rows, sellers, categories, and admin accounts. It disables any legacy scheduled-transaction setting in the database.

The reset does not reach into Upstash to delete schedules. The sync script removes the known old recurring batch schedule when run with generation disabled. It also cannot change Render environment settings; keep lifecycle disabled until the boundary and signing setup are reviewed.

## Resource monitoring

- **Render:** the blueprint keeps one worker and disables in-process background simulation/scheduling. Watch Render service metrics and logs during batch generation and lifecycle callbacks. Free instances can restart or sleep; do not rely on local filesystem state.
- **Neon:** monitor project network transfer and compute in the Neon Console. Analytics use SQL aggregates, incremental fact processing, and a 90-second browser cache. Avoid repeated manual refreshes while testing. Public traffic remains an external variable, so the app cannot guarantee monthly transfer below the plan cap.
- **QStash:** one hourly active schedule keeps ordinary planned delivery volume low. Inspect delivery attempts and retries after enabling; disable the schedule if messages approach the free allowance.
- **Batch size:** keep each operation within 25–100 as enforced by both the UI and API. Do not use direct database bulk generation for the hosted demo.

## Common issues

- **Historical dataset option still appears:** verify that the deployed Render commit is V22.0.0, not the V21.1 ZIP. Deployment is manual under the current blueprint.
- **Batch button rejects count:** supported input is any whole number from 25 to 100. The same rule is enforced server-side.
- **Some orders created but pipeline failed:** check the pipeline run message and order rows before retrying; the order creation commits independently per order to keep stock reservations consistent.
- **Fewer than requested orders created:** inspect stock levels. Orders require active in-stock products; failed payments leave inventory unchanged, while successful ones reserve stock.
- **Orders exist but analytics are behind:** review the `pipeline` object returned from Generate batch and Admin pipeline run history. Each run processes at most 100 orders.
- **Order stages do not advance:** confirm lifecycle is enabled only after reset, the boundary is correct, the HTTPS destination matches exactly, QStash keys are current/next, and the hourly schedule exists. Inspect QStash delivery logs and Render request logs.
- **QStash signature rejected:** check the exact callback URL and current/next signing keys; never disable signature validation to make a test pass.
- **Resource usage is unexpectedly high:** stop repeated refreshes and batch submissions; check Neon transfer, Render metrics, and QStash attempts before continuing.
