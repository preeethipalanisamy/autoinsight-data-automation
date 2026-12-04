from types import SimpleNamespace


def test_signed_hourly_callback_runs_lifecycle_and_incremental_pipeline(client, monkeypatch):
    import app.main as main_module

    monkeypatch.setattr(main_module, "settings", SimpleNamespace(
        order_lifecycle_enabled=True,
        order_lifecycle_destination_url="https://autoinsight.example/api/scheduler/order-lifecycle",
        order_lifecycle_min_order_id=0,
        qstash_current_signing_key="current",
        qstash_next_signing_key="next",
    ))
    monkeypatch.setattr(main_module, "verify_qstash_signature", lambda *args: True)

    response = client.post("/api/scheduler/order-lifecycle", content=b"{}",
        headers={"Upstash-Signature": "verified-by-test"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["lifecycle"]["status"] == "success"
    assert payload["pipeline"]["status"] == "success"
    assert payload["pipeline"]["records_read"] == 0
