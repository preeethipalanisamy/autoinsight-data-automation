from __future__ import annotations

import random
import uuid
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
        product = db.scalar(select(Product).options(joinedload(Product.inventory)).where(Product.id == product_id, Product.is_active.is_(True)))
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
        db.add(OrderItem(order_id=order.id, product_id=product_id, quantity=quantity,
                         unit_price=product.price, line_total=Decimal(str(product.price)) * quantity))
    payment_ok = payment_outcome == "success"
    db.add(Payment(order_id=order.id, payment_reference=f"SIM-{uuid.uuid4().hex[:12].upper()}",
                   method=payment_method, amount=total, status="success" if payment_ok else "failed"))
    if payment_ok:
        order.status = "paid"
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
