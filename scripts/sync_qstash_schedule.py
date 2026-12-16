"""Install or remove the single 30-minute QStash marketplace automation sweep.

Run locally with QSTASH_TOKEN, AUTOINSIGHT_PUBLIC_URL,
ORDER_LIFECYCLE_DESTINATION_URL and ORDER_LIFECYCLE_ENABLED set. The QStash
token is never sent to or stored by the AutoInsight app.
"""
from __future__ import annotations

import os
import sys

import httpx

SCHEDULE_ID = "autoinsight-marketplace-automation-30m"
LEGACY_SCHEDULE_ID = "autoinsight-synthetic-transactions"


def main() -> int:
    token = os.getenv("QSTASH_TOKEN", "")
    base_url = os.getenv("AUTOINSIGHT_PUBLIC_URL", "").rstrip("/")
    destination = os.getenv("ORDER_LIFECYCLE_DESTINATION_URL", "").strip()
    qstash_url = os.getenv("QSTASH_URL", "https://qstash.upstash.io").rstrip("/")
    timezone = os.getenv("SCHEDULER_TIMEZONE", "Asia/Kolkata")
    interval = int(os.getenv("CONTINUOUS_ORDER_INTERVAL_MINUTES", "30"))
    if interval < 10 or interval > 60 or 60 % interval:
        raise RuntimeError("CONTINUOUS_ORDER_INTERVAL_MINUTES must be 10, 12, 15, 20, 30, or 60.")
    cron = f"CRON_TZ={timezone} */{interval} * * * *"
    enabled = os.getenv("ORDER_LIFECYCLE_ENABLED", "false").lower() == "true"
    continuous_enabled = os.getenv("CONTINUOUS_ORDERS_ENABLED", "false").lower() == "true"
    expected_destination = base_url + "/api/scheduler/order-lifecycle"

    if not token:
        raise RuntimeError("Set QSTASH_TOKEN in your local shell; do not share or commit it.")
    if not base_url.startswith("https://"):
        raise RuntimeError("AUTOINSIGHT_PUBLIC_URL must be the deployed HTTPS Render URL.")
    if destination != expected_destination:
        raise RuntimeError("ORDER_LIFECYCLE_DESTINATION_URL must exactly match the public URL plus /api/scheduler/order-lifecycle.")
    headers = {"Authorization": f"Bearer {token}"}

    if not enabled:
        for schedule_id in (SCHEDULE_ID, LEGACY_SCHEDULE_ID):
            response = httpx.delete(f"{qstash_url}/v2/schedules/{schedule_id}", headers=headers, timeout=30)
            if response.status_code not in (200, 204, 404):
                raise RuntimeError(f"QStash schedule removal failed for {schedule_id}: HTTP {response.status_code} {response.text[:300]}")
        for schedule_id in ("autoinsight-order-lifecycle-hourly",):
            response = httpx.delete(f"{qstash_url}/v2/schedules/{schedule_id}", headers=headers, timeout=30)
            if response.status_code not in (200, 204, 404):
                raise RuntimeError(f"Old hourly schedule removal failed: HTTP {response.status_code} {response.text[:300]}")
        print("Automation schedules removed or already absent.")
        return 0

    if not continuous_enabled:
        raise RuntimeError("Set CONTINUOUS_ORDERS_ENABLED=true in Render before installing the V23 automatic-order schedule.")

    try:
        boundary = int(os.getenv("ORDER_LIFECYCLE_MIN_ORDER_ID", "-1"))
    except ValueError as exc:
        raise RuntimeError("ORDER_LIFECYCLE_MIN_ORDER_ID must be a whole number.") from exc
    if boundary < 0:
        raise RuntimeError("Set ORDER_LIFECYCLE_MIN_ORDER_ID to the reset script's pre-launch boundary (0 is valid for a fresh database).")

    request_headers = {
        **headers,
        "Upstash-Cron": cron,
        "Upstash-Schedule-Id": SCHEDULE_ID,
        "Upstash-Method": "POST",
        "Upstash-Retries": "1",
        "Upstash-Forward-Content-Type": "application/json",
        "Content-Type": "application/json",
    }
    response = httpx.post(f"{qstash_url}/v2/schedules/{destination}",
        headers=request_headers, content=b"{}", timeout=30)
    if response.status_code not in (200, 201):
        raise RuntimeError(f"QStash lifecycle schedule sync failed: HTTP {response.status_code} {response.text[:500]}")
    # Retire earlier V22 schedules so only the new callback cadence remains active.
    for old_id in ("autoinsight-order-lifecycle-hourly", LEGACY_SCHEDULE_ID):
        old_response = httpx.delete(f"{qstash_url}/v2/schedules/{old_id}", headers=headers, timeout=30)
        if old_response.status_code not in (200, 204, 404):
            raise RuntimeError(f"Old QStash schedule removal failed for {old_id}: HTTP {old_response.status_code} {old_response.text[:300]}")
    schedule_id = response.json().get("scheduleId", SCHEDULE_ID)
    print(f"Order-lifecycle schedule synced: {schedule_id}")
    print(f"Destination: {destination}")
    print(f"Schedule: {cron} ({1440 // interval} scheduled deliveries/day; at most one retry configured)")
    print("Each slot attempts at most one idempotent synthetic order, bounded restocks, up to 40 due lifecycle transitions, and one 100-order pipeline page.")
    print("Configure QSTASH_CURRENT_SIGNING_KEY and QSTASH_NEXT_SIGNING_KEY in Render before enabling deliveries.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, httpx.HTTPError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
