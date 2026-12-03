from __future__ import annotations

import random
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (Customer, Order, ScheduledTransactionConfig,
                        ScheduledTransactionRun, utcnow)
from app.services.marketplace import cancel_order, make_simulated_order

MAX_BATCH_SIZE = 25
STALE_RUN_MINUTES = 15
SCHEDULE_GRACE_MINUTES = 120
EARLY_TRIGGER_TOLERANCE_MINUTES = 2


def get_or_create_config(db: Session) -> ScheduledTransactionConfig:
    config = db.get(ScheduledTransactionConfig, 1)
    if config is None:
        config = ScheduledTransactionConfig(id=1, enabled=False, timezone=settings.scheduler_timezone)
        db.add(config)
        db.commit()
        db.refresh(config)
    return config


def config_payload(config: ScheduledTransactionConfig) -> dict:
    hour, minute = config.run_at.split(":") if ":" in config.run_at else ("09", "00")
    cron_weekday = "*" if config.frequency == "daily" else str((int(config.weekday) + 1) % 7)
    return {
        "enabled": config.enabled, "frequency": config.frequency,
        "timezone": config.timezone, "run_at": config.run_at,
        "weekday": config.weekday, "batch_size": config.batch_size,
        "payment_failure_rate": config.payment_failure_rate,
        "cancellation_rate": config.cancellation_rate,
        "external_scheduler": "Upstash QStash",
        "external_trigger_path": "/api/scheduler/transactions",
        "grace_minutes": SCHEDULE_GRACE_MINUTES,
        "early_trigger_tolerance_minutes": EARLY_TRIGGER_TOLERANCE_MINUTES,
        "maximum_batch_size": MAX_BATCH_SIZE,
        "cron_expression": f"{int(minute)} {int(hour)} * * {cron_weekday}",
        "qstash_cron_expression": f"CRON_TZ={config.timezone} {int(minute)} {int(hour)} * * {cron_weekday}",
        "qstash_schedule_id": config.qstash_schedule_id,
        "qstash_synced_at": config.qstash_synced_at.isoformat() if config.qstash_synced_at else None,
    }


def save_config(db: Session, payload: dict) -> ScheduledTransactionConfig:
    try:
        ZoneInfo(payload["timezone"])
    except (ZoneInfoNotFoundError, KeyError) as exc:
        raise ValueError("timezone must be a valid IANA timezone, e.g. Asia/Kolkata") from exc
    config = get_or_create_config(db)
    for key, value in payload.items():
        setattr(config, key, value)
    config.qstash_schedule_id = None
    config.qstash_synced_at = None
    config.updated_at = utcnow()
    db.commit()
    db.refresh(config)
    return config


def _period_key(config: ScheduledTransactionConfig, local_now: datetime) -> str:
    if config.frequency == "weekly":
        iso = local_now.isocalendar()
        return f"weekly:{iso.year}-W{iso.week:02d}"
    return f"daily:{local_now.date().isoformat()}"


def _local_schedule_context(config: ScheduledTransactionConfig, now: datetime | None):
    try:
        tz = ZoneInfo(config.timezone)
    except ZoneInfoNotFoundError as exc:
        raise ValueError("Stored scheduler timezone is invalid") from exc
    instant = now or datetime.now(tz)
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=tz)
    local_now = instant.astimezone(tz)
    return local_now


def _is_due(config: ScheduledTransactionConfig, local_now: datetime) -> bool:
    if not config.enabled:
        return False
    if config.frequency == "weekly" and local_now.weekday() != config.weekday:
        return False
    try:
        hour, minute = (int(x) for x in config.run_at.split(":"))
    except Exception:
        return False
    scheduled = local_now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    delta = local_now - scheduled
    return (timedelta(minutes=-EARLY_TRIGGER_TOLERANCE_MINUTES) <= delta
            <= timedelta(minutes=SCHEDULE_GRACE_MINUTES))


def _snapshot_config(run: ScheduledTransactionRun, config: ScheduledTransactionConfig) -> None:
    run.schedule_frequency = config.frequency
    run.batch_size = min(config.batch_size, MAX_BATCH_SIZE)
    run.requested_count = run.batch_size
    run.payment_failure_rate = config.payment_failure_rate
    run.cancellation_rate = config.cancellation_rate
    run.timezone = config.timezone


def queue_scheduled_transactions(db: Session, now: datetime | None = None) -> dict:
    """Persist/claim a schedule-period row before executing the bounded batch."""
    config = get_or_create_config(db)
    if not config.enabled:
        return {"status": "disabled", "created": 0, "message": "Scheduled transactions are disabled."}
    local_now = _local_schedule_context(config, now)
    if not _is_due(config, local_now):
        return {"status": "not_due", "created": 0, "message": "The configured schedule is not due in this execution window."}

    period = _period_key(config, local_now)
    key = f"synthetic-transactions:{period}"
    run = db.scalar(select(ScheduledTransactionRun).where(
        ScheduledTransactionRun.idempotency_key == key).with_for_update())
    if run and run.status == "success":
        return {"status": "duplicate_ignored", "run_id": run.id, "created": run.created_count,
                "message": "This schedule period has already completed successfully."}
    if run and run.status == "running":
        age = utcnow() - run.started_at
        if age < timedelta(minutes=STALE_RUN_MINUTES):
            return {"status": "already_running", "run_id": run.id, "created": 0,
                    "message": "A run for this schedule period is already in progress."}
        run.status = "queued"
        run.message = "Previous execution became stale; a safe retry has been queued."
        run.finished_at = None
        db.commit()
        return {"status": "queued", "run_id": run.id, "period": period,
                "message": "Stale execution safely queued for retry using its original configuration snapshot."}
    if run and run.status == "queued":
        return {"status": "queued", "run_id": run.id, "period": period,
                "message": "A queued execution is ready to be resumed."}
    if run is None:
        run = ScheduledTransactionRun(idempotency_key=key, scheduled_period=period,
                                      status="queued", started_at=utcnow())
        _snapshot_config(run, config)
        db.add(run)
        try:
            db.commit()
            db.refresh(run)
        except IntegrityError:
            db.rollback()
            existing = db.scalar(select(ScheduledTransactionRun).where(
                ScheduledTransactionRun.idempotency_key == key))
            return {"status": "already_running", "run_id": existing.id if existing else None,
                    "created": 0, "message": "A concurrent scheduler request claimed this period."}
    else:
        run.status = "queued"
        run.finished_at = None
        run.started_at = utcnow()
        run.message = "Failed execution queued for an idempotent retry using its original configuration snapshot."
        db.commit()
    return {"status": "queued", "run_id": run.id, "period": period,
            "requested": run.requested_count, "message": "Scheduled batch persisted and queued."}


def run_scheduled_transactions(db: Session, now: datetime | None = None,
                               claimed_run_id: int | None = None) -> dict:
    """Execute a claimed run; retries skip already-created deterministic order keys."""
    config = get_or_create_config(db)
    if claimed_run_id is None:
        queued = queue_scheduled_transactions(db, now=now)
        if queued.get("status") != "queued":
            return queued
        claimed_run_id = queued["run_id"]

    run = db.scalar(select(ScheduledTransactionRun).where(
        ScheduledTransactionRun.id == claimed_run_id).with_for_update())
    if run is None:
        return {"status": "not_found", "created": 0, "message": "Scheduled run claim was not found."}
    if run.status == "success":
        return {"status": "duplicate_ignored", "run_id": run.id,
                "created": run.created_count, "message": "This schedule period has already completed."}
    if run.status == "running" and utcnow() - run.started_at < timedelta(minutes=STALE_RUN_MINUTES):
        return {"status": "already_running", "run_id": run.id, "created": 0,
                "message": "A run for this schedule period is already in progress."}

    period = run.scheduled_period
    key = run.idempotency_key
    batch_size = min(run.batch_size or run.requested_count or 10, MAX_BATCH_SIZE)
    failure_rate = run.payment_failure_rate
    cancellation_rate = run.cancellation_rate
    run.status = "running"
    run.started_at = utcnow()
    run.finished_at = None
    run.message = "Scheduled batch execution started."
    db.commit()

    customers = db.scalars(select(Customer).where(Customer.is_admin.is_(False),
        Customer.is_active.is_(True)).order_by(Customer.id)).all()
    if not customers:
        run.status = "failed"
        run.finished_at = utcnow()
        run.message = "No active non-administrator customer accounts are available."
        db.commit()
        return {"status": "failed", "run_id": run.id, "created": 0, "message": run.message}

    created = 0
    try:
        for index in range(1, batch_size + 1):
            order_key = f"AUTOINSIGHT-SCHED:{period}:{index}"
            existing = db.scalar(select(Order.id).where(Order.idempotency_key == order_key))
            if existing:
                continue
            rng = random.Random(f"{key}:{index}")
            customer = customers[rng.randrange(len(customers))]
            order = make_simulated_order(db, customer, rng,
                payment_failure_rate=failure_rate, idempotency_key=order_key)
            created += 1
            if order.status != "payment_failed" and rng.random() < cancellation_rate:
                cancel_order(db, order)
        prefix = f"AUTOINSIGHT-SCHED:{period}:%"
        run.created_count = int(db.scalar(select(func.count(Order.id)).where(
            Order.idempotency_key.like(prefix))) or 0)
        run.payment_failed_count = int(db.scalar(select(func.count(Order.id)).where(
            Order.idempotency_key.like(prefix), Order.status == "payment_failed")) or 0)
        run.cancelled_count = int(db.scalar(select(func.count(Order.id)).where(
            Order.idempotency_key.like(prefix), Order.status == "cancelled")) or 0)
        run.status = "success"
        run.finished_at = utcnow()
        run.message = "Scheduled synthetic transaction batch completed. Order idempotency keys protect safe retries."
        db.commit()
    except Exception as exc:
        db.rollback()
        run = db.get(ScheduledTransactionRun, claimed_run_id)
        run.status = "failed"
        run.finished_at = utcnow()
        run.message = f"{type(exc).__name__}: {str(exc)[:700]}"
        db.commit()
        return {"status": "failed", "run_id": run.id, "created": created, "message": run.message}

    return {"status": "success", "run_id": run.id, "period": period,
            "requested": batch_size, "created": created,
            "payment_failed": run.payment_failed_count, "cancelled": run.cancelled_count,
            "message": run.message}
