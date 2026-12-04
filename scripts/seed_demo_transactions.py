from __future__ import annotations
import argparse
import random
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.core.database import SessionLocal, initialize_database
from app.models import Customer
from app.services.marketplace import make_simulated_order
from app.services.seed import seed_database
from sqlalchemy import select

parser = argparse.ArgumentParser(description="Generate a bounded, clearly labelled synthetic AutoInsight marketplace batch.")
parser.add_argument("--count", type=int, default=50)
parser.add_argument("--seed", type=int, default=20261202)
args = parser.parse_args()
if not 25 <= args.count <= 100: parser.error("--count must be between 25 and 100")
initialize_database()
rng = random.Random(args.seed)
with SessionLocal() as db:
    seed_database(db)
    customers = db.scalars(select(Customer).where(Customer.customer_code.like("CUS-SYN-%"),
        Customer.is_admin.is_(False), Customer.is_active.is_(True)).order_by(Customer.id).limit(500)).all()
    if not customers:
        raise SystemExit("Synthetic customer profiles are missing. Start the application once to initialise reference data.")
    success = failed = 0
    for _ in range(args.count):
        order = make_simulated_order(db, rng.choice(customers), rng, payment_failure_rate=0.06)
        if order.status == "payment_failed": failed += 1
        else: success += 1
    from app.services.pipeline import run_incremental_pipeline
    pipeline = run_incremental_pipeline(db)
print(f"Synthetic transactions created: {args.count}; paid: {success}; payment_failed: {failed}")
print(f"Analytics pipeline: {pipeline['status']}; records read: {pipeline['records_read']}; new facts: {pipeline['records_loaded']}")
print("Source ID: AUTOINSIGHT_SYNTHETIC")
