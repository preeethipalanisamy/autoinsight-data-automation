from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import engine, initialize_database
from app.models import (AnalyticsOrderFact, DataQualityIssue, FulfillmentEvent, Order,
                        OrderItem, OrderStatusHistory, Payment, PipelineRun,
                        RawSourceRecord, ScheduledTransactionRun, Watermark)
from app.services.clean_reset import ACTIVE_SOURCE_IDS, reset_marketplace_to_launch_state
from app.services.seed import seed_database


def main() -> int:
    parser = argparse.ArgumentParser(description="Preview or apply the one-time AutoInsight clean-launch reset.")
    parser.add_argument("--apply", action="store_true", help="Apply the reset; otherwise only preview counts.")
    parser.add_argument("--confirm-clean-reset", action="store_true", help="Required together with --apply.")
    args = parser.parse_args()
    if args.apply and not args.confirm_clean_reset:
        parser.error("--apply requires --confirm-clean-reset. Back up the database before applying.")

    initialize_database()
    with Session(engine, expire_on_commit=False) as db:
        if args.apply:
            # Ensure a fresh instance still has its catalog and operating accounts.
            seed_database(db)
        counts = {
            "orders": int(db.scalar(select(func.count(Order.id))) or 0),
            "order_items": int(db.scalar(select(func.count(OrderItem.id))) or 0),
            "payments": int(db.scalar(select(func.count(Payment.id))) or 0),
            "status_history": int(db.scalar(select(func.count(OrderStatusHistory.id))) or 0),
            "fulfillment_events": int(db.scalar(select(func.count(FulfillmentEvent.id))) or 0),
            "analytics_facts": int(db.scalar(select(func.count(AnalyticsOrderFact.id)).where(
                AnalyticsOrderFact.source_id.in_(ACTIVE_SOURCE_IDS))) or 0),
            "raw_snapshots": int(db.scalar(select(func.count(RawSourceRecord.id)).where(
                RawSourceRecord.source_id.in_(ACTIVE_SOURCE_IDS))) or 0),
            "quality_events": int(db.scalar(select(func.count(DataQualityIssue.id)).where(
                DataQualityIssue.source_id.in_(ACTIVE_SOURCE_IDS))) or 0),
            "pipeline_runs": int(db.scalar(select(func.count(PipelineRun.id)).where(
                PipelineRun.run_type.in_(("incremental", "synthetic_history_seed")))) or 0),
            "scheduled_runs": int(db.scalar(select(func.count(ScheduledTransactionRun.id))) or 0),
            "watermarks": int(db.scalar(select(func.count(Watermark.id)).where(
                Watermark.pipeline_name == "synthetic_orders")) or 0),
        }
        boundary = int(db.scalar(select(func.max(Order.id))) or 0)
        if not args.apply:
            print({"mode": "preview_only", "would_clear": counts,
                   "products_to_restock": "all catalog products",
                   "lifecycle_activation_order_id_boundary": boundary,
                   "next_step": "Back up Neon, then rerun with --apply --confirm-clean-reset."})
            return 0
        result = reset_marketplace_to_launch_state(db)
        print({"mode": "reset_complete", **result,
               "next_step": "Keep lifecycle automation disabled until the QStash endpoint and order-ID boundary are configured."})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
