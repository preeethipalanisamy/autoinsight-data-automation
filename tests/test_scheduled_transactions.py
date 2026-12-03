from fastapi.testclient import TestClient


def test_legacy_qstash_transaction_endpoint_is_retired(client):
    response = client.post("/api/scheduler/transactions", content=b"{}")
    assert response.status_code == 410


def test_continuous_simulator_endpoint_is_retired(client, admin_token):
    response = client.post("/api/admin/simulator/start", headers={"Authorization": f"Bearer {admin_token}"}, json={"interval_seconds": 10, "orders_per_tick": 1})
    assert response.status_code == 410
