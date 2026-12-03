from fastapi import status


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_customer_order_lifecycle_and_tracking_end_to_end(client, customer_token, admin_token):
    products = client.get("/api/products").json()
    product = next(item for item in products if item["stock"] >= 1)

    placed = client.post(
        "/api/orders",
        headers=auth(customer_token),
        json={"items": [{"product_id": product["id"], "quantity": 1}]},
    )
    assert placed.status_code == status.HTTP_200_OK, placed.text
    order = placed.json()
    assert order["status"] == "paid"

    own_tracking = client.get(
        f"/api/orders/{order['id']}/tracking",
        headers=auth(customer_token),
    )
    assert own_tracking.status_code == status.HTTP_200_OK
    assert own_tracking.json()["history"][-1]["to_status"] == "paid"

    # Only an administrator can advance operational order state.
    forbidden = client.post(
        f"/api/admin/orders/{order['id']}/advance?next_status=processing",
        headers=auth(customer_token),
    )
    assert forbidden.status_code == status.HTTP_403_FORBIDDEN

    advanced = client.post(
        f"/api/admin/orders/{order['id']}/advance?next_status=processing",
        headers=auth(admin_token),
    )
    assert advanced.status_code == status.HTTP_200_OK, advanced.text
    assert advanced.json()["status"] == "processing"

    refreshed_tracking = client.get(
        f"/api/orders/{order['id']}/tracking",
        headers=auth(customer_token),
    )
    assert refreshed_tracking.status_code == status.HTTP_200_OK
    assert [row["to_status"] for row in refreshed_tracking.json()["history"]][-1] == "processing"


def test_customer_cannot_read_another_customers_order_tracking(client, customer_token):
    product = client.get("/api/products").json()[0]
    placed = client.post(
        "/api/orders",
        headers=auth(customer_token),
        json={"items": [{"product_id": product["id"], "quantity": 1}]},
    )
    assert placed.status_code == status.HTTP_200_OK

    second_user = client.post(
        "/api/auth/register",
        json={
            "full_name": "Second Test Buyer",
            "email": "second.tracking@example.com",
            "password": "A-Second-Strong-Password-2026",
        },
    )
    assert second_user.status_code == status.HTTP_200_OK
    response = client.get(
        f"/api/orders/{placed.json()['id']}/tracking",
        headers=auth(second_user.json()["access_token"]),
    )
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_public_analytics_source_validation_and_pipeline_run_limit(client, admin_token):
    assert client.get("/api/analytics/overview").status_code == status.HTTP_200_OK
    assert client.get("/api/analytics/trends?source_id=UNKNOWN").status_code == 422
    assert client.get("/api/analytics/categories?source_id=UNKNOWN").status_code == 422
    assert client.get("/api/pipeline/runs?limit=0", headers=auth(admin_token)).status_code == 422
    assert client.get("/api/pipeline/runs?limit=101", headers=auth(admin_token)).status_code == 422
    assert client.get("/api/pipeline/runs?limit=10").status_code == status.HTTP_401_UNAUTHORIZED
    assert client.get("/api/pipeline/runs?limit=10", headers=auth(admin_token)).status_code == status.HTTP_200_OK



def test_data_quality_and_lineage_summary_is_admin_only(client, admin_token, customer_token):
    from datetime import datetime
    from app.models import AnalyticsOrderFact, DataQualityIssue, RawSourceRecord

    engine = client.app.state.database_engine
    with __import__("sqlalchemy").orm.Session(engine) as db:
        db.add(DataQualityIssue(source_id="AUTOINSIGHT_SYNTHETIC", severity="warning",
                                rule_code="TEST_WARNING", details="Test-only quality issue.",
                                record_key="TEST-ORDER"))
        db.add(RawSourceRecord(source_id="AUTOINSIGHT_SYNTHETIC", entity_name="orders",
                               source_key="TEST-ORDER", payload={"order_code": "TEST-ORDER"}))
        db.add(AnalyticsOrderFact(source_id="AUTOINSIGHT_SYNTHETIC",
                                  source_order_id="TEST-ORDER", customer_key="C-1",
                                  category_summary="Test", category_breakdown={},
                                  seller_summary="1 seller", order_status="paid",
                                  order_value=10, payment_status="paid", payment_value=10,
                                  item_count=1, order_timestamp=datetime(2026, 1, 1),
                                  source_updated_at=datetime(2026, 1, 1)))
        db.commit()

    assert client.get("/api/admin/operations").status_code == 401
    assert client.get("/api/admin/operations", headers=auth(customer_token)).status_code == 403

    response = client.get("/api/admin/operations", headers=auth(admin_token))
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["quality_summary"]["total_issues"] == 1
    assert payload["quality_summary"]["by_severity"]["warning"] == 1
    assert payload["quality_summary"]["by_rule"][0]["rule_code"] == "TEST_WARNING"
    synthetic = next(row for row in payload["lineage_reconciliation"]
                     if row["source_id"] == "AUTOINSIGHT_SYNTHETIC")
    assert synthetic["raw_order_snapshots"] == 1
    assert synthetic["analytics_facts"] == 1
    assert synthetic["facts_without_raw_snapshot"] == 0
    assert synthetic["coverage_percent"] == 100.0



def test_business_report_endpoints_require_admin_and_return_json_csv(client, admin_token, customer_token):
    params = "?source_id=AUTOINSIGHT_SYNTHETIC&start_date=2026-11-01&end_date=2026-11-30"
    assert client.get("/api/admin/reports/business" + params).status_code == 401
    assert client.get("/api/admin/reports/business" + params,
                      headers=auth(customer_token)).status_code == 403

    report = client.get("/api/admin/reports/business" + params, headers=auth(admin_token))
    assert report.status_code == 200, report.text
    payload = report.json()
    assert payload["source"]["currency_code"] == "INR"
    assert payload["period"] == {"start_date": "2026-11-01", "end_date": "2026-11-30"}
    assert payload["kpis"]["orders"] == 0

    csv_response = client.get("/api/admin/reports/business.csv" + params,
                              headers=auth(admin_token))
    assert csv_response.status_code == 200, csv_response.text
    assert "text/csv" in csv_response.headers["content-type"]
    assert "AUTOINSIGHT_SYNTHETIC" in csv_response.text
    assert "Content-Disposition" in csv_response.headers


def test_business_report_endpoint_rejects_unknown_source_and_reversed_dates(client, admin_token):
    headers = auth(admin_token)
    unknown = client.get("/api/admin/reports/business?source_id=UNKNOWN",
                         headers=headers)
    assert unknown.status_code == 422
    reversed_dates = client.get(
        "/api/admin/reports/business?source_id=AUTOINSIGHT_SYNTHETIC&start_date=2026-12-02&end_date=2026-12-01",
        headers=headers)
    assert reversed_dates.status_code == 422
