"""Low-volume, idempotent synthetic marketplace activity for QStash callbacks."""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models import (ContinuousOrderSlot, Customer, Inventory, Product,
                        SimulatedRestockEvent, utcnow)
from app.services.marketplace import make_simulated_order

MAX_RESTOCK_PER_SKU = 20
RESTOCK_COOLDOWN = timedelta(days=3)

def slot_key(now: datetime | None = None, interval_minutes: int = 30) -> str:
    interval = max(10, min(int(interval_minutes), 60))
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    current = current.astimezone(timezone.utc).replace(second=0, microsecond=0)
    minute = (current.minute // interval) * interval
    return current.replace(minute=minute).strftime("%Y%m%dT%H%MZ")

def _simulated_restock(db: Session, slot: str) -> list[dict]:
    cutoff = utcnow() - RESTOCK_COOLDOWN
    latest = select(SimulatedRestockEvent.product_id,
                    func.max(SimulatedRestockEvent.created_at).label("last_at")
                    ).group_by(SimulatedRestockEvent.product_id).subquery()
    rows = db.execute(select(Inventory, Product, latest.c.last_at)
        .join(Product, Product.id == Inventory.product_id)
        .outerjoin(latest, latest.c.product_id == Product.id)
        .where(Product.is_active.is_(True), Inventory.quantity_available <= Inventory.reorder_level)
        .order_by(Inventory.quantity_available.asc(), Product.id.asc()).limit(60)).all()
    events = []
    for inventory, product, last_at in rows:
        if last_at and last_at > cutoff:
            continue
        before = int(inventory.quantity_available)
        add = min(MAX_RESTOCK_PER_SKU, max(0, 30 - before))
        if not add:
            continue
        event_key = f"sim-restock:{slot}:{product.id}"
        existing = db.scalar(select(SimulatedRestockEvent.id).where(
            SimulatedRestockEvent.idempotency_key == event_key))
        if existing:
            continue
        inventory.quantity_available = before + add
        db.add(SimulatedRestockEvent(idempotency_key=event_key, product_id=product.id,
            quantity_added=add, quantity_before=before, quantity_after=before + add))
        events.append({"sku": product.sku, "added": add, "before": before, "after": before + add})
    db.commit()
    return events

def generate_continuous_order(db: Session, now: datetime | None = None,
                              interval_minutes: int = 30) -> dict:
    """Create at most one deterministic order per interval; retries reuse its idempotency key."""
    slot = slot_key(now, interval_minutes)
    key = f"AUTOINSIGHT-CONTINUOUS:{slot}"
    claimed = db.get(ContinuousOrderSlot, slot, with_for_update=True)
    if claimed and claimed.status == "success":
        return {"status": "duplicate_ignored", "slot": slot, "order_code": claimed.order_code,
                "restocks": [], "message": "This schedule slot has already completed."}
    if claimed and claimed.status == "running" and utcnow() - claimed.started_at < timedelta(minutes=15):
        return {"status": "already_running", "slot": slot, "restocks": [],
                "message": "This schedule slot is already being processed."}
    if claimed is None:
        claimed = ContinuousOrderSlot(slot_key=slot, status="running", started_at=utcnow())
        db.add(claimed)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            return {"status": "already_running", "slot": slot, "restocks": [],
                    "message": "A concurrent callback has claimed this schedule slot."}
    else:
        claimed.status = "running"
        claimed.started_at = utcnow()
        db.commit()
    # Repeated delivery for a slot must not create a second order.
    from app.models import Order
    existing = db.scalar(select(Order).where(Order.idempotency_key == key))
    if existing:
        claimed.status, claimed.order_code, claimed.finished_at = "success", existing.order_code, utcnow()
        db.commit()
        return {"status": "duplicate_ignored", "slot": slot, "order_code": existing.order_code,
                "restocks": [], "message": "This scheduled slot already has an order."}
    restocks = _simulated_restock(db, slot)
    customers = db.scalars(select(Customer).where(Customer.customer_code.like("CUS-SYN-%"),
        Customer.is_active.is_(True), Customer.is_admin.is_(False)).order_by(Customer.id).limit(50)).all()
    catalog = db.scalars(select(Product).options(joinedload(Product.inventory))
        .where(Product.is_active.is_(True)).order_by(Product.id).limit(60)).unique().all()
    if not customers or not catalog:
        claimed.status, claimed.finished_at = "skipped", utcnow()
        claimed.message = "Missing synthetic customer profiles or active products."
        db.commit()
        return {"status": "skipped", "slot": slot, "restocks": restocks,
                "message": "Synthetic customer profiles or active products are missing."}
    rng = random.Random(key)
    try:
        customer = customers[rng.randrange(len(customers))]
        failure_rate = 0.06
        order = make_simulated_order(db, customer, rng, payment_failure_rate=failure_rate,
                                     idempotency_key=key, catalog=catalog)
    except RuntimeError as exc:
        claimed.status, claimed.finished_at = "skipped", utcnow()
        claimed.message = str(exc)[:500]
        db.commit()
        return {"status": "skipped", "slot": slot, "restocks": restocks, "message": str(exc)}
    if order.status != "payment_failed" and rng.random() < 0.04:
        from app.services.marketplace import cancel_order
        cancel_order(db, order)
    claimed.status, claimed.order_code, claimed.finished_at = "success", order.order_code, utcnow()
    claimed.message = "Synthetic order slot completed."
    db.commit()
    return {"status": "created", "slot": slot, "order_code": order.order_code,
            "order_status": order.status, "restocks": restocks,
            "message": "One synthetic order was created for this schedule slot."}
