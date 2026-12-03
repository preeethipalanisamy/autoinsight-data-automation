from datetime import datetime, timezone
from dataclasses import replace
import base64
import hashlib
import time
import jwt
from zoneinfo import ZoneInfo

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Order, ScheduledTransactionRun
from app.services.scheduled_transactions import run_scheduled_transactions


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_scheduler_config_is_admin_only_and_validates_timezone(client, admin_token, customer_token):
    assert client.get("/api/admin/scheduler/config").status_code == 401
    assert client.get("/api/admin/scheduler/config", headers=auth(customer_token)).status_code == 403
    payload = {"enabled": True, "frequency": "weekly", "timezone": "Asia/Kolkata",
               "run_at": "09:30", "weekday": 2, "batch_size": 12,
               "payment_failure_rate": 0.05, "cancellation_rate": 0.03}
    response = client.put("/api/admin/scheduler/config", headers=auth(admin_token), json=payload)
    assert response.status_code == 200, response.text
    assert response.json()["frequency"] == "weekly"
    assert response.json()["batch_size"] == 12
    payload["timezone"] = "Not/A_Real_Zone"
    invalid = client.put("/api/admin/scheduler/config", headers=auth(admin_token), json=payload)
    assert invalid.status_code == 422


def _qstash_signature(body: bytes, url: str, key: str) -> str:
    body_hash = base64.urlsafe_b64encode(hashlib.sha256(body).digest()).decode().rstrip("=")
    now = int(time.time())
    return jwt.encode({"iss": "Upstash", "sub": url, "exp": now + 300,
                       "nbf": now - 1, "body": body_hash}, key, algorithm="HS256")


def test_external_scheduler_requires_qstash_signature(client, monkeypatch):
    import app.main as main_module
    monkeypatch.setattr(main_module, "settings", replace(settings,
        qstash_current_signing_key="", qstash_next_signing_key=""))
    assert client.post("/api/scheduler/transactions", content=b"{}").status_code == 503
    monkeypatch.setattr(main_module, "settings", replace(settings,
        qstash_current_signing_key="current-signing-key", qstash_next_signing_key="next-signing-key",
        qstash_destination_url="http://testserver/api/scheduler/transactions"))
    assert client.post("/api/scheduler/transactions", content=b"{}",
        headers={"Upstash-Signature": "not-a-jwt"}).status_code == 401


def test_qstash_signature_binds_body_and_destination_url():
    from app.core.qstash import verify_qstash_signature
    body=b"{}"; url="https://example.onrender.com/api/scheduler/transactions"
    signature=_qstash_signature(body,url,"qstash-test-signing-key-for-unit-tests-0001")
    assert verify_qstash_signature(signature,body,url,"qstash-test-signing-key-for-unit-tests-0001","qstash-next-signing-key-for-unit-tests-0002")
    rotated_signature = _qstash_signature(body, url, "qstash-next-signing-key-for-unit-tests-0002")
    assert verify_qstash_signature(rotated_signature,body,url,"qstash-test-signing-key-for-unit-tests-0001","qstash-next-signing-key-for-unit-tests-0002")
    assert not verify_qstash_signature(signature,b"{\"changed\":true}",url,"qstash-test-signing-key-for-unit-tests-0001","qstash-next-signing-key-for-unit-tests-0002")
    assert not verify_qstash_signature(signature,body,url+"?other=1","qstash-test-signing-key-for-unit-tests-0001","qstash-next-signing-key-for-unit-tests-0002")


def test_daily_scheduled_batch_is_idempotent_and_persisted(client, admin_token, monkeypatch):
    current_key = "qstash-current-signing-key-for-tests"
    next_key = "qstash-next-signing-key-for-tests"
    destination = "http://testserver/api/scheduler/transactions"
    import app.main as main_module
    monkeypatch.setattr(main_module, "settings", replace(settings,
        qstash_current_signing_key=current_key, qstash_next_signing_key=next_key,
        qstash_destination_url=destination))
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    schedule_time = now.strftime("%H:%M")
    payload = {"enabled": True, "frequency": "daily", "timezone": "Asia/Kolkata",
               "run_at": schedule_time, "weekday": now.weekday(), "batch_size": 3,
               "payment_failure_rate": 0, "cancellation_rate": 0}
    saved = client.put("/api/admin/scheduler/config", headers=auth(admin_token), json=payload)
    assert saved.status_code == 200, saved.text

    body = b"{}"
    headers = {"Upstash-Signature": _qstash_signature(body, destination, current_key),
               "Content-Type": "application/json"}
    first = client.post("/api/scheduler/transactions", headers=headers, content=body)
    assert first.status_code == 200, first.text
    result = first.json()
    assert result["status"] == "success"
    assert result["requested"] == 3

    second = client.post("/api/scheduler/transactions", headers=headers, content=body)
    assert second.status_code == 200, second.text
    assert second.json()["status"] == "duplicate_ignored"

    with Session(client.app.state.database_engine) as db:
        scheduled_orders = db.scalar(select(func.count(Order.id)).where(Order.idempotency_key.like("AUTOINSIGHT-SCHED:%")))
        runs = db.scalars(select(ScheduledTransactionRun)).all()
        assert scheduled_orders == 3
        assert len(runs) == 1
        assert runs[0].status == "success"
        assert runs[0].created_count == 3

    history = client.get("/api/admin/scheduler/runs", headers=auth(admin_token))
    assert history.status_code == 200
    assert history.json()[0]["created"] == 3


def test_weekly_schedule_is_not_due_on_wrong_weekday(client, monkeypatch):
    from app.models import ScheduledTransactionConfig
    from app.services.scheduled_transactions import run_scheduled_transactions
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    wrong_day = (now.weekday() + 1) % 7
    with Session(client.app.state.database_engine) as db:
        db.add(ScheduledTransactionConfig(id=1, enabled=True, frequency="weekly",
             timezone="Asia/Kolkata", run_at=now.strftime("%H:%M"), weekday=wrong_day,
             batch_size=1, payment_failure_rate=0, cancellation_rate=0))
        db.commit()
        result = run_scheduled_transactions(db, now=now)
        assert result["status"] == "not_due"



def test_qstash_delivery_retry_resumes_partial_batch_without_duplicate_orders(client, admin_token, monkeypatch):
    current_key = "qstash-current-signing-key-for-retry-tests-0001"
    next_key = "qstash-next-signing-key-for-retry-tests-0002"
    destination = "http://testserver/api/scheduler/transactions"
    import app.main as main_module
    import app.services.scheduled_transactions as scheduled_service
    monkeypatch.setattr(main_module, "settings", replace(settings,
        qstash_current_signing_key=current_key, qstash_next_signing_key=next_key,
        qstash_destination_url=destination))
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    config = {"enabled": True, "frequency": "daily", "timezone": "Asia/Kolkata",
              "run_at": now.strftime("%H:%M"), "weekday": now.weekday(),
              "batch_size": 3, "payment_failure_rate": 0, "cancellation_rate": 0}
    assert client.put("/api/admin/scheduler/config", headers=auth(admin_token), json=config).status_code == 200

    original = scheduled_service.make_simulated_order
    calls = {"count": 0}
    def fail_once(*args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 2:
            raise RuntimeError("test-only transient database interruption")
        return original(*args, **kwargs)
    monkeypatch.setattr(scheduled_service, "make_simulated_order", fail_once)

    body = b"{}"
    headers = {"Upstash-Signature": _qstash_signature(body, destination, current_key),
               "Content-Type": "application/json"}
    first = client.post("/api/scheduler/transactions", headers=headers, content=body)
    assert first.status_code == 503

    monkeypatch.setattr(scheduled_service, "make_simulated_order", original)
    second = client.post("/api/scheduler/transactions", headers=headers, content=body)
    assert second.status_code == 200, second.text
    assert second.json()["status"] == "success"

    with Session(client.app.state.database_engine) as db:
        order_count = db.scalar(select(func.count(Order.id)).where(Order.idempotency_key.like("AUTOINSIGHT-SCHED:%")))
        run = db.scalar(select(ScheduledTransactionRun))
        assert order_count == 3
        assert run.status == "success"
        assert run.created_count == 3



def test_duplicate_delivery_during_active_run_returns_retryable_503(client, admin_token, monkeypatch):
    from app.models import ScheduledTransactionConfig, utcnow
    current_key = "qstash-current-signing-key-active-run-0001"
    next_key = "qstash-next-signing-key-active-run-0002"
    destination = "http://testserver/api/scheduler/transactions"
    import app.main as main_module
    monkeypatch.setattr(main_module, "settings", replace(settings,
        qstash_current_signing_key=current_key, qstash_next_signing_key=next_key,
        qstash_destination_url=destination))
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    with Session(client.app.state.database_engine) as db:
        db.add(ScheduledTransactionConfig(id=1, enabled=True, frequency="daily",
            timezone="Asia/Kolkata", run_at=now.strftime("%H:%M"), weekday=now.weekday(),
            batch_size=2, payment_failure_rate=0, cancellation_rate=0))
        db.commit()
    # Claim once, then mark it as actively running to model another in-flight delivery.
    from app.services.scheduled_transactions import queue_scheduled_transactions
    with Session(client.app.state.database_engine) as db:
        claimed = queue_scheduled_transactions(db)
        run = db.get(ScheduledTransactionRun, claimed["run_id"])
        run.status = "running"
        run.started_at = utcnow()
        db.commit()
    body = b"{}"
    signature = _qstash_signature(body, destination, current_key)
    response = client.post("/api/scheduler/transactions", content=body,
        headers={"Upstash-Signature": signature, "Content-Type": "application/json"})
    assert response.status_code == 503
