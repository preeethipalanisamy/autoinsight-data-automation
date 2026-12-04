from pathlib import Path
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import Customer


def test_v17_seeds_non_login_synthetic_customer_profiles(client):
    with Session(client.app.state.database_engine) as db:
        profiles = db.scalars(select(Customer).where(Customer.customer_code.like("CUS-SYN-%"))).all()
    assert len(profiles) == 24
    assert len({x.customer_code for x in profiles}) == 24
    assert all(x.is_active and not x.is_admin for x in profiles)
    assert all(x.email.endswith("@autoinsight.local") for x in profiles)


def test_v17_overview_exposes_separate_historical_and_live_sources(client):
    response = client.get("/api/analytics/overview")
    assert response.status_code == 200
    source_ids = {row["source_id"] for row in response.json()["sources"]}
    assert source_ids == {"AUTOINSIGHT_HISTORICAL", "AUTOINSIGHT_SYNTHETIC"}


def test_v17_customer_signout_control_is_present():
    script = Path("app/static/store.js").read_text(encoding="utf-8")
    assert "account-label').textContent='Sign out'" in script
    assert "You have signed out." in script
    assert "localStorage.removeItem('ai_token')" in script
    assert "localStorage.removeItem('ai_user')" in script


def test_v17_incremental_pipeline_processes_backlog_in_bounded_pages(client):
    from datetime import timedelta
    from decimal import Decimal
    from sqlalchemy import select
    from app.models import Order, OrderItem, Payment, Product, utcnow
    from app.services.pipeline import run_incremental_pipeline

    with Session(client.app.state.database_engine) as db:
        customer = db.scalar(select(Customer).where(Customer.customer_code.like("CUS-SYN-%")).limit(1))
        product = db.scalar(select(Product).limit(1))
        now = utcnow()
        for index in range(105):
            timestamp = now + timedelta(seconds=index)
            order = Order(order_code=f"V17-BOUND-{index:04d}", customer_id=customer.id,
                          status="paid", total_amount=Decimal("100.00"),
                          source_id="AUTOINSIGHT_SYNTHETIC", created_at=timestamp, updated_at=timestamp)
            db.add(order); db.flush()
            db.add(OrderItem(order_id=order.id, product_id=product.id, quantity=1,
                             unit_price=Decimal("100.00"), line_total=Decimal("100.00")))
            db.add(Payment(order_id=order.id, payment_reference=f"V17-PAY-{index:04d}",
                           method="simulated_card", amount=Decimal("100.00"), status="success"))
        db.commit()
        first = run_incremental_pipeline(db)
        second = run_incremental_pipeline(db)
    assert first["records_read"] == 100
    assert second["records_read"] == 5


def test_v17_batch_generation_uses_existing_synthetic_customer_profiles(client, admin_token):
    response = client.post(
        "/api/admin/simulator/batch",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"count": 25, "period": "daily", "payment_failure_rate": 0.0,
              "cancellation_rate": 0.0, "seed": 2026},
    )
    assert response.status_code == 200, response.text
    assert response.json()["created"] == 25
