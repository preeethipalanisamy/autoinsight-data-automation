from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.models import DataQualityIssue, PipelineRun
from app.services.monitoring import evaluate_monitoring_alerts
from types import SimpleNamespace


def test_monitoring_generates_failure_rejection_and_repeated_rule_alerts(client, monkeypatch):
    engine = client.app.state.database_engine
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    monkeypatch.setattr("app.services.monitoring.settings", SimpleNamespace(
        alert_failed_runs_threshold=2, alert_rejection_rate_pct=5.0,
        alert_repeated_rule_threshold=3, alert_stale_success_hours=24))
    with Session(engine) as db:
        for _ in range(2):
            db.add(PipelineRun(run_type="incremental", status="failed", records_read=20,
                records_rejected=4, started_at=now - timedelta(hours=1), finished_at=now - timedelta(minutes=50)))
        for _ in range(3):
            db.add(DataQualityIssue(source_id="TEST_SOURCE", severity="warning",
                rule_code="MISSING_KEY", details="test issue", record_key="row", created_at=now - timedelta(minutes=20)))
        db.commit()
        result = evaluate_monitoring_alerts(db, now=now)
    codes = {item["code"] for item in result["alerts"]}
    assert "REPEATED_PIPELINE_FAILURES" in codes
    assert "HIGH_REJECTION_RATE" in codes
    assert "REPEATED_QUALITY_RULE" in codes
    assert result["alert_count"] == len(result["alerts"])


def test_monitoring_ignores_old_events_and_zero_read_runs(client, monkeypatch):
    engine = client.app.state.database_engine
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    monkeypatch.setattr("app.services.monitoring.settings", SimpleNamespace(
        alert_failed_runs_threshold=1, alert_rejection_rate_pct=1.0,
        alert_repeated_rule_threshold=1, alert_stale_success_hours=24))
    with Session(engine) as db:
        db.add(PipelineRun(run_type="incremental", status="failed", records_read=0,
            records_rejected=10, started_at=now - timedelta(days=2), finished_at=now - timedelta(days=2)))
        db.add(DataQualityIssue(source_id="TEST_SOURCE", severity="warning",
            rule_code="OLD_RULE", details="old", record_key="old", created_at=now - timedelta(days=2)))
        db.commit()
        result = evaluate_monitoring_alerts(db, now=now)
    assert result["alerts"] == []


def test_monitoring_endpoint_is_admin_only(client, admin_token, customer_token):
    assert client.get("/api/admin/operations").status_code == 401
    assert client.get("/api/admin/operations", headers={"Authorization": f"Bearer {customer_token}"}).status_code == 403
    response = client.get("/api/admin/operations", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    assert "monitoring" in response.json()
    assert response.json()["monitoring"]["window_hours"] == 24


def test_monitoring_detects_stale_successful_refresh(client, monkeypatch):
    engine = client.app.state.database_engine
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    monkeypatch.setattr("app.services.monitoring.settings", SimpleNamespace(
        alert_failed_runs_threshold=2, alert_rejection_rate_pct=5.0,
        alert_repeated_rule_threshold=10, alert_stale_success_hours=24))
    with Session(engine) as db:
        db.add(PipelineRun(run_type="incremental", status="success", started_at=now - timedelta(hours=30),
            finished_at=now - timedelta(hours=29)))
        db.commit()
        result = evaluate_monitoring_alerts(db, now=now)
    assert any(item["code"] == "STALE_PIPELINE_DATA" for item in result["alerts"])
