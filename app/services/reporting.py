"""Repeatable, source-separated business reporting."""
from __future__ import annotations

import csv
from datetime import date, datetime, timedelta, timezone
from io import StringIO
from sqlalchemy import select, func, case, cast, Float, true, and_
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

from app.models import AnalyticsOrderFact, DataQualityIssue, PipelineRun

SUPPORTED_SOURCES = {"AUTOINSIGHT_HISTORICAL": "INR", "AUTOINSIGHT_SYNTHETIC": "INR", "OLIST_HISTORICAL": "BRL"}
EXCLUDED_STATUSES = {"cancelled", "canceled", "payment_failed"}


def build_business_report(db: Session, source_id: str, start_date: date, end_date: date) -> dict:
    if source_id not in SUPPORTED_SOURCES:
        raise ValueError("Unsupported source_id")
    if start_date > end_date:
        raise ValueError("start_date must be on or before end_date")
    if (end_date - start_date).days > 365:
        raise ValueError("Report range cannot exceed 366 days")

    start_dt = datetime.combine(start_date, datetime.min.time())
    end_exclusive = datetime.combine(end_date + timedelta(days=1), datetime.min.time())
    date_scope = (
        AnalyticsOrderFact.source_id == source_id,
        AnalyticsOrderFact.order_timestamp >= start_dt,
        AnalyticsOrderFact.order_timestamp < end_exclusive
    )
    eligible = AnalyticsOrderFact.order_status.not_in(EXCLUDED_STATUSES)
    eligible_value = case((eligible, AnalyticsOrderFact.order_value), else_=0)
    kpi_row = db.execute(select(
        func.count(AnalyticsOrderFact.id),
        func.sum(case((eligible, 1), else_=0)),
        func.coalesce(func.sum(eligible_value), 0),
        func.count(func.distinct(AnalyticsOrderFact.customer_key)),
        func.sum(case((AnalyticsOrderFact.order_status.in_(("cancelled", "canceled")), 1), else_=0)),
        func.sum(case((AnalyticsOrderFact.order_status == "payment_failed", 1), else_=0)),
    ).where(*date_scope)).one()
    total_orders, eligible_orders, value, customer_count, cancelled, failed = (int(kpi_row[0] or 0),
        int(kpi_row[1] or 0), round(float(kpi_row[2] or 0), 2), int(kpi_row[3] or 0),
        int(kpi_row[4] or 0), int(kpi_row[5] or 0))

    month_expr = func.to_char(AnalyticsOrderFact.order_timestamp, "YYYY-MM")
    if db.bind and db.bind.dialect.name == "sqlite":
        month_expr = func.strftime("%Y-%m", AnalyticsOrderFact.order_timestamp)
    monthly_rows = [{"month": str(month), "orders": int(count or 0),
                     "eligible_item_order_value": round(float(month_value or 0), 2)}
                    for month, count, month_value in db.execute(select(
                        month_expr, func.count(AnalyticsOrderFact.id),
                        func.coalesce(func.sum(eligible_value), 0)
                    ).where(*date_scope).group_by(month_expr).order_by(month_expr)).all()]

    dialect = db.bind.dialect.name if db.bind is not None else ""
    if dialect in {"postgresql", "sqlite"}:
        breakdown = AnalyticsOrderFact.category_breakdown
        allocations = (func.jsonb_each_text(cast(breakdown, JSONB)).table_valued("key", "value").alias("report_categories")
                       if dialect == "postgresql" else
                       func.json_each(breakdown).table_valued("key", "value").alias("report_categories"))
        category_rows = [{"category": str(label), "orders": int(count or 0),
                          "eligible_item_order_value": round(float(amount or 0), 2)}
                         for label, count, amount in db.execute(select(
                             allocations.c.key, func.count(AnalyticsOrderFact.id),
                             func.coalesce(func.sum(cast(allocations.c.value, Float)), 0)
                         ).select_from(AnalyticsOrderFact).join(allocations, true()).where(
                             *date_scope, eligible
                         ).group_by(allocations.c.key).order_by(
                             func.sum(cast(allocations.c.value, Float)).desc()).limit(10)).all()]
        # Older facts may contain only a summary label rather than a JSON allocation map.
        fallback_rows = db.execute(select(
            func.coalesce(AnalyticsOrderFact.category_summary, "Unclassified"),
            func.count(AnalyticsOrderFact.id), func.coalesce(func.sum(AnalyticsOrderFact.order_value), 0),
        ).where(*date_scope, eligible, AnalyticsOrderFact.category_breakdown.is_(None))
         .group_by(AnalyticsOrderFact.category_summary).order_by(
             func.sum(AnalyticsOrderFact.order_value).desc()).limit(10)).all()
        by_category = {row["category"]: row for row in category_rows}
        for label, count, amount in fallback_rows:
            key = str(label or "Unclassified")
            current = by_category.get(key, {"category": key, "orders": 0, "eligible_item_order_value": 0.0})
            current["orders"] += int(count or 0)
            current["eligible_item_order_value"] = round(current["eligible_item_order_value"] + float(amount or 0), 2)
            by_category[key] = current
        category_rows = sorted(by_category.values(), key=lambda row: row["eligible_item_order_value"], reverse=True)[:10]
    else:
        category_rows = [{"category": str(label or "Unclassified"), "orders": int(count or 0),
                          "eligible_item_order_value": round(float(amount or 0), 2)}
                         for label, count, amount in db.execute(select(
                             func.coalesce(AnalyticsOrderFact.category_summary, "Unclassified"),
                             func.count(AnalyticsOrderFact.id), func.sum(eligible_value),
                         ).where(*date_scope).group_by(AnalyticsOrderFact.category_summary)
                          .order_by(func.sum(eligible_value).desc()).limit(10)).all()]

    issue_count = int(db.scalar(select(func.count(DataQualityIssue.id)).where(
        DataQualityIssue.source_id == source_id,
        DataQualityIssue.created_at >= start_dt,
        DataQualityIssue.created_at < end_exclusive
    )) or 0)
    run_type = {"AUTOINSIGHT_HISTORICAL": "synthetic_history_seed",
                "AUTOINSIGHT_SYNTHETIC": "incremental", "OLIST_HISTORICAL": "olist_historical"}[source_id]
    run_rows = db.execute(select(PipelineRun.status, func.count(PipelineRun.id))
        .where(PipelineRun.run_type == run_type,
               PipelineRun.started_at >= start_dt, PipelineRun.started_at < end_exclusive)
        .group_by(PipelineRun.status)).all()
    run_counts = {str(status): int(count) for status, count in run_rows}

    cancellation_rate = round(cancelled / total_orders * 100, 2) if total_orders else 0.0
    insights = []
    if not total_orders:
        insights.append("No analytical orders were found for this source and reporting period.")
    else:
        insights.append(f"{eligible_orders} of {total_orders} orders are eligible under the current reporting status rules.")
        if cancellation_rate >= 10:
            insights.append(f"Cancellation rate is {cancellation_rate:.2f}%; review cancellation drivers.")
        if category_rows and value > 0:
            share = category_rows[0]["eligible_item_order_value"] / value * 100
            if share >= 50:
                insights.append(f"{category_rows[0]['category']} contributes {share:.2f}% of eligible item order value; monitor category concentration.")
        if issue_count:
            insights.append(f"{issue_count} data-quality issue event(s) were recorded for this source during the period.")
    if not run_counts:
        insights.append("No pipeline runs were recorded during this reporting period.")

    return {
        "report_name": "AutoInsight Business Performance Report",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "period": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
        "source": {"source_id": source_id, "currency_code": SUPPORTED_SOURCES[source_id],
                   "data_classification": "synthetic simulation" if source_id == "AUTOINSIGHT_SYNTHETIC" else "historical dataset"},
        "definitions": {
            "eligible_item_order_value": "Sum of order-level item values excluding cancelled, canceled and payment_failed orders.",
            "orders": "Count of analytical order facts in the selected source and date range.",
            "unique_customers": "Distinct non-null customer keys among all orders in the period.",
            "quality_issues": "Recorded issue events, not distinct affected records."
        },
        "kpis": {
            "orders": total_orders, "eligible_orders": eligible_orders,
            "eligible_item_order_value": value,
            "average_order_value": round(value / eligible_orders, 2) if eligible_orders else 0.0,
            "unique_customers": customer_count, "cancelled_orders": cancelled,
            "payment_failed_orders": failed, "cancellation_rate_pct": cancellation_rate,
            "quality_issue_events": issue_count, "pipeline_runs_by_status": run_counts
        },
        "monthly_trend": monthly_rows,
        "top_categories": category_rows,
        "business_observations": insights,
        "limitations": [
            "Order value is an analytical item-order value, not accounting revenue or profit.",
            "The report is restricted to one source; INR synthetic data and BRL historical data are never combined.",
            "Observations are deterministic rules over the displayed metrics, not causal explanations or forecasts."
        ]
    }


def business_report_csv(report: dict) -> str:
    output = StringIO()
    writer = csv.writer(output)

    def safe_row(values):
        # Prevent spreadsheet formula execution from untrusted category labels.
        safe = []
        for value in values:
            if isinstance(value, str) and value[:1] in {"=", "+", "-", "@", "\\t", "\\r"}:
                value = "'" + value
            safe.append(value)
        writer.writerow(safe)
    meta = report["source"]
    period = report["period"]
    safe_row(["section", "metric", "value", "currency_code", "source_id", "period_start", "period_end"])
    for key, value in report["kpis"].items():
        if isinstance(value, dict):
            for status, count in value.items():
                safe_row(["pipeline_run", status, count, "", meta["source_id"], period["start_date"], period["end_date"]])
        else:
            safe_row(["kpi", key, value, meta["currency_code"] if "value" in key or "order_value" in key else "",
                      meta["source_id"], period["start_date"], period["end_date"]])
    for row in report["monthly_trend"]:
        safe_row(["monthly_trend", row["month"], row["orders"], "", meta["source_id"], period["start_date"], period["end_date"]])
        safe_row(["monthly_trend", row["month"] + "_eligible_item_order_value", row["eligible_item_order_value"],
                  meta["currency_code"], meta["source_id"], period["start_date"], period["end_date"]])
    for row in report["top_categories"]:
        safe_row(["category", row["category"], row["eligible_item_order_value"], meta["currency_code"],
                  meta["source_id"], period["start_date"], period["end_date"]])
    return output.getvalue()
