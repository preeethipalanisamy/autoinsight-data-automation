from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ScheduledTransactionConfig
import scripts.sync_qstash_schedule as sync_script


def test_qstash_sync_creates_schedule_from_persisted_config(client, monkeypatch):
    engine = client.app.state.database_engine
    with Session(engine) as db:
        db.add(ScheduledTransactionConfig(id=1, enabled=True, frequency="weekly",
            timezone="Asia/Kolkata", run_at="08:15", weekday=2, batch_size=5,
            payment_failure_rate=0.03, cancellation_rate=0.02))
        db.commit()

    monkeypatch.setattr(sync_script, "initialize_database", lambda: None)
    monkeypatch.setattr(sync_script, "SessionLocal", lambda: Session(engine))
    monkeypatch.setenv("QSTASH_TOKEN", "test-qstash-token")
    monkeypatch.setenv("AUTOINSIGHT_PUBLIC_URL", "https://autoinsight-demo.onrender.com")
    captured = {}
    class FakeResponse:
        status_code = 200
        text = ""
        def json(self): return {"scheduleId": "autoinsight-synthetic-transactions"}
    def fake_post(url, headers, content, timeout):
        captured.update(url=url, headers=headers, content=content, timeout=timeout)
        return FakeResponse()
    monkeypatch.setattr(sync_script.httpx, "post", fake_post)

    assert sync_script.main() == 0
    assert captured["url"] == "https://qstash.upstash.io/v2/schedules/https://autoinsight-demo.onrender.com/api/scheduler/transactions"
    assert captured["headers"]["Upstash-Cron"] == "CRON_TZ=Asia/Kolkata 15 8 * * 3"
    assert captured["headers"]["Upstash-Retries"] == "3"
    assert captured["headers"]["Upstash-Method"] == "POST"
    assert captured["content"] == b"{}"
    with Session(engine) as db:
        config = db.get(ScheduledTransactionConfig, 1)
        assert config.qstash_schedule_id == "autoinsight-synthetic-transactions"
        assert config.qstash_synced_at is not None


def test_qstash_sync_removes_schedule_when_disabled(client, monkeypatch):
    engine = client.app.state.database_engine
    with Session(engine) as db:
        db.add(ScheduledTransactionConfig(id=1, enabled=False, qstash_schedule_id="autoinsight-synthetic-transactions"))
        db.commit()
    monkeypatch.setattr(sync_script, "initialize_database", lambda: None)
    monkeypatch.setattr(sync_script, "SessionLocal", lambda: Session(engine))
    monkeypatch.setenv("QSTASH_TOKEN", "test-qstash-token")
    monkeypatch.setenv("AUTOINSIGHT_PUBLIC_URL", "https://autoinsight-demo.onrender.com")
    captured = {}
    class FakeResponse:
        status_code = 204
        text = ""
    def fake_delete(url, headers, timeout):
        captured.update(url=url, headers=headers, timeout=timeout)
        return FakeResponse()
    monkeypatch.setattr(sync_script.httpx, "delete", fake_delete)

    assert sync_script.main() == 0
    assert captured["url"].endswith("/v2/schedules/autoinsight-synthetic-transactions")
    with Session(engine) as db:
        config = db.get(ScheduledTransactionConfig, 1)
        assert config.qstash_schedule_id is None
        assert config.qstash_synced_at is not None
