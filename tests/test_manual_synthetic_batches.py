def test_manual_batch_creates_live_dated_orders_and_processes_analytics(client, admin_token):
    response = client.post(
        "/api/admin/simulator/batch",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"count": 25, "payment_failure_rate": 0.0, "cancellation_rate": 0.0,
              "quality_scenario_rate": 0.1, "seed": 7},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["requested"] == data["created"] == 25
    assert data["source_id"] == "AUTOINSIGHT_SYNTHETIC"
    assert data["pipeline"]["status"] == "success"
    assert data["pipeline"]["records_loaded"] == 25
    assert data["quality_scenarios"] > 0
    dashboard = client.get("/api/analytics/dashboard").json()
    assert dashboard["sources"][0]["order_count"] == 25
    assert dashboard["workflow"]["recorded_quality_issue_events"] == data["quality_scenarios"]


def test_manual_batch_enforces_slider_range_on_the_server(client, admin_token):
    for count in (24, 101):
        response = client.post("/api/admin/simulator/batch",
            headers={"Authorization": f"Bearer {admin_token}"}, json={"count": count})
        assert response.status_code == 422


def test_batch_endpoint_is_admin_only(client, customer_token):
    response = client.post("/api/admin/simulator/batch",
        headers={"Authorization": f"Bearer {customer_token}"}, json={"count": 25})
    assert response.status_code == 403
