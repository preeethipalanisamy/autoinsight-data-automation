from datetime import datetime, date

from sqlalchemy.orm import Session

from app.models import AnalyticsOrderFact, DataQualityIssue, PipelineRun
from app.services.reporting import build_business_report, business_report_csv


def _fact(source, order_id, timestamp, status="paid", value=120, customer="C-1", category="Home"):
    return AnalyticsOrderFact(
        source_id=source, source_order_id=order_id, customer_key=customer,
        category_summary=category, category_breakdown={category: value},
        seller_summary="Seller", order_status=status, order_value=value,
        payment_status="paid", payment_value=value, item_count=1,
        order_timestamp=timestamp, source_updated_at=timestamp
    )


def test_report_filters_source_and_inclusive_date_range(client):
    engine = client.app.state.database_engine
    with Session(engine) as db:
        db.add_all([
            _fact("AUTOINSIGHT_SYNTHETIC", "A-1", datetime(2026, 11, 1), value=120),
            _fact("AUTOINSIGHT_SYNTHETIC", "A-2", datetime(2026, 11, 30), value=80, status="cancelled"),
            _fact("AUTOINSIGHT_SYNTHETIC", "A-3", datetime(2026, 12, 1), value=90),
            _fact("OLIST_HISTORICAL", "B-1", datetime(2026, 11, 15), value=50),
        ])
        db.add(DataQualityIssue(source_id="AUTOINSIGHT_SYNTHETIC", severity="warning",
                                rule_code="TEST", details="fixture",
                                created_at=datetime(2026, 11, 15)))
        db.add(PipelineRun(run_type="incremental", status="success",
                           started_at=datetime(2026, 11, 15), finished_at=datetime(2026, 11, 15)))
        db.commit()
        report = build_business_report(db, "AUTOINSIGHT_SYNTHETIC",
                                       date(2026, 11, 1), date(2026, 11, 30))
        assert report["source"]["currency_code"] == "INR"
        assert report["kpis"]["orders"] == 2
        assert report["kpis"]["eligible_orders"] == 1
        assert report["kpis"]["eligible_item_order_value"] == 120
        assert report["kpis"]["cancelled_orders"] == 1
        assert report["kpis"]["unique_customers"] == 1
        assert report["kpis"]["quality_issue_events"] == 1
        assert report["kpis"]["pipeline_runs_by_status"] == {"success": 1}
        assert len(report["top_categories"]) == 1
        csv_text = business_report_csv(report)
        assert "AUTOINSIGHT_SYNTHETIC" in csv_text
        assert "OLIST_HISTORICAL" not in csv_text


def test_report_rejects_invalid_source_and_date_order(client):
    engine = client.app.state.database_engine
    with Session(engine) as db:
        try:
            build_business_report(db, "UNKNOWN", date(2026, 1, 1), date(2026, 1, 2))
        except ValueError as exc:
            assert "Unsupported source_id" in str(exc)
        else:
            assert False, "Unknown source should be rejected"
        try:
            build_business_report(db, "AUTOINSIGHT_SYNTHETIC", date(2026, 2, 1), date(2026, 1, 1))
        except ValueError as exc:
            assert "on or before" in str(exc)
        else:
            assert False, "Invalid date range should be rejected"



def test_business_report_csv_neutralizes_spreadsheet_formulas(client):
    from app.services.reporting import business_report_csv
    report = {
        "source": {"source_id": "AUTOINSIGHT_SYNTHETIC", "currency_code": "INR"},
        "period": {"start_date": "2026-01-01", "end_date": "2026-01-31"},
        "kpis": {},
        "monthly_trend": [],
        "top_categories": [{"category": "=HYPERLINK(\"https://bad.example\")",
                            "eligible_item_order_value": 5}],
    }
    exported = business_report_csv(report)
    assert "'=HYPERLINK" in exported
