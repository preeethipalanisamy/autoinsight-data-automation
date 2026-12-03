"""Rule-based operational alerts derived from pipeline and quality history.

Alerts are evaluated on demand and are not persisted or externally delivered.
"""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models import DataQualityIssue, PipelineRun


def evaluate_monitoring_alerts(db: Session, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    since = now - timedelta(hours=24)
    alerts: list[dict] = []
    recent_runs = db.scalars(select(PipelineRun).where(PipelineRun.started_at >= since)
        .order_by(PipelineRun.started_at.desc()).limit(100)).all()
    failed_runs = [run for run in recent_runs if run.status == "failed"]
    if len(failed_runs) >= settings.alert_failed_runs_threshold:
        alerts.append({"code": "REPEATED_PIPELINE_FAILURES", "severity": "critical",
            "title": "Repeated pipeline failures",
            "message": f"{len(failed_runs)} failed pipeline runs were recorded in the last 24 hours.",
            "observed_value": len(failed_runs), "threshold": settings.alert_failed_runs_threshold,
            "window_hours": 24})
    for run in recent_runs:
        read = max(int(run.records_read or 0), 0)
        rejected = max(int(run.records_rejected or 0), 0)
        rate = rejected / read * 100 if read else 0.0
        if read and rate >= settings.alert_rejection_rate_pct:
            alerts.append({"code": "HIGH_REJECTION_RATE", "severity": "warning",
                "title": f"High rejection rate in pipeline run #{run.id}",
                "message": f"{rejected} of {read} records were rejected ({rate:.2f}%).",
                "observed_value": round(rate, 2), "threshold": settings.alert_rejection_rate_pct,
                "pipeline_run_id": run.id})
    repeated_rules = db.execute(select(DataQualityIssue.source_id, DataQualityIssue.rule_code,
        func.count(DataQualityIssue.id)).where(DataQualityIssue.created_at >= since)
        .group_by(DataQualityIssue.source_id, DataQualityIssue.rule_code)
        .having(func.count(DataQualityIssue.id) >= settings.alert_repeated_rule_threshold)
        .order_by(func.count(DataQualityIssue.id).desc())).all()
    for source_id, rule_code, count in repeated_rules:
        alerts.append({"code": "REPEATED_QUALITY_RULE", "severity": "warning",
            "title": f"Recurring quality rule: {rule_code}",
            "message": f"{count} issue events for {rule_code} from {source_id} were recorded in 24 hours.",
            "observed_value": int(count), "threshold": settings.alert_repeated_rule_threshold,
            "source_id": source_id, "rule_code": rule_code, "window_hours": 24})
    last_success = db.scalar(select(PipelineRun).where(PipelineRun.status == "success")
        .order_by(PipelineRun.finished_at.desc()).limit(1))
    if last_success and last_success.finished_at:
        age_hours = max((now - last_success.finished_at).total_seconds() / 3600, 0)
        if age_hours >= settings.alert_stale_success_hours:
            alerts.append({"code": "STALE_PIPELINE_DATA", "severity": "warning",
                "title": "Pipeline data may be stale",
                "message": f"The last successful refresh finished {age_hours:.1f} hours ago.",
                "observed_value": round(age_hours, 2), "threshold": settings.alert_stale_success_hours,
                "last_success_at": last_success.finished_at.isoformat()})
    alerts.sort(key=lambda item: (0 if item["severity"] == "critical" else 1, item["code"], item.get("pipeline_run_id", 0)))
    return {"generated_at": now.isoformat(), "window_hours": 24, "alert_count": len(alerts),
        "alerts": alerts, "thresholds": {"rejection_rate_pct": settings.alert_rejection_rate_pct,
        "failed_runs": settings.alert_failed_runs_threshold,
        "repeated_rule_events": settings.alert_repeated_rule_threshold,
        "stale_success_hours": settings.alert_stale_success_hours},
        "delivery": "In-dashboard evaluation only; no email, SMS, webhook or background notification is configured."}
