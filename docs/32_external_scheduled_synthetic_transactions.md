# External Scheduled Synthetic Transactions — Upstash QStash

## 1. Why an external scheduler

Render Free web services sleep after inactivity. A process-local thread cannot be relied upon to execute at a future time while the instance is asleep or replaced. AutoInsight therefore exposes a signed HTTP trigger and stores its schedule configuration and execution history in PostgreSQL.

Upstash QStash is the selected external scheduler. Its Free plan currently documents 1,000 messages/day, 10 active schedules and a maximum HTTP response duration of 15 minutes. QStash signs deliveries, supports automatic retries and provides logs/dead-letter handling. The free plan has no production uptime SLA.

Provider references:
- https://upstash.com/pricing/qstash
- https://upstash.com/docs/qstash/features/schedules
- https://upstash.com/docs/qstash/features/retry
- https://upstash.com/docs/qstash/howto/signature
- https://upstash.com/docs/qstash/api-reference/schedules/create-a-schedule

## 2. Application-side configuration

The administrator config stored in `scheduled_transaction_config` includes:
- Enabled/disabled state.
- Daily or weekly cadence.
- IANA timezone.
- Local run time.
- Weekday for weekly runs (Monday=0 through Sunday=6 in the app model).
- Batch size, limited to 1–25 orders.
- Payment-failure and cancellation simulation rates, each limited to 0–50%.
- QStash schedule ID and last successful sync timestamp.

Default state is disabled. The admin console shows the QStash CRON expression, destination URL, signing-key configuration state and schedule sync status.

## 3. Required environment variables

Set in Render:
- `QSTASH_CURRENT_SIGNING_KEY`
- `QSTASH_NEXT_SIGNING_KEY`
- `QSTASH_DESTINATION_URL` (exact deployed URL, including `/api/scheduler/transactions`)

Set locally only when synchronizing the schedule:
- `QSTASH_TOKEN`
- `AUTOINSIGHT_PUBLIC_URL`
- `DATABASE_URL` (the same Neon database that holds the scheduler config)

The application does not need `QSTASH_TOKEN`. It verifies incoming `Upstash-Signature` JWTs against the current and next keys, checks issuer/subject/expiry/not-before, and hashes the raw request body. This matches the official QStash Python receiver verification behavior.

## 4. Create or update the schedule

1. Create a QStash account and copy the token plus current/next signing keys.
2. Set the signing keys and exact destination URL in Render.
3. Save daily/weekly settings in `/admin`.
4. On the local operator machine, set `QSTASH_TOKEN`, `AUTOINSIGHT_PUBLIC_URL` and `DATABASE_URL`.
5. Run:

```bash
python scripts/sync_qstash_schedule.py
```

The script reads the saved Neon config and creates/updates schedule ID `autoinsight-synthetic-transactions` with `Upstash-Cron`, `Upstash-Method: POST`, JSON body `{}`, `Upstash-Retries: 3` and forwarded JSON content type. If the app config is disabled, the script deletes the existing schedule. Re-run it after changing frequency, weekday, timezone or time.

## 5. Execution, retries and idempotency

- QStash sends a signed POST to `/api/scheduler/transactions`.
- The endpoint verifies the signature before any database work.
- The service checks that the configured local schedule is due, allowing a small early-trigger tolerance and a bounded late-delivery window.
- A unique `synthetic-transactions:daily:YYYY-MM-DD` or `synthetic-transactions:weekly:YYYY-Www` record claims the period.
- Each generated order receives a deterministic idempotency key `AUTOINSIGHT-SCHED:{period}:{index}`.
- A successful period is ignored if QStash redelivers it.
- An incomplete/failed period is retried using the original batch/rate snapshot. Already-created order keys are skipped, and the run's totals are reconciled from the stored orders.
- Success returns HTTP 200. Failure and duplicate delivery while another run is still active return a retryable non-2xx response so QStash does not acknowledge an incomplete execution.
- QStash's documented default backoff for three retries is approximately 12 seconds, 2 minutes 28 seconds and 30 minutes 8 seconds. The 15-minute stale-run threshold means a final retry can safely reclaim a run whose original Render process stopped. If the original run completed, the retry sees the success record and is acknowledged as a duplicate.

Execution history is stored in `scheduled_transaction_runs`, not only in QStash logs. It records requested/created/payment-failed/cancelled counts, status, period, timestamps and failure message.

## 6. Limits and operating notes

- Maximum 25 orders per scheduled run.
- One daily or weekly schedule uses one active QStash schedule.
- QStash Free supports retries, but retries consume message quota.
- QStash may redeliver; application idempotency is mandatory and implemented.
- The 15-minute HTTP response allowance is the provider's documented free-plan maximum; the application batch cap is intentionally small.
- Free-tier service availability is not guaranteed by an SLA. Monitor QStash logs/DLQ and database run history.
- The schedule script must be run by an operator after deployment because the app cannot create a QStash schedule without the owner's QStash API token.

## 7. Verification status

Local tests cover signature validity, current/next signing key rotation, body and destination binding, unauthorized requests, daily/weekly due logic, bounded generation, successful duplicate suppression and recovery after a simulated partial failure. The QStash account, live schedule and live Render delivery have not been configured or verified in this release environment.
