"""Persisted external synthetic transaction schedule and run history.

Revision ID: 20261203_01
Revises: 17be48daf139
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = "20261203_01"
down_revision = "17be48daf139"
branch_labels = None
depends_on = None

DT = sa.DateTime().with_variant(mysql.DATETIME(fsp=6), "mysql")

def upgrade():
    op.create_table(
        "scheduled_transaction_config",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("frequency", sa.String(10), nullable=False, server_default="daily"),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="Asia/Kolkata"),
        sa.Column("run_at", sa.String(5), nullable=False, server_default="09:00"),
        sa.Column("weekday", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("batch_size", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("payment_failure_rate", sa.Float(), nullable=False, server_default="0.06"),
        sa.Column("cancellation_rate", sa.Float(), nullable=False, server_default="0.04"),
        sa.Column("qstash_schedule_id", sa.String(100), nullable=True),
        sa.Column("qstash_synced_at", DT, nullable=True),
        sa.Column("updated_at", DT, nullable=False),
    )
    op.create_table(
        "scheduled_transaction_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("idempotency_key", sa.String(100), nullable=False),
        sa.Column("schedule_frequency", sa.String(10), nullable=False),
        sa.Column("scheduled_period", sa.String(24), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="running"),
        sa.Column("requested_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("batch_size", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("payment_failure_rate", sa.Float(), nullable=False, server_default="0.06"),
        sa.Column("cancellation_rate", sa.Float(), nullable=False, server_default="0.04"),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="Asia/Kolkata"),
        sa.Column("created_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("payment_failed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cancelled_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", DT, nullable=False),
        sa.Column("finished_at", DT, nullable=True),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
    )
    op.create_index("ix_scheduled_transaction_runs_idempotency_key", "scheduled_transaction_runs", ["idempotency_key"], unique=True)
    op.create_index("ix_scheduled_transaction_runs_status", "scheduled_transaction_runs", ["status"])
    op.create_table(
        "olist_source_archives",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source_id", sa.String(40), nullable=False, server_default="OLIST_HISTORICAL"),
        sa.Column("file_name", sa.String(160), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("column_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("original_size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("compressed_size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("compression", sa.String(20), nullable=False, server_default="gzip"),
        sa.Column("content_gzip", sa.LargeBinary(), nullable=False),
        sa.Column("acquired_at", DT, nullable=False),
        sa.UniqueConstraint("source_id", "file_name", name="uq_olist_source_archive_file"),
    )
    op.create_index("ix_olist_source_archives_source_id", "olist_source_archives", ["source_id"])

def downgrade():
    op.drop_index("ix_olist_source_archives_source_id", table_name="olist_source_archives")
    op.drop_table("olist_source_archives")
    op.drop_index("ix_scheduled_transaction_runs_status", table_name="scheduled_transaction_runs")
    op.drop_index("ix_scheduled_transaction_runs_idempotency_key", table_name="scheduled_transaction_runs")
    op.drop_table("scheduled_transaction_runs")
    op.drop_table("scheduled_transaction_config")
