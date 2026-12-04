from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models import AnalyticsOrderFact
from app.services.analytics import overview, trends, category_performance


def _fact(source, order_id, customer, status, value, month, categories):
    return AnalyticsOrderFact(
        source_id=source,
        source_order_id=order_id,
        customer_key=customer,
        category_summary=", ".join(categories),
        category_breakdown=categories,
        seller_summary="Fixture seller",
        order_status=status,
        order_value=value,
        payment_status="unknown",
        payment_value=0,
        review_score=None,
        item_count=1,
        order_timestamp=datetime.fromisoformat(month).replace(tzinfo=timezone.utc),
        source_updated_at=datetime.fromisoformat(month).replace(tzinfo=timezone.utc),
        loaded_at=datetime.now(timezone.utc),
    )


def test_source_kpis_and_currency_metadata_reconcile():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as db:
            # Same customer key in two sources must remain two source-scoped identities.
            db.add_all([
                _fact("AUTOINSIGHT_SYNTHETIC", "S-1", "same-customer", "paid", 100.25,
                      "2026-11-02T10:00:00", {"Books": 60.00, "Home": 40.25}),
                _fact("AUTOINSIGHT_SYNTHETIC", "S-2", "cancelled-customer", "cancelled", 200,
                      "2026-11-03T10:00:00", {"Books": 200}),
                _fact("AUTOINSIGHT_SYNTHETIC", "S-3", "canceled-customer", "canceled", 50,
                      "2026-11-04T10:00:00", {"Home": 50}),
                _fact("AUTOINSIGHT_SYNTHETIC", "S-4", "failed-customer", "payment_failed", 80,
                      "2026-11-05T10:00:00", {"Books": 80}),
                _fact("AUTOINSIGHT_SYNTHETIC", "S-5", "same-customer", "delivered", 50.50,
                      "2026-11-06T10:00:00", {"Books": 50.50}),
                _fact("OLIST_HISTORICAL", "O-1", "same-customer", "delivered", 1000,
                      "2017-11-02T10:00:00", {"Health": 1000}),
                _fact("OLIST_HISTORICAL", "O-2", "other-customer", "cancelled", 500,
                      "2017-11-03T10:00:00", {"Health": 500}),
            ])
            db.commit()

            report = {row["source_id"]: row for row in overview(db)["sources"]}
            synthetic = report["AUTOINSIGHT_SYNTHETIC"]
            olist = report["OLIST_HISTORICAL"]

            assert synthetic["currency_code"] == "INR"
            assert synthetic["value_basis"] == "eligible_item_order_value"
            assert synthetic["order_count"] == 5
            assert synthetic["eligible_order_count"] == 2
            assert synthetic["order_value"] == 150.75
            assert synthetic["average_order_value"] == 75.38
            assert synthetic["unique_customers"] == 4
            assert synthetic["cancelled_orders"] == 2
            assert synthetic["cancellation_rate"] == 40.0

            assert olist["currency_code"] == "BRL"
            assert olist["order_count"] == 2
            assert olist["eligible_order_count"] == 1
            assert olist["order_value"] == 1000
            assert olist["unique_customers"] == 2
            assert olist["cancellation_rate"] == 50.0

            monthly = trends(db, "AUTOINSIGHT_SYNTHETIC")
            assert monthly["orders"] == [5]
            assert monthly["order_value"] == [150.75]

            categories = {row["category"]: row for row in category_performance(db, "AUTOINSIGHT_SYNTHETIC")}
            assert categories["Books"]["order_value"] == 110.5
            assert categories["Home"]["order_value"] == 40.25
            assert categories["Books"]["orders"] == 2
    finally:
        engine.dispose()


def test_empty_source_overview_still_exposes_currency_metadata():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as db:
            report = {row["source_id"]: row for row in overview(db)["sources"]}
            assert report["AUTOINSIGHT_SYNTHETIC"]["currency_code"] == "INR"
            assert report["OLIST_HISTORICAL"]["currency_code"] == "BRL"
            assert report["OLIST_HISTORICAL"]["value_basis"] == "eligible_item_order_value"
    finally:
        engine.dispose()


def test_reporting_assets_document_currency_and_eligibility_consistently():
    from pathlib import Path

    project_root = Path(__file__).resolve().parents[1]
    dax = (project_root / "dashboards/powerbi_measures.dax").read_text(encoding="utf-8")
    views = (project_root / "database/mysql_analytics_views.sql").read_text(encoding="utf-8")
    dashboard = (project_root / "app/static/dashboard.js").read_text(encoding="utf-8")

    for asset in (dax, views):
        assert "cancelled" in asset
        assert "canceled" in asset
        assert "payment_failed" in asset
        assert "eligible_item_order_value" in asset or "Eligible item order value" in asset
    assert '"OLIST_HISTORICAL", "BRL"' in dax
    assert '"AUTOINSIGHT_SYNTHETIC", "INR"' in dax
    assert "minimumFractionDigits:2,maximumFractionDigits:2" in dashboard


def test_admin_dashboard_includes_plain_language_analyst_briefing(client, admin_token):
    response = client.get('/api/admin/dashboard', headers={'Authorization': f'Bearer {admin_token}'})
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload['analyst_briefing']['headline']
    assert payload['analyst_briefing']['basis']['source_currency'] == 'INR'
    assert payload['analyst_briefing']['limitations']
    assert payload['data_profile']['scope'] == 'Operational marketplace tables'
    assert {'orders_without_line_items', 'orders_with_negative_total', 'products_without_inventory_record'} <= payload['data_profile'].keys()


def test_admin_dashboard_defaults_to_live_synthetic_source(client, admin_token):
    response = client.get('/api/admin/dashboard', headers={'Authorization': f'Bearer {admin_token}'})
    assert response.status_code == 200
    assert response.json()['trends']['source_id'] == 'AUTOINSIGHT_SYNTHETIC'
