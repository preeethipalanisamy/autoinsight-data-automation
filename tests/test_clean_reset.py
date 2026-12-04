from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import (AnalyticsOrderFact, Category, Customer, Inventory, Order,
                        Product, RawSourceRecord)
from app.services.clean_reset import reset_marketplace_to_launch_state
from app.services.marketplace import create_order
from app.services.seed import opening_inventory_values
from app.models import utcnow


def test_clean_reset_clears_activity_but_preserves_and_restocks_catalog(client):
    with Session(client.app.state.database_engine) as db:
        customer = db.scalar(select(Customer).where(Customer.customer_code.like("CUS-SYN-%")).limit(1))
        product = db.scalar(select(Product).options(joinedload(Product.category),
            joinedload(Product.inventory), joinedload(Product.seller)).limit(1))
        # Creating one real transaction also creates its analytics records through
        # the same service path exercised by customer checkout.
        create_order(db, customer, [{"product_id": product.id, "quantity": 1}],
                     "simulated_card", payment_outcome="success")
        timestamp = utcnow()
        db.add(AnalyticsOrderFact(source_id="AUTOINSIGHT_SYNTHETIC", source_order_id="RESET-FACT",
            customer_key=customer.customer_code, category_summary="Test", category_breakdown={"Test": 1},
            seller_summary="Test seller", order_status="paid", order_value=1,
            payment_status="success", payment_value=1, item_count=1,
            order_timestamp=timestamp, source_updated_at=timestamp))
        db.add(RawSourceRecord(source_id="AUTOINSIGHT_SYNTHETIC", entity_name="orders",
            source_key="RESET-RAW", payload={"order_code": "RESET-RAW"}))
        db.add(AnalyticsOrderFact(source_id="OLIST_ARCHIVE", source_order_id="KEEP-OLIST",
            customer_key=None, category_summary="Archive", category_breakdown={"Archive": 1},
            seller_summary="Archived seller", order_status="delivered", order_value=5,
            payment_status="paid", payment_value=5, item_count=1,
            order_timestamp=timestamp, source_updated_at=timestamp))
        db.add(RawSourceRecord(source_id="OLIST_ARCHIVE", entity_name="orders",
            source_key="KEEP-OLIST-RAW", payload={"order_code": "KEEP-OLIST-RAW"}))
        db.commit()
        catalog_count = int(db.scalar(select(func.count(Product.id))) or 0)
        result = reset_marketplace_to_launch_state(db)
        assert result["orders"] == 1
        assert result["products_restocked"] == catalog_count
        assert db.scalar(select(func.count(Order.id))) == 0
        assert db.scalar(select(func.count(AnalyticsOrderFact.id)).where(
            AnalyticsOrderFact.source_id == "AUTOINSIGHT_SYNTHETIC")) == 0
        assert db.scalar(select(func.count(RawSourceRecord.id)).where(
            RawSourceRecord.source_id == "AUTOINSIGHT_SYNTHETIC")) == 0
        assert db.scalar(select(func.count(AnalyticsOrderFact.id)).where(
            AnalyticsOrderFact.source_id == "OLIST_ARCHIVE")) == 1
        assert db.scalar(select(func.count(RawSourceRecord.id)).where(
            RawSourceRecord.source_id == "OLIST_ARCHIVE")) == 1
        assert db.scalar(select(func.count(Category.id))) == 6
        assert db.scalar(select(func.count(Customer.id))) >= 25
        for product in db.scalars(select(Product).options(joinedload(Product.category))).unique().all():
            stock = db.scalar(select(Inventory).where(Inventory.product_id == product.id))
            expected, reorder = opening_inventory_values(product)
            assert stock.quantity_available == expected
            assert stock.reorder_level == reorder
