from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import (Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, JSON, LargeBinary,
                        Numeric, String, Text, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.mysql import DATETIME as MYSQL_DATETIME
from app.core.database import Base


UTCDateTime = DateTime().with_variant(MYSQL_DATETIME(fsp=6), "mysql")

def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_code: Mapped[str] = mapped_column(String(36), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(190), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    city: Mapped[str] = mapped_column(String(100), default="Bengaluru")
    state: Mapped[str] = mapped_column(String(80), default="Karnataka")
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    orders: Mapped[list["Order"]] = relationship(back_populates="customer")


class Seller(Base):
    __tablename__ = "sellers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    seller_code: Mapped[str] = mapped_column(String(36), unique=True)
    seller_name: Mapped[str] = mapped_column(String(120))
    city: Mapped[str] = mapped_column(String(100))
    state: Mapped[str] = mapped_column(String(80))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    fulfillment_profile: Mapped[str] = mapped_column(String(20), default="standard", server_default="standard")
    products: Mapped[list["Product"]] = relationship(back_populates="seller")


class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str] = mapped_column(String(250), default="")
    products: Mapped[list["Product"]] = relationship(back_populates="category")


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sku: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    price: Mapped[float] = mapped_column(Numeric(12, 2))
    image_key: Mapped[str] = mapped_column(String(40), default="box")
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    seller_id: Mapped[int] = mapped_column(ForeignKey("sellers.id"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    fulfillment_profile: Mapped[str] = mapped_column(String(20), default="standard", server_default="standard")
    category: Mapped[Category] = relationship(back_populates="products")
    seller: Mapped[Seller] = relationship(back_populates="products")
    inventory: Mapped["Inventory"] = relationship(back_populates="product", uselist=False)


class Inventory(Base):
    __tablename__ = "inventory"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), unique=True)
    quantity_available: Mapped[int] = mapped_column(Integer, default=0)
    reorder_level: Mapped[int] = mapped_column(Integer, default=5)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)
    product: Mapped[Product] = relationship(back_populates="inventory")


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    status: Mapped[str] = mapped_column(String(30), default="created", index=True)
    total_amount: Mapped[float] = mapped_column(Numeric(12, 2))
    source_id: Mapped[str] = mapped_column(String(40), default="AUTOINSIGHT_SYNTHETIC")
    idempotency_key: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, index=True)
    lifecycle_due_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True, index=True)
    customer: Mapped[Customer] = relationship(back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    payments: Mapped[list["Payment"]] = relationship(back_populates="order", cascade="all, delete-orphan")


class OrderItem(Base):
    __tablename__ = "order_items"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[float] = mapped_column(Numeric(12, 2))
    line_total: Mapped[float] = mapped_column(Numeric(12, 2))
    order: Mapped[Order] = relationship(back_populates="items")
    product: Mapped[Product] = relationship()
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_order_item_quantity_positive"),)


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    payment_reference: Mapped[str] = mapped_column(String(50), unique=True)
    method: Mapped[str] = mapped_column(String(30), default="simulated_card")
    amount: Mapped[float] = mapped_column(Numeric(12, 2))
    status: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    order: Mapped[Order] = relationship(back_populates="payments")


class OrderStatusHistory(Base):
    __tablename__ = "order_status_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    from_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(String(30))
    note: Mapped[str] = mapped_column(String(250), default="")
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class FulfillmentEvent(Base):
    __tablename__ = "fulfillment_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(40))
    location: Mapped[str] = mapped_column(String(120), default="AutoInsight fulfilment hub")
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class AnalyticsOrderFact(Base):
    __tablename__ = "analytics_order_facts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[str] = mapped_column(String(40), index=True)
    source_order_id: Mapped[str] = mapped_column(String(80))
    customer_key: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    category_summary: Mapped[str] = mapped_column(String(500), default="Unknown")
    category_breakdown: Mapped[dict] = mapped_column(JSON, default=dict)
    seller_summary: Mapped[str] = mapped_column(String(500), default="Unknown")
    order_status: Mapped[str] = mapped_column(String(30), index=True)
    order_value: Mapped[float] = mapped_column(Numeric(12, 2))
    payment_status: Mapped[str] = mapped_column(String(30), default="unknown")
    payment_value: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    review_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    item_count: Mapped[int] = mapped_column(Integer, default=0)
    order_timestamp: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    source_updated_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    loaded_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    __table_args__ = (UniqueConstraint("source_id", "source_order_id", name="uq_fact_source_order"),)


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_type: Mapped[str] = mapped_column(String(30), default="incremental")
    status: Mapped[str] = mapped_column(String(20), default="running", index=True)
    records_read: Mapped[int] = mapped_column(Integer, default=0)
    records_loaded: Mapped[int] = mapped_column(Integer, default=0)
    records_updated: Mapped[int] = mapped_column(Integer, default=0)
    records_rejected: Mapped[int] = mapped_column(Integer, default=0)
    duplicates_skipped: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0)
    message: Mapped[str] = mapped_column(Text, default="")


class Watermark(Base):
    __tablename__ = "pipeline_watermarks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pipeline_name: Mapped[str] = mapped_column(String(80), unique=True)
    last_value: Mapped[str] = mapped_column(String(80), default="")
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class RawSourceRecord(Base):
    __tablename__ = "raw_source_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[str] = mapped_column(String(40), index=True)
    entity_name: Mapped[str] = mapped_column(String(80))
    source_key: Mapped[str] = mapped_column(String(100))
    payload: Mapped[dict] = mapped_column(JSON)
    ingested_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    __table_args__ = (UniqueConstraint("source_id", "entity_name", "source_key", name="uq_raw_source_key"),)


class DataQualityIssue(Base):
    __tablename__ = "data_quality_issues"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pipeline_run_id: Mapped[int | None] = mapped_column(ForeignKey("pipeline_runs.id"), nullable=True)
    source_id: Mapped[str] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(20))
    rule_code: Mapped[str] = mapped_column(String(80))
    details: Mapped[str] = mapped_column(Text)
    record_key: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ScheduledTransactionConfig(Base):
    __tablename__ = "scheduled_transaction_config"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    frequency: Mapped[str] = mapped_column(String(10), default="daily")
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    run_at: Mapped[str] = mapped_column(String(5), default="09:00")
    weekday: Mapped[int] = mapped_column(Integer, default=0)  # Monday=0
    batch_size: Mapped[int] = mapped_column(Integer, default=10)
    payment_failure_rate: Mapped[float] = mapped_column(Float, default=0.06)
    cancellation_rate: Mapped[float] = mapped_column(Float, default=0.04)
    qstash_schedule_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    qstash_synced_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class ScheduledTransactionRun(Base):
    __tablename__ = "scheduled_transaction_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    schedule_frequency: Mapped[str] = mapped_column(String(10))
    scheduled_period: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(20), default="running", index=True)
    requested_count: Mapped[int] = mapped_column(Integer, default=0)
    batch_size: Mapped[int] = mapped_column(Integer, default=10)
    payment_failure_rate: Mapped[float] = mapped_column(Float, default=0.06)
    cancellation_rate: Mapped[float] = mapped_column(Float, default=0.04)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    created_count: Mapped[int] = mapped_column(Integer, default=0)
    payment_failed_count: Mapped[int] = mapped_column(Integer, default=0)
    cancelled_count: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    message: Mapped[str] = mapped_column(Text, default="")


class SimulatedRestockEvent(Base):
    __tablename__ = "simulated_restock_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    quantity_added: Mapped[int] = mapped_column(Integer)
    quantity_before: Mapped[int] = mapped_column(Integer)
    quantity_after: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)
    product: Mapped[Product] = relationship()


class ContinuousOrderSlot(Base):
    __tablename__ = "continuous_order_slots"
    slot_key: Mapped[str] = mapped_column(String(32), primary_key=True)
    status: Mapped[str] = mapped_column(String(20), default="running", index=True)
    order_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    message: Mapped[str] = mapped_column(Text, default="")


class OlistSourceArchive(Base):
    __tablename__ = "olist_source_archives"
    __table_args__ = (UniqueConstraint("source_id", "file_name", name="uq_olist_source_archive_file"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[str] = mapped_column(String(40), default="OLIST_HISTORICAL", index=True)
    file_name: Mapped[str] = mapped_column(String(160))
    sha256: Mapped[str] = mapped_column(String(64))
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    column_count: Mapped[int] = mapped_column(Integer, default=0)
    original_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    compressed_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    compression: Mapped[str] = mapped_column(String(20), default="gzip")
    content_gzip: Mapped[bytes] = mapped_column(LargeBinary)
    acquired_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
