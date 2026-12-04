from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_storefront_defines_and_uses_product_loader_with_retry():
    source = (ROOT / "app/static/store.js").read_text(encoding="utf-8")
    assert "async function loadProducts()" in source
    assert "renderProducts(state.products)" in source
    assert "id=\"retry-products\"" in source
    assert "data-add-product" in source


def test_orders_panel_has_no_duplicate_sign_out_control():
    source = (ROOT / "app/static/store.js").read_text(encoding="utf-8")
    assert "customer-signout" not in source
    assert "account-actions" not in source


def test_storefront_modal_close_supports_escape_and_explicit_close():
    source = (ROOT / "app/static/store.js").read_text(encoding="utf-8")
    assert "e.key==='Escape'" in source
    assert "document.querySelectorAll('[data-close]')" in source
    assert "closeLayers();" in source


def test_admin_workspace_is_marketplace_operations_only():
    markup = (ROOT / "app/static/dashboard.html").read_text(encoding="utf-8")
    script = (ROOT / "app/static/dashboard.js").read_text(encoding="utf-8")
    assert 'id="marketplace-overview-grid"' in markup
    assert 'id="management-content"' in markup
    assert "data-admin-tab" in markup
    assert 'id="generate-batch-button"' in markup
    assert 'id="run-pipeline-button"' in markup
    assert "data-analytics-view" not in markup
    assert "drawStudio" not in script


def test_order_lifecycle_is_opt_in_bounded_and_has_activation_boundary():
    config = (ROOT / "app/core/config.py").read_text(encoding="utf-8")
    service = (ROOT / "app/services/order_lifecycle.py").read_text(encoding="utf-8")
    marketplace = (ROOT / "app/services/marketplace.py").read_text(encoding="utf-8")
    main = (ROOT / "app/main.py").read_text(encoding="utf-8")
    assert 'ORDER_LIFECYCLE_ENABLED", "false"' in config
    assert "ORDER_LIFECYCLE_MIN_ORDER_ID" in config
    assert ".limit(max(1, min(int(limit), 40)))" in service
    assert "Order.lifecycle_due_at <= current" in service
    assert "Order.lifecycle_due_at.is_not(None)" in service
    assert "fulfillment_profile" in marketplace
    assert "Order.id > int(min_order_id)" in service
    assert '"/api/scheduler/order-lifecycle"' in main
    assert "verify_qstash_signature" in main


def test_order_lifecycle_endpoint_is_disabled_by_default(client):
    response = client.post("/api/scheduler/order-lifecycle", content=b"{}")
    assert response.status_code == 404


def test_lifecycle_advances_only_orders_after_explicit_order_id_boundary():
    from datetime import datetime, timedelta, timezone
    from decimal import Decimal
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session
    from app.core.database import Base
    from app.models import Customer, Seller, Category, Product, Inventory, Order, OrderItem
    from app.services.order_lifecycle import process_due_order_lifecycle

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    with Session(engine, expire_on_commit=False) as db:
        customer = Customer(customer_code="V20-CUS", full_name="V20 Test", email="v20@test.local", password_hash="not-a-real-hash")
        seller = Seller(seller_code="V20-SEL", seller_name="V20 Seller", city="Test", state="Test")
        category = Category(slug="v20-test", name="V20 Test")
        db.add_all([customer, seller, category]); db.flush()
        product = Product(sku="V20-SKU", name="V20 Product", price=Decimal("10.00"), image_key="box", category_id=category.id, seller_id=seller.id)
        db.add(product); db.flush()
        db.add(Inventory(product_id=product.id, quantity_available=10, reorder_level=1))
        old_order = Order(order_code="V20-OLD", customer_id=customer.id, status="paid", total_amount=Decimal("10.00"), created_at=now-timedelta(hours=1), updated_at=now-timedelta(hours=1))
        new_order = Order(order_code="V20-NEW", customer_id=customer.id, status="paid", total_amount=Decimal("10.00"), created_at=now-timedelta(minutes=10), updated_at=now-timedelta(minutes=10), lifecycle_due_at=now-timedelta(minutes=1))
        db.add_all([old_order, new_order]); db.flush()
        db.add_all([OrderItem(order_id=old_order.id, product_id=product.id, quantity=1, unit_price=Decimal("10.00"), line_total=Decimal("10.00")), OrderItem(order_id=new_order.id, product_id=product.id, quantity=1, unit_price=Decimal("10.00"), line_total=Decimal("10.00"))])
        db.commit()
        result = process_due_order_lifecycle(db, old_order.id, now=now)
        db.expire_all()
        assert result["advanced"] == 1
        assert db.scalar(select(Order).where(Order.order_code=="V20-OLD")).status == "paid"
        assert db.scalar(select(Order).where(Order.order_code=="V20-NEW")).status == "processing"
    engine.dispose()
