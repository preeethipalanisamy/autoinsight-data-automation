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

parser = argparse.ArgumentParser(description="Generate clearly labelled synthetic AutoInsight marketplace transactions.")
parser.add_argument("--count", type=int, default=250)
parser.add_argument("--seed", type=int, default=20261202)
args = parser.parse_args()
if not 1 <= args.count <= 5000: parser.error("--count must be between 1 and 5000")
initialize_database()
rng = random.Random(args.seed)
with SessionLocal() as db:
    seed_database(db)
    customers = db.scalars(select(Customer).where(Customer.is_admin.is_(False))).all()
    success = failed = 0
    for _ in range(args.count):
        order = make_simulated_order(db, rng.choice(customers), rng, payment_failure_rate=0.06)
        if order.status == "payment_failed": failed += 1
        else: success += 1
print(f"Synthetic transactions created: {args.count}; paid: {success}; payment_failed: {failed}")
print("Source ID: AUTOINSIGHT_SYNTHETIC")
