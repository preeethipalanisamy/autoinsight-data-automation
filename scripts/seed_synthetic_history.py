"""Idempotently create 1,000 synthetic historical analytics facts in Neon.

This creates analytical history, not transactional orders or real customer accounts.
Customer keys map to the synthetic customer profiles seeded by the application.
Run once from a trusted machine with DATABASE_URL configured.
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.database import engine
from app.models import AnalyticsOrderFact, Customer, PipelineRun, RawSourceRecord, utcnow

SOURCE = "AUTOINSIGHT_HISTORICAL"
TARGET = 1000
BATCH = 100
CATEGORIES = ["Electronics", "Fashion", "Home & Kitchen", "Beauty & Personal Care", "Sports & Fitness", "Books"]


def main() -> None:
    rng = random.Random(20261203)
    with Session(engine, expire_on_commit=False) as db:
        customers = db.scalars(select(Customer).where(Customer.customer_code.like("CUS-SYN-%")).order_by(Customer.id)).all()
        if not customers:
            raise SystemExit("Synthetic customer profiles are missing. Start the V17 application once to initialise reference data, then rerun this script.")
        existing = set(db.scalars(select(AnalyticsOrderFact.source_order_id).where(AnalyticsOrderFact.source_id == SOURCE)).all())
        run = PipelineRun(run_type="synthetic_history_seed", status="running", started_at=utcnow(), message="Creating deterministic 1,000-row synthetic historical analytics dataset")
        db.add(run); db.commit(); db.refresh(run)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        pending_facts, pending_raw = [], []
        inserted = 0
        for i in range(1, TARGET + 1):
            order_code = f"HIST-AI-{i:05d}"
            if order_code in existing:
                continue
            customer = customers[(i * 17) % len(customers)]
            timestamp = now - timedelta(days=rng.randint(0, 364), seconds=rng.randint(0, 86399))
            chosen = rng.sample(CATEGORIES, k=rng.choices([1, 2, 3], [0.65, 0.28, 0.07])[0])
            breakdown = {name: round(rng.uniform(250, 9500), 2) for name in chosen}
            value = round(sum(breakdown.values()), 2)
            status = rng.choices(["paid", "cancelled", "payment_failed"], [0.91, 0.06, 0.03])[0]
            payment_status = "failed" if status == "payment_failed" else "success"
            pending_facts.append(AnalyticsOrderFact(
                source_id=SOURCE, source_order_id=order_code, customer_key=customer.customer_code,
                category_summary=", ".join(chosen), category_breakdown=breakdown,
                seller_summary="AutoInsight Synthetic Sellers", order_status=status,
                order_value=value, payment_status=payment_status,
                payment_value=value if payment_status == "success" else 0,
                item_count=rng.randint(1, 5), order_timestamp=timestamp,
                source_updated_at=timestamp, loaded_at=utcnow()))
            pending_raw.append(RawSourceRecord(source_id=SOURCE, entity_name="historical_orders",
                source_key=order_code, payload={"order_code": order_code, "customer_code": customer.customer_code,
                "status": status, "order_value": value, "category_breakdown": breakdown,
                "simulated": True, "dataset": "synthetic_historical_v17", "order_timestamp": timestamp.isoformat()}))
            if len(pending_facts) >= BATCH:
                db.add_all(pending_facts); db.add_all(pending_raw); db.commit()
                inserted += len(pending_facts); pending_facts.clear(); pending_raw.clear()
        if pending_facts:
            db.add_all(pending_facts); db.add_all(pending_raw); db.commit(); inserted += len(pending_facts)
        run.status = "success"; run.records_read = TARGET; run.records_loaded = inserted
        run.finished_at = utcnow(); run.duration_seconds = (run.finished_at - run.started_at).total_seconds()
        run.message = f"Synthetic historical dataset ready: {TARGET} target rows; {inserted} inserted; existing rows preserved. No Olist records were modified."
        db.commit()
        count = db.scalar(select(__import__('sqlalchemy').func.count()).select_from(AnalyticsOrderFact).where(AnalyticsOrderFact.source_id == SOURCE))
        print({"source_id": SOURCE, "target_rows": TARGET, "inserted_this_run": inserted, "total_rows": count, "customer_profiles": len(customers)})


if __name__ == "__main__":
    main()
