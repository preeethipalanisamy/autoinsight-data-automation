from datetime import date


def test_manual_batch_creates_bounded_synthetic_records_for_selected_period(client, admin_token):
    response = client.post(
        "/api/admin/simulator/batch",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"count": 2, "period": "weekly", "period_start": "2026-11-18",
              "payment_failure_rate": 0.0, "cancellation_rate": 0.0, "seed": 7},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["requested"] == 2
    assert data["created"] == 2
    assert data["period"] == "weekly"
    assert data["period_start"] == "2026-11-16"
    assert data["period_end"] == "2026-11-22"
    assert data["source_id"] == "AUTOINSIGHT_SYNTHETIC"
    assert "no recurring generator runs" in data["note"]


def test_manual_batch_rejects_oversized_requests(client, admin_token):
    response = client.post(
        "/api/admin/simulator/batch",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"count": 251, "period": "daily"},
    )
    assert response.status_code == 422


def test_manual_batch_rejects_invalid_period(client, admin_token):
    response = client.post(
        "/api/admin/simulator/batch",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"count": 1, "period": "quarterly"},
    )
    assert response.status_code == 422
