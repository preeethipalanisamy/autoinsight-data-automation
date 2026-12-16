import scripts.sync_qstash_schedule as sync_script


def _configure(monkeypatch, enabled):
    monkeypatch.setenv("QSTASH_TOKEN", "test-qstash-token")
    monkeypatch.setenv("AUTOINSIGHT_PUBLIC_URL", "https://autoinsight-demo.onrender.com")
    monkeypatch.setenv("ORDER_LIFECYCLE_DESTINATION_URL",
        "https://autoinsight-demo.onrender.com/api/scheduler/order-lifecycle")
    monkeypatch.setenv("ORDER_LIFECYCLE_ENABLED", "true" if enabled else "false")
    monkeypatch.setenv("ORDER_LIFECYCLE_MIN_ORDER_ID", "0")
    monkeypatch.setenv("CONTINUOUS_ORDERS_ENABLED", "true" if enabled else "false")
    monkeypatch.setenv("CONTINUOUS_ORDER_INTERVAL_MINUTES", "30")
    monkeypatch.setenv("SCHEDULER_TIMEZONE", "Asia/Kolkata")


def test_qstash_sync_creates_one_half_hour_marketplace_automation_schedule(monkeypatch):
    _configure(monkeypatch, enabled=True)
    captured = {}

    class FakeResponse:
        status_code = 200
        text = ""
        def json(self): return {"scheduleId": "autoinsight-marketplace-automation-30m"}

    def fake_post(url, headers, content, timeout):
        captured.update(url=url, headers=headers, content=content, timeout=timeout)
        return FakeResponse()

    monkeypatch.setattr(sync_script.httpx, "post", fake_post)
    monkeypatch.setattr(sync_script.httpx, "delete", lambda *args, **kwargs: type("R", (), {"status_code": 204, "text": ""})())
    assert sync_script.main() == 0
    assert captured["url"] == "https://qstash.upstash.io/v2/schedules/https://autoinsight-demo.onrender.com/api/scheduler/order-lifecycle"
    assert captured["headers"]["Upstash-Cron"] == "CRON_TZ=Asia/Kolkata */30 * * * *"
    assert captured["headers"]["Upstash-Retries"] == "1"
    assert captured["headers"]["Upstash-Schedule-Id"] == "autoinsight-marketplace-automation-30m"
    assert captured["headers"]["Upstash-Method"] == "POST"
    assert captured["content"] == b"{}"


def test_qstash_sync_removes_lifecycle_and_legacy_batch_schedules(monkeypatch):
    _configure(monkeypatch, enabled=False)
    removed = []

    class FakeResponse:
        status_code = 204
        text = ""

    def fake_delete(url, headers, timeout):
        removed.append(url)
        return FakeResponse()

    monkeypatch.setattr(sync_script.httpx, "delete", fake_delete)
    assert sync_script.main() == 0
    assert removed == [
        "https://qstash.upstash.io/v2/schedules/autoinsight-marketplace-automation-30m",
        "https://qstash.upstash.io/v2/schedules/autoinsight-synthetic-transactions",
        "https://qstash.upstash.io/v2/schedules/autoinsight-order-lifecycle-hourly",
    ]
