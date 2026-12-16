from __future__ import annotations

from sqlalchemy import func, select, delete
from sqlalchemy.orm import Session, joinedload

from app.models import (AnalyticsOrderFact, DataQualityIssue, FulfillmentEvent, Inventory,
                        Order, OrderItem, OrderStatusHistory, Payment, PipelineRun,
                        Product, RawSourceRecord, ScheduledTransactionConfig,
                        ScheduledTransactionRun, SimulatedRestockEvent,
                        ContinuousOrderSlot, Watermark, utcnow)
from app.services.seed import opening_inventory_values

ACTIVE_SOURCE_IDS = ("AUTOINSIGHT_SYNTHETIC", "AUTOINSIGHT_HISTORICAL")


def reset_marketplace_to_launch_state(db: Session) -> dict[str, int]:
    """Remove transactional/analytics activity while retaining marketplace reference data."""
    order_boundary = int(db.scalar(select(func.max(Order.id))) or 0)
    counts = {
        "orders": int(db.scalar(select(func.count(Order.id))) or 0),
        "facts": int(db.scalar(select(func.count(AnalyticsOrderFact.id)).where(
            AnalyticsOrderFact.source_id.in_(ACTIVE_SOURCE_IDS))) or 0),
        "raw_snapshots": int(db.scalar(select(func.count(RawSourceRecord.id)).where(
            RawSourceRecord.source_id.in_(ACTIVE_SOURCE_IDS))) or 0),
        "quality_events": int(db.scalar(select(func.count(DataQualityIssue.id)).where(
            DataQualityIssue.source_id.in_(ACTIVE_SOURCE_IDS))) or 0),
        "pipeline_runs": int(db.scalar(select(func.count(PipelineRun.id)).where(
            PipelineRun.run_type.in_(("incremental", "synthetic_history_seed")))) or 0),
        "scheduled_runs": int(db.scalar(select(func.count(ScheduledTransactionRun.id))) or 0),
    }

    # Delete dependent operational records before their parent orders.
    db.execute(delete(FulfillmentEvent))
    db.execute(delete(OrderStatusHistory))
    db.execute(delete(Payment))
    db.execute(delete(OrderItem))
    db.execute(delete(Order))
    db.execute(delete(SimulatedRestockEvent))
    db.execute(delete(ContinuousOrderSlot))

    # The clean launch starts with one analytics source and no prior pipeline cursor.
    db.execute(delete(DataQualityIssue).where(DataQualityIssue.source_id.in_(ACTIVE_SOURCE_IDS)))
    db.execute(delete(AnalyticsOrderFact).where(AnalyticsOrderFact.source_id.in_(ACTIVE_SOURCE_IDS)))
    db.execute(delete(RawSourceRecord).where(RawSourceRecord.source_id.in_(ACTIVE_SOURCE_IDS)))
    db.execute(delete(PipelineRun).where(
        PipelineRun.run_type.in_(("incremental", "synthetic_history_seed"))))
    db.execute(delete(Watermark).where(Watermark.pipeline_name == "synthetic_orders"))
    db.execute(delete(ScheduledTransactionRun))

    products = db.scalars(select(Product).options(joinedload(Product.category),
        joinedload(Product.inventory)).order_by(Product.id)).unique().all()
    restored = 0
    for product in products:
        quantity, reorder = opening_inventory_values(product)
        if product.inventory is None:
            db.add(Inventory(product_id=product.id, quantity_available=quantity,
                             reorder_level=reorder))
        else:
            product.inventory.quantity_available = quantity
            product.inventory.reorder_level = reorder
        restored += 1

    # Retire any older recurring batch schedule. Lifecycle scheduling has its own
    # single low-frequency QStash schedule and is configured separately.
    config = db.get(ScheduledTransactionConfig, 1)
    if config:
        config.enabled = False
        config.qstash_schedule_id = None
        config.qstash_synced_at = utcnow()

    db.commit()
    return {**counts, "products_restocked": restored,
            "lifecycle_activation_order_id_boundary": order_boundary}
