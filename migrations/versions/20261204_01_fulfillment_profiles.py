"""Add seller/product fulfilment profiles and due timestamp for bounded automation.

Revision ID: 20261204_01
Revises: 20261203_01
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = "20261204_01"
down_revision = "20261203_01"
branch_labels = None
depends_on = None

DT = sa.DateTime().with_variant(mysql.DATETIME(fsp=6), "mysql")


def upgrade():
    op.add_column("sellers", sa.Column("fulfillment_profile", sa.String(20), nullable=False, server_default="standard"))
    op.add_column("products", sa.Column("fulfillment_profile", sa.String(20), nullable=False, server_default="standard"))
    op.add_column("orders", sa.Column("lifecycle_due_at", DT, nullable=True))
    op.create_index("ix_orders_lifecycle_due_at", "orders", ["lifecycle_due_at"])
    bind = op.get_bind()
    bind.execute(sa.text("UPDATE sellers SET fulfillment_profile = CASE seller_code "
                         "WHEN 'SEL-0001' THEN 'express' WHEN 'SEL-0003' THEN 'economy' "
                         "WHEN 'SEL-0004' THEN 'express' WHEN 'SEL-0006' THEN 'express' "
                         "WHEN 'SEL-0008' THEN 'economy' ELSE 'standard' END"))
    bind.execute(sa.text("UPDATE products SET fulfillment_profile = CASE "
                         "WHEN lower(name) LIKE '%headphone%' OR lower(name) LIKE '%watch%' THEN 'fragile' "
                         "WHEN lower(name) LIKE '%speaker%' OR lower(name) LIKE '%cookware%' "
                         "OR lower(name) LIKE '%bedsheet%' THEN 'bulky' ELSE 'standard' END"))


def downgrade():
    op.drop_index("ix_orders_lifecycle_due_at", table_name="orders")
    op.drop_column("orders", "lifecycle_due_at")
    op.drop_column("products", "fulfillment_profile")
    op.drop_column("sellers", "fulfillment_profile")
