from __future__ import annotations

import random
import uuid
import hashlib
from datetime import datetime, timedelta
from decimal import Decimal
from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload
from fastapi import HTTPException
from app.models import (Customer, FulfillmentEvent, Inventory, Order, OrderItem,
                        OrderStatusHistory, Payment, Product, utcnow)

ALLOWED_TRANSITIONS = {
    "paid": {"processing", "cancelled"},
    "processing": {"shipped", "cancelled"},
    "shipped": {"delivered"},
    "delivered": set(),
    "payment_failed": set(),
    "cancelled": set(),
}

SELLER_STAGE_MULTIPLIER = {"express": 0.72, "standard": 1.0, "economy": 1.35}
PRODUCT_STAGE_HOURS = {
    "standard": {"paid": (0.25, 1.5), "processing": (3, 18), "shipped": (24, 96)},
    "fragile": {"paid": (0.5, 2), "processing": (6, 24), "shipped": (36, 120)},
    "bulky": {"paid": (0.5, 2), "processing": (12, 36), "shipped": (48, 144)},
    "made_to_order": {"paid": (1, 4), "processing": (24, 72), "shipped": (48, 168)},
}
CATEGORY_PREPARATION_MULTIPLIER = {
    "books": 0.65, "beauty": 0.75, "fashion": 1.0, "electronics": 1.15,
    "sports": 1.0, "home-kitchen": 1.25,
}
CATEGORY_DELIVERY_MULTIPLIER = {
    "books": 0.85, "beauty": 0.9, "fashion": 1.0, "electronics": 1.1,
    "sports": 1.0, "home-kitchen": 1.25,
}


def _stable_fraction(value: str) -> float:
    digest = hashlib.sha256(value.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") / 0xFFFFFFFF


def lifecycle_delay(order: Order, stage: str) -> timedelta:
    """Deterministic simulated SLA based on the actual seller and ordered products."""
    items = list(order.items or [])
    seller_profiles = [getattr(item.product.seller, "fulfillment_profile", "standard")
                       for item in items if item.product and item.product.seller]
    seller_profile = max(seller_profiles, key=lambda x: {"express": 0, "standard": 1, "economy": 2}.get(x, 1), default="standard")
    seller_multiplier = SELLER_STAGE_MULTIPLIER.get(seller_profile, 1.0)
    product_minutes = []
    for item in items:
        product = item.product
        profile = getattr(product, "fulfillment_profile", "standard") if product else "standard"
        category = getattr(getattr(product, "category", None), "slug", "") if product else ""
        low, high = PRODUCT_STAGE_HOURS.get(profile, PRODUCT_STAGE_HOURS["standard"])[stage]
        category_factors = CATEGORY_DELIVERY_MULTIPLIER if stage == "shipped" else CATEGORY_PREPARATION_MULTIPLIER
        category_factor = category_factors.get(category, 1.0) if stage in {"processing", "shipped"} else 1.0
        quantity_factor = 1.0 + min(max(int(item.quantity or 1) - 1, 0), 5) * 0.08
        key = f"{order.order_code}:{product.sku if product else item.product_id}:{stage}"
        hours = (low + (high - low) * _stable_fraction(key)) * category_factor * quantity_factor
        product_minutes.append(hours * 60)
    # A multi-seller basket is ready only when its slowest line is ready.
    base_minutes = max(product_minutes, default=PRODUCT_STAGE_HOURS["standard"][stage][1] * 60)
    if stage in {"paid", "processing", "shipped"}:
        base_minutes *= seller_multiplier
    return timedelta(minutes=max(1, round(base_minutes)))


def create_order(db: Session, customer: Customer, lines: list[dict], payment_method: str,
                 payment_outcome: str = "success", idempotency_key: str | None = None,
                 source_id: str = "AUTOINSIGHT_SYNTHETIC") -> Order:
    if idempotency_key:
        existing = db.scalar(select(Order).where(Order.idempotency_key == idempotency_key))
        if existing:
            if existing.customer_id != customer.id:
                raise HTTPException(status_code=409, detail="Idempotency key has already been used")
            return existing
    quantities: dict[int, int] = {}
    for line in lines:
        product_id, quantity = int(line["product_id"]), int(line["quantity"])
        if quantity <= 0 or quantity > 25:
            raise HTTPException(status_code=422, detail="Quantity must be between 1 and 25")
        quantities[product_id] = quantities.get(product_id, 0) + quantity
    products: dict[int, Product] = {}
    total = Decimal("0.00")
    for product_id, quantity in quantities.items():
        product = db.scalar(select(Product).options(joinedload(Product.inventory), joinedload(Product.category), joinedload(Product.seller)).where(Product.id == product_id, Product.is_active.is_(True)))
        if product is None:
            raise HTTPException(status_code=404, detail=f"Product {product_id} is unavailable")
        if product.inventory is None or product.inventory.quantity_available < quantity:
            raise HTTPException(status_code=409, detail=f"Insufficient stock for {product.name}")
        products[product_id] = product
        total += Decimal(str(product.price)) * quantity
    order = Order(order_code=f"AI-{uuid.uuid4().hex[:10].upper()}", customer_id=customer.id,
                  status="created", total_amount=total, source_id=source_id,
                  idempotency_key=idempotency_key)
    db.add(order)
    db.flush()
    db.add(OrderStatusHistory(order_id=order.id, from_status=None, to_status="created", note="Order accepted"))
    for product_id, quantity in quantities.items():
        product = products[product_id]
        order.items.append(OrderItem(product_id=product_id, product=product, quantity=quantity,
                                     unit_price=product.price, line_total=Decimal(str(product.price)) * quantity))
    payment_ok = payment_outcome == "success"
    db.add(Payment(order_id=order.id, payment_reference=f"SIM-{uuid.uuid4().hex[:12].upper()}",
                   method=payment_method, amount=total, status="success" if payment_ok else "failed"))
    if payment_ok:
        order.status = "paid"
        order.lifecycle_due_at = utcnow() + lifecycle_delay(order, "paid")
        # Conditional SQL decrements make stock reservation atomic under concurrent checkouts.
        for product_id, quantity in quantities.items():
            result = db.execute(update(Inventory).where(
                Inventory.product_id == product_id,
                Inventory.quantity_available >= quantity
            ).values(quantity_available=Inventory.quantity_available - quantity, updated_at=utcnow()))
            if result.rowcount != 1:
                db.rollback()
                raise HTTPException(status_code=409, detail="Stock changed during checkout; please try again")
        db.add(OrderStatusHistory(order_id=order.id, from_status="created", to_status="paid", note="Simulated payment authorised"))
        db.add(FulfillmentEvent(order_id=order.id, event_type="payment_confirmed"))
    else:
        order.status = "payment_failed"
        order.lifecycle_due_at = None
        db.add(OrderStatusHistory(order_id=order.id, from_status="created", to_status="payment_failed", note="Simulated payment declined; stock unchanged"))
    db.commit()
    db.refresh(order)
    return order


def advance_order_lifecycle(db: Session, order: Order, next_status: str | None = None) -> Order:
    if next_status is None:
        next_status = {"paid": "processing", "processing": "shipped", "shipped": "delivered"}.get(order.status)
    if next_status not in ALLOWED_TRANSITIONS.get(order.status, set()):
        raise HTTPException(status_code=409, detail=f"Invalid order transition: {order.status} -> {next_status}")
    previous = order.status
    order.status = next_status
    order.updated_at = utcnow()
    order.lifecycle_due_at = (order.updated_at + lifecycle_delay(order, next_status)
                              if next_status in {"processing", "shipped"} else None)
    db.add(OrderStatusHistory(order_id=order.id, from_status=previous, to_status=next_status,
                              note=f"Lifecycle event: {next_status}"))
    db.add(FulfillmentEvent(order_id=order.id, event_type=next_status,
                            location="AutoInsight fulfilment hub" if next_status != "delivered" else "Customer delivery address"))
    db.commit()
    db.refresh(order)
    return order


def cancel_order(db: Session, order: Order) -> Order:
    if "cancelled" not in ALLOWED_TRANSITIONS.get(order.status, set()):
        raise HTTPException(status_code=409, detail="This order can no longer be cancelled")
    previous = order.status
    if previous in {"paid", "processing"}:
        for item in order.items:
            db.execute(update(Inventory).where(Inventory.product_id == item.product_id).values(
                quantity_available=Inventory.quantity_available + item.quantity, updated_at=utcnow()))
    order.status = "cancelled"
    order.updated_at = utcnow()
    order.lifecycle_due_at = None
    db.add(OrderStatusHistory(order_id=order.id, from_status=previous, to_status="cancelled",
                              note="Customer cancellation; stock restored when applicable"))
    db.commit()
    db.refresh(order)
    return order


def make_simulated_order(db: Session, customer: Customer, rng: random.Random,
                         payment_failure_rate: float = 0.06,
                         idempotency_key: str | None = None,
                         catalog: list[Product] | None = None) -> Order:
    # Batch callers preload the small catalogue once and reuse it; avoid a full
    # catalogue + inventory ORM query for every generated order.
    active_products = catalog if catalog is not None else db.scalars(
        select(Product).options(joinedload(Product.inventory)).where(Product.is_active.is_(True))
    ).unique().all()
    in_stock = [p for p in active_products if p.inventory and p.inventory.quantity_available > 0]
    if not in_stock:
        raise RuntimeError("No products are currently in stock")
    chosen = rng.sample(in_stock, k=min(rng.choices([1, 2, 3], [0.65, 0.28, 0.07])[0], len(in_stock)))
    lines = [{"product_id": p.id, "quantity": rng.randint(1, min(3, p.inventory.quantity_available))} for p in chosen]
    outcome = "failure" if rng.random() < payment_failure_rate else "success"
    return create_order(db, customer, lines, rng.choice(["simulated_card", "upi_simulation", "cash_simulation"]),
                        payment_outcome=outcome, idempotency_key=idempotency_key)
