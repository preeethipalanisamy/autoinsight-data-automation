from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_public_data_to_decisions_shows_end_to_end_workflow():
    markup = (ROOT / "app/static/public-dashboard.html").read_text(encoding="utf-8")
    script = (ROOT / "app/static/public-dashboard.js").read_text(encoding="utf-8")
    for action in ("At a glance", "Data workflow", "Reports & findings", "Collect & stage", "Clean & prepare", "Validate & trace"):
        assert action in markup
    assert 'id="workflow-raw-metric"' in markup
    assert 'id="workflow-coverage-metric"' in markup
    assert "drawWorkflow(payload, stats, currency)" in script
    assert "api/analytics/reports/business" in script
    assert "/api/admin/" not in script
    assert "OLIST_HISTORICAL" not in markup
    assert "start.getDate() - 365" in script


def test_public_analytics_removes_olist_archive_source(client):
    assert client.get("/api/analytics/dashboard?source_id=OLIST_HISTORICAL").status_code == 422
    assert client.get("/api/analytics/reports/business?source_id=OLIST_HISTORICAL").status_code == 422


def test_historical_report_default_range_includes_year_old_synthetic_history(client):
    from datetime import date, datetime, timedelta
    from sqlalchemy.orm import Session
    from app.models import AnalyticsOrderFact
    timestamp = datetime.combine(date.today() - timedelta(days=200), datetime.min.time())
    with Session(client.app.state.database_engine) as db:
        db.add(AnalyticsOrderFact(source_id="AUTOINSIGHT_HISTORICAL", source_order_id="HISTORY-200D",
            customer_key="HIST-CUSTOMER", category_summary="Books", category_breakdown={"Books": 400},
            seller_summary="Synthetic seller", order_status="paid", order_value=400,
            payment_status="success", payment_value=400, item_count=1,
            order_timestamp=timestamp, source_updated_at=timestamp))
        db.commit()
    response = client.get("/api/analytics/reports/business?source_id=AUTOINSIGHT_HISTORICAL")
    assert response.status_code == 200, response.text
    assert response.json()["kpis"]["orders"] == 1


def test_admin_can_set_seller_and_product_fulfillment_profiles(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    product = client.get("/api/admin/products", headers=headers).json()[0]
    seller = client.get("/api/admin/sellers", headers=headers).json()[0]
    product_response = client.patch(f"/api/admin/products/{product['id']}", headers=headers,
                                    json={"fulfillment_profile": "fragile"})
    seller_response = client.patch(f"/api/admin/sellers/{seller['id']}", headers=headers,
                                   json={"fulfillment_profile": "economy"})
    assert product_response.status_code == 200, product_response.text
    assert seller_response.status_code == 200, seller_response.text
    assert client.get("/api/admin/products", headers=headers).json()[0]["fulfillment_profile"] == "fragile"
    assert client.get("/api/admin/sellers", headers=headers).json()[0]["fulfillment_profile"] == "economy"


def test_admin_is_operational_only_and_uses_bounded_compact_requests():
    markup = (ROOT / "app/static/dashboard.html").read_text(encoding="utf-8")
    script = (ROOT / "app/static/dashboard.js").read_text(encoding="utf-8")
    pipeline = (ROOT / "app/services/pipeline.py").read_text(encoding="utf-8")
    main = (ROOT / "app/main.py").read_text(encoding="utf-8")
    assert ".limit(100)" in pipeline
    assert "last_cursor" in pipeline
    assert "/api/admin/marketplace/summary" in script
    assert "id=\"run-pipeline-button\"" in markup
    assert "id=\"generate-batch-button\"" in markup
    assert "data-admin-tab=\"orders\"" in markup
    assert "data-admin-tab=\"sellers\"" in markup
    assert "data-admin-tab=\"customers\"" in markup
    assert "analytics-workspace" not in markup
    assert "Data Intelligence Studio" not in markup
    assert "drawStudio" not in script
    assert "setInterval(" not in script
    assert "def admin_marketplace_summary" in main


def test_public_report_uses_sql_aggregates_and_bounded_date_range(client):
    report = client.get("/api/analytics/reports/business?source_id=AUTOINSIGHT_SYNTHETIC&start_date=2026-11-01&end_date=2026-11-30")
    assert report.status_code == 200, report.text
    assert report.json()["kpis"]["orders"] == 0
    csv_response = client.get("/api/analytics/reports/business.csv?source_id=AUTOINSIGHT_SYNTHETIC&start_date=2026-11-01&end_date=2026-11-30")
    assert csv_response.status_code == 200
    assert "AUTOINSIGHT_SYNTHETIC" in csv_response.text
    too_wide = client.get("/api/analytics/reports/business?source_id=AUTOINSIGHT_SYNTHETIC&start_date=2024-01-01&end_date=2026-12-31")
    assert too_wide.status_code == 422


def test_public_dashboard_workflow_is_aggregate_only(client, admin_token):
    payload = client.get("/api/analytics/dashboard?source_id=AUTOINSIGHT_HISTORICAL").json()
    flow = payload["workflow"]
    assert flow["source_id"] == "AUTOINSIGHT_HISTORICAL"
    assert {"raw_order_snapshots", "analytics_facts", "snapshot_coverage_pct", "recorded_quality_issue_events", "latest_run"} <= flow.keys()
    assert "quality_issues" not in flow
    assert "record_key" not in str(flow)
    assert client.get("/api/admin/marketplace/summary").status_code == 401
    summary = client.get("/api/admin/marketplace/summary", headers={"Authorization": f"Bearer {admin_token}"})
    assert summary.status_code == 200
    assert {"orders", "open_orders", "active_sellers", "active_customers", "active_products", "low_stock_products"} <= summary.json().keys()
