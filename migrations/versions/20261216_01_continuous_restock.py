"""Record simulated inventory replenishment events.

Revision ID: 20261216_01
Revises: 20261204_01
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = "20261216_01"
down_revision = "20261204_01"
branch_labels = None
depends_on = None
DT = sa.DateTime().with_variant(mysql.DATETIME(fsp=6), "mysql")

def upgrade():
    op.create_table("continuous_order_slots",
        sa.Column("slot_key", sa.String(32), primary_key=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="running"),
        sa.Column("order_code", sa.String(40), nullable=True),
        sa.Column("started_at", DT, nullable=False),
        sa.Column("finished_at", DT, nullable=True),
        sa.Column("message", sa.Text(), nullable=False, server_default=""))
    op.create_index("ix_continuous_order_slots_status", "continuous_order_slots", ["status"])
    op.create_table("simulated_restock_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("idempotency_key", sa.String(120), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("quantity_added", sa.Integer(), nullable=False),
        sa.Column("quantity_before", sa.Integer(), nullable=False),
        sa.Column("quantity_after", sa.Integer(), nullable=False),
        sa.Column("created_at", DT, nullable=False))
    op.create_index("ix_simulated_restock_events_idempotency_key", "simulated_restock_events", ["idempotency_key"], unique=True)
    op.create_index("ix_simulated_restock_events_product_id", "simulated_restock_events", ["product_id"])
    op.create_index("ix_simulated_restock_events_created_at", "simulated_restock_events", ["created_at"])

def downgrade():
    op.drop_table("simulated_restock_events")
    op.drop_table("continuous_order_slots")
