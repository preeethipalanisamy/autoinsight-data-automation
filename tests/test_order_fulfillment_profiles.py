from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models import Category, Customer, Inventory, Order, OrderItem, Product, Seller
from app.services.marketplace import lifecycle_delay
from app.services.order_lifecycle import process_due_order_lifecycle


def _example_order(code="ORDER-TEST", seller_profile="standard", product_profile="standard", category="fashion"):
    seller = SimpleNamespace(fulfillment_profile=seller_profile)
    category_row = SimpleNamespace(slug=category)
    product = SimpleNamespace(seller=seller, category=category_row, fulfillment_profile=product_profile, sku="SKU-1")
    item = SimpleNamespace(product=product, product_id=1, quantity=1)
    return SimpleNamespace(order_code=code, items=[item])


def test_profiles_make_order_timing_repeatable_and_seller_product_specific():
    express = _example_order("MATCHED-ORDER", "express", "standard", "books")
    standard = _example_order("MATCHED-ORDER", "standard", "standard", "books")
    economy = _example_order("MATCHED-ORDER", "economy", "standard", "fashion")
    bulky = _example_order("BULKY-ORDER", "express", "bulky", "home-kitchen")

    assert lifecycle_delay(express, "processing") == lifecycle_delay(express, "processing")
    assert lifecycle_delay(express, "paid") < lifecycle_delay(standard, "paid")
    assert lifecycle_delay(economy, "shipped") > lifecycle_delay(standard, "shipped")
    assert lifecycle_delay(bulky, "processing") > lifecycle_delay(express, "processing")
    # Express books can ship on the same day; the estimator remains a simulation.
    assert lifecycle_delay(express, "processing") < timedelta(hours=24)


def test_due_order_query_skips_future_due_rows_and_is_bounded():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    with Session(engine, expire_on_commit=False) as db:
        customer = Customer(customer_code="LIFE-CUS", full_name="Test", email="life@test.local", password_hash="x")
        seller = Seller(seller_code="LIFE-SEL", seller_name="Test Seller", city="Pune", state="Maharashtra", fulfillment_profile="express")
        category = Category(slug="books", name="Books")
        db.add_all([customer, seller, category]); db.flush()
        product = Product(sku="LIFE-SKU", name="Test book", price=Decimal("100"), image_key="book",
                          category_id=category.id, seller_id=seller.id, fulfillment_profile="standard")
        db.add(product); db.flush()
        db.add(Inventory(product_id=product.id, quantity_available=5, reorder_level=1))
        legacy = Order(order_code="LIFE-LEGACY", customer_id=customer.id, status="delivered", total_amount=Decimal("100"),
                       created_at=now-timedelta(days=4), updated_at=now-timedelta(days=3))
        db.add(legacy); db.flush()
        due = Order(order_code="LIFE-DUE", customer_id=customer.id, status="paid", total_amount=Decimal("100"),
                    created_at=now-timedelta(hours=3), updated_at=now-timedelta(hours=3), lifecycle_due_at=now-timedelta(minutes=1))
        future = Order(order_code="LIFE-FUTURE", customer_id=customer.id, status="paid", total_amount=Decimal("100"),
                       created_at=now, updated_at=now, lifecycle_due_at=now+timedelta(hours=2))
        db.add_all([due, future]); db.flush()
        db.add_all([OrderItem(order_id=due.id, product_id=product.id, quantity=1, unit_price=100, line_total=100),
                    OrderItem(order_id=future.id, product_id=product.id, quantity=1, unit_price=100, line_total=100)])
        db.commit()

        result = process_due_order_lifecycle(db, min_order_id=-1, now=now)
        assert result["status"] == "disabled"
        result = process_due_order_lifecycle(db, min_order_id=legacy.id, now=now)
        assert result["advanced"] == 1
        db.expire_all()
        assert db.scalar(select(Order).where(Order.order_code == "LIFE-DUE")).status == "processing"
        assert db.scalar(select(Order).where(Order.order_code == "LIFE-FUTURE")).status == "paid"
    engine.dispose()
