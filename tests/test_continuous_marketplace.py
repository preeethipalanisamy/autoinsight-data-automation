from datetime import datetime, timezone

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models import ContinuousOrderSlot, Inventory, Order, Product, SimulatedRestockEvent
from app.services.continuous_marketplace import generate_continuous_order, slot_key


def test_continuous_order_slot_is_idempotent_and_restock_is_bounded(client):
    engine = client.app.state.database_engine
    now = datetime(2026, 12, 16, 12, 7, tzinfo=timezone.utc)
    with Session(engine) as db:
        product = db.scalar(select(Product).order_by(Product.id).limit(1))
        inventory = db.scalar(select(Inventory).where(Inventory.product_id == product.id))
        inventory.quantity_available = 0
        db.commit()
        result = generate_continuous_order(db, now=now, interval_minutes=30)
        repeated = generate_continuous_order(db, now=now, interval_minutes=30)
        assert result["status"] == "created"
        assert repeated["status"] == "duplicate_ignored"
        assert result["slot"] == slot_key(now, 30)
        assert db.scalar(select(func.count(Order.id)).where(
            Order.idempotency_key == f"AUTOINSIGHT-CONTINUOUS:{result['slot']}")) == 1
        assert db.scalar(select(func.count(ContinuousOrderSlot.slot_key))) == 1
        restock = db.scalar(select(SimulatedRestockEvent).where(SimulatedRestockEvent.product_id == product.id))
        assert restock is not None
        assert 0 < restock.quantity_added <= 20
        assert restock.quantity_after <= 20
