from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import Order, OrderItem, Product, utcnow
from app.services.marketplace import advance_order_lifecycle


def process_due_order_lifecycle(db: Session, min_order_id: int, now: datetime | None = None, limit: int = 40) -> dict:
    """Advance only due post-activation orders, using an indexed bounded query."""
    if int(min_order_id) <= 0:
        return {"status": "disabled", "processed": 0,
                "message": "ORDER_LIFECYCLE_MIN_ORDER_ID must be set to the current positive maximum order ID before enabling automation."}
    current = now or utcnow()
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    current = current.astimezone(timezone.utc)
    rows = db.scalars(
        select(Order).options(joinedload(Order.items).joinedload(OrderItem.product).joinedload(Product.category),
                              joinedload(Order.items).joinedload(OrderItem.product).joinedload(Product.seller))
        .where(Order.id > int(min_order_id),
               Order.status.in_(("paid", "processing", "shipped")),
               Order.lifecycle_due_at.is_not(None), Order.lifecycle_due_at <= current)
        .order_by(Order.lifecycle_due_at.asc(), Order.id.asc())
        .limit(max(1, min(int(limit), 40))).with_for_update(of=Order, skip_locked=True)
    ).unique().all()
    advanced = []
    for order in rows:
        next_status = {"paid": "processing", "processing": "shipped", "shipped": "delivered"}[order.status]
        previous = order.status
        advance_order_lifecycle(db, order, next_status)
        advanced.append({"order_id": order.id, "order_code": order.order_code,
                         "from_status": previous, "to_status": next_status})
    return {"status": "success", "checked": len(rows), "advanced": len(advanced),
            "transitions": advanced,
            "message": "Due orders were advanced using their seller and product fulfilment profiles."}
