"""Create/update/delete the AutoInsight QStash schedule from persisted app config.

Run locally after the app's scheduler settings have been saved in Neon. The
QSTASH_TOKEN stays on the operator machine and is never stored in Render.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.database import SessionLocal, initialize_database
from app.models import ScheduledTransactionConfig, utcnow
from app.services.scheduled_transactions import config_payload, get_or_create_config

SCHEDULE_ID = "autoinsight-synthetic-transactions"


def main() -> int:
    token = os.getenv("QSTASH_TOKEN", "")
    base_url = os.getenv("AUTOINSIGHT_PUBLIC_URL", "").rstrip("/")
    qstash_url = os.getenv("QSTASH_URL", "https://qstash.upstash.io").rstrip("/")
    if not token:
        raise RuntimeError("Set QSTASH_TOKEN in your local shell; do not share or commit it.")
    if not base_url.startswith("https://"):
        raise RuntimeError("AUTOINSIGHT_PUBLIC_URL must be the deployed HTTPS Render URL.")

    initialize_database()
    with SessionLocal() as db:
        config = get_or_create_config(db)
        destination = base_url + "/api/scheduler/transactions"
        configured_destination = os.getenv("QSTASH_DESTINATION_URL", "").strip()
        if configured_destination and configured_destination != destination:
            raise RuntimeError("QSTASH_DESTINATION_URL does not match AUTOINSIGHT_PUBLIC_URL + scheduler path.")
        if not config.enabled:
            response = httpx.delete(f"{qstash_url}/v2/schedules/{SCHEDULE_ID}",
                headers={"Authorization": f"Bearer {token}"}, timeout=30)
            if response.status_code not in (200, 204, 404):
                raise RuntimeError(f"QStash schedule deletion failed: HTTP {response.status_code} {response.text[:300]}")
            config.qstash_schedule_id = None
            config.qstash_synced_at = utcnow()
            db.commit()
            print("Scheduled transaction generation is disabled; QStash schedule removed or already absent.")
            return 0

        details = config_payload(config)
        headers = {
            "Authorization": f"Bearer {token}",
            "Upstash-Cron": details["qstash_cron_expression"],
            "Upstash-Schedule-Id": SCHEDULE_ID,
            "Upstash-Method": "POST",
            "Upstash-Retries": "3",
            "Upstash-Forward-Content-Type": "application/json",
            "Content-Type": "application/json",
        }
        response = httpx.post(f"{qstash_url}/v2/schedules/{destination}",
            headers=headers, content=b"{}", timeout=30)
        if response.status_code not in (200, 201):
            raise RuntimeError(f"QStash schedule sync failed: HTTP {response.status_code} {response.text[:500]}")
        body = response.json()
        config.qstash_schedule_id = body.get("scheduleId", SCHEDULE_ID)
        config.qstash_synced_at = utcnow()
        db.commit()
        print(f"QStash schedule synced: {config.qstash_schedule_id}")
        print(f"Destination: {destination}")
        print(f"Cron: {details['qstash_cron_expression']}")
        print("Delivery uses QStash signatures; configure QSTASH_CURRENT_SIGNING_KEY and QSTASH_NEXT_SIGNING_KEY in Render.")
        return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, httpx.HTTPError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
