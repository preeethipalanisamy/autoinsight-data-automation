"""Repeatable, source-separated business reporting."""
from __future__ import annotations

import csv
from datetime import date, datetime, timedelta, timezone
from io import StringIO
from collections import defaultdict

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models import AnalyticsOrderFact, DataQualityIssue, PipelineRun

SUPPORTED_SOURCES = {"AUTOINSIGHT_HISTORICAL": "INR", "AUTOINSIGHT_SYNTHETIC": "INR", "OLIST_HISTORICAL": "BRL"}
EXCLUDED_STATUSES = {"cancelled", "canceled", "payment_failed"}


def build_business_report(db: Session, source_id: str, start_date: date, end_date: date) -> dict:
    if source_id not in SUPPORTED_SOURCES:
        raise ValueError("Unsupported source_id")
    if start_date > end_date:
        raise ValueError("start_date must be on or before end_date")

    start_dt = datetime.combine(start_date, datetime.min.time())
    end_exclusive = datetime.combine(end_date + timedelta(days=1), datetime.min.time())
    facts = db.scalars(select(AnalyticsOrderFact).where(
        AnalyticsOrderFact.source_id == source_id,
        AnalyticsOrderFact.order_timestamp >= start_dt,
        AnalyticsOrderFact.order_timestamp < end_exclusive
    ).order_by(AnalyticsOrderFact.order_timestamp, AnalyticsOrderFact.source_order_id)).all()

    eligible = [row for row in facts if row.order_status not in EXCLUDED_STATUSES]
    cancelled = sum(row.order_status in {"cancelled", "canceled"} for row in facts)
    failed = sum(row.order_status == "payment_failed" for row in facts)
    value = round(sum(float(row.order_value or 0) for row in eligible), 2)
    customer_count = len({row.customer_key for row in facts if row.customer_key})

    monthly = defaultdict(lambda: {"orders": 0, "eligible_item_order_value": 0.0})
    categories = defaultdict(lambda: {"orders": 0, "eligible_item_order_value": 0.0})
    for row in facts:
        month = row.order_timestamp.strftime("%Y-%m")
        monthly[month]["orders"] += 1
        if row.order_status in EXCLUDED_STATUSES:
            continue
        monthly[month]["eligible_item_order_value"] += float(row.order_value or 0)
        breakdown = row.category_breakdown or {}
        if breakdown:
            for category, amount in breakdown.items():
                categories[str(category)]["orders"] += 1
                categories[str(category)]["eligible_item_order_value"] += float(amount or 0)
        else:
            category = row.category_summary or "Unclassified"
            categories[category]["orders"] += 1
            categories[category]["eligible_item_order_value"] += float(row.order_value or 0)

    issue_count = int(db.scalar(select(func.count(DataQualityIssue.id)).where(
        DataQualityIssue.source_id == source_id,
        DataQualityIssue.created_at >= start_dt,
        DataQualityIssue.created_at < end_exclusive
    )) or 0)
    run_rows = db.execute(select(PipelineRun.status, func.count(PipelineRun.id))
        .where(PipelineRun.started_at >= start_dt, PipelineRun.started_at < end_exclusive)
        .group_by(PipelineRun.status)).all()
    run_counts = {str(status): int(count) for status, count in run_rows}

    category_rows = [{"category": name, "orders": vals["orders"],
                      "eligible_item_order_value": round(vals["eligible_item_order_value"], 2)}
                     for name, vals in sorted(categories.items(),
                        key=lambda item: item[1]["eligible_item_order_value"], reverse=True)[:10]]
    monthly_rows = [{"month": month, "orders": vals["orders"],
                     "eligible_item_order_value": round(vals["eligible_item_order_value"], 2)}
                    for month, vals in sorted(monthly.items())]

    cancellation_rate = round(cancelled / len(facts) * 100, 2) if facts else 0.0
    insights = []
    if not facts:
        insights.append("No analytical orders were found for this source and reporting period.")
    else:
        insights.append(f"{len(eligible)} of {len(facts)} orders are eligible under the current reporting status rules.")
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
            "orders": len(facts), "eligible_orders": len(eligible),
            "eligible_item_order_value": value,
            "average_order_value": round(value / len(eligible), 2) if eligible else 0.0,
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
