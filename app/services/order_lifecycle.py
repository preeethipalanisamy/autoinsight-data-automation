from __future__ import annotations

from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import Order, OrderItem, Product, utcnow
from app.services.marketplace import advance_order_lifecycle


def _seller_profile(order: Order) -> tuple[int, int]:
    seller_ids = []
    category_ids = []
    for item in order.items:
        product = item.product
        if product and product.seller_id:
            seller_ids.append(int(product.seller_id))
        if product and product.category_id:
            category_ids.append(int(product.category_id))
    # Stable, deterministic service profiles: no random status changes.
    seller_profile = min(seller_ids, default=1)
    category_profile = min(category_ids, default=1)
    return seller_profile, category_profile


def process_due_order_lifecycle(db: Session, min_order_id: int, now: datetime | None = None, limit: int = 40) -> dict:
    """Advance only post-activation marketplace orders; bounded and idempotent per status.

    The order-ID boundary deliberately excludes all pre-existing historical/test orders,
    including generated batches whose business event timestamps are backdated.
    Call this endpoint from an authenticated external scheduler, not an in-process timer.
    """
    if int(min_order_id) <= 0:
        return {"status": "disabled", "processed": 0, "message": "ORDER_LIFECYCLE_MIN_ORDER_ID must be set to the current positive maximum order ID before enabling automation."}
    current = now or utcnow()
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    current = current.astimezone(timezone.utc)
    rows = db.scalars(
        select(Order).options(joinedload(Order.items).joinedload(OrderItem.product))
        .where(Order.id > int(min_order_id), Order.status.in_(["paid", "processing", "shipped"]))
        .order_by(Order.updated_at.asc(), Order.id.asc()).limit(max(1, min(limit, 40))).with_for_update(skip_locked=True)
    ).unique().all()
    advanced = []
    for order in rows:
        seller_id, category_id = _seller_profile(order)
        if order.status == "paid":
            delay = timedelta(minutes=2)
            next_status = "processing"
        elif order.status == "processing":
            delay = timedelta(minutes=5 + (seller_id % 4) * 2 + (category_id % 2))
            next_status = "shipped"
        else:
            delay = timedelta(minutes=12 + (seller_id % 5) * 3 + (category_id % 3) * 2)
            next_status = "delivered"
        updated = order.updated_at
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        if current < updated.astimezone(timezone.utc) + delay:
            continue
        advance_order_lifecycle(db, order, next_status)
        advanced.append({"order_id": order.id, "order_code": order.order_code, "from_status": "paid" if next_status == "processing" else "processing" if next_status == "shipped" else "shipped", "to_status": next_status})
    return {"status": "success", "checked": len(rows), "advanced": len(advanced), "transitions": advanced,
            "message": "Eligible orders were advanced using deterministic seller/category fulfilment profiles."}
