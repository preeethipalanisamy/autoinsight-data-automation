from __future__ import annotations
from collections import defaultdict
from sqlalchemy import select, func, and_, case, cast, Float, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from app.models import (AnalyticsOrderFact, DataQualityIssue, Inventory, Order,
                        PipelineRun, Product, RawSourceRecord)
from app.services.monitoring import evaluate_monitoring_alerts


def overview(db: Session) -> dict:
    result = []
    excluded = ("cancelled", "canceled", "payment_failed")
    for source in ("AUTOINSIGHT_HISTORICAL", "AUTOINSIGHT_SYNTHETIC", "OLIST_HISTORICAL"):
        row = db.execute(select(
            func.count(AnalyticsOrderFact.id),
            func.sum(case((AnalyticsOrderFact.order_status.not_in(excluded), 1), else_=0)),
            func.coalesce(func.sum(case((AnalyticsOrderFact.order_status.not_in(excluded), AnalyticsOrderFact.order_value), else_=0)), 0),
            func.count(func.distinct(AnalyticsOrderFact.customer_key)),
            func.sum(case((AnalyticsOrderFact.order_status.in_(("cancelled", "canceled")), 1), else_=0)),
        ).where(AnalyticsOrderFact.source_id == source)).one()
        count, eligible, value, customers, cancelled = (int(row[0] or 0), int(row[1] or 0), float(row[2] or 0), int(row[3] or 0), int(row[4] or 0))
        result.append({"source_id": source, "currency_code": "BRL" if source == "OLIST_HISTORICAL" else "INR",
            "value_basis": "eligible_item_order_value", "order_count": count, "eligible_order_count": eligible,
            "order_value": round(value, 2), "average_order_value": round(value / eligible, 2) if eligible else 0,
            "unique_customers": customers, "cancelled_orders": cancelled,
            "cancellation_rate": round(cancelled / count * 100, 2) if count else 0})
    operational_orders = int(db.scalar(select(func.count(Order.id))) or 0)
    active_skus = int(db.scalar(select(func.count(Inventory.id))) or 0)
    low_stock = int(db.scalar(select(func.count(Inventory.id)).where(Inventory.quantity_available <= Inventory.reorder_level)) or 0)
    latest = db.scalar(select(PipelineRun).where(PipelineRun.status == "success").order_by(PipelineRun.finished_at.desc()).limit(1))
    return {"sources": result, "operational_order_count": operational_orders, "active_sku_count": active_skus,
        "low_stock_sku_count": low_stock, "last_successful_refresh": latest.finished_at.isoformat() if latest and latest.finished_at else None,
        "data_note": "AutoInsight historical records are synthetic simulations; marketplace records are live simulated activity. Olist is retained only as a legacy archive and is not part of the active V17 workflow."}


def trends(db: Session, source_id: str = "AUTOINSIGHT_SYNTHETIC") -> dict:
    month = func.to_char(AnalyticsOrderFact.order_timestamp, "YYYY-MM")
    # PostgreSQL uses date formatting in SQL; SQLite test databases use strftime.
    if db.bind and db.bind.dialect.name == "sqlite":
        month = func.strftime("%Y-%m", AnalyticsOrderFact.order_timestamp)
    rows = db.execute(select(month.label("month"), func.count(AnalyticsOrderFact.id),
        func.coalesce(func.sum(case((AnalyticsOrderFact.order_status.not_in(("cancelled", "canceled", "payment_failed")), AnalyticsOrderFact.order_value), else_=0)), 0))
        .where(AnalyticsOrderFact.source_id == source_id).group_by(month).order_by(month)).all()
    return {"source_id": source_id, "labels": [str(r[0]) for r in rows],
        "orders": [int(r[1] or 0) for r in rows], "order_value": [round(float(r[2] or 0), 2) for r in rows]}


def category_performance(db: Session, source_id: str = "AUTOINSIGHT_SYNTHETIC") -> list[dict]:
    """Aggregate category allocations inside PostgreSQL instead of transferring every fact row."""
    eligible = (AnalyticsOrderFact.source_id == source_id,
                AnalyticsOrderFact.order_status.not_in(("cancelled", "canceled", "payment_failed")))
    dialect = db.bind.dialect.name if db.bind is not None else ""
    if dialect == "postgresql":
        allocations = func.jsonb_each_text(cast(AnalyticsOrderFact.category_breakdown, JSONB)).table_valued(
            "key", "value").alias("category_allocations")
    elif dialect == "sqlite":
        allocations = func.json_each(AnalyticsOrderFact.category_breakdown).table_valued(
            "key", "value").alias("category_allocations")
    else:
        allocations = None

    if allocations is not None:
        rows = db.execute(select(
            allocations.c.key,
            func.count(AnalyticsOrderFact.id),
            func.coalesce(func.sum(cast(allocations.c.value, Float)), 0),
        ).select_from(AnalyticsOrderFact).join(allocations, true()).where(*eligible)
         .group_by(allocations.c.key).order_by(func.sum(cast(allocations.c.value, Float)).desc()).limit(12)).all()
        result = [{"category": str(row[0]), "orders": int(row[1] or 0),
                   "order_value": round(float(row[2] or 0), 2)} for row in rows]
        # Legacy facts without a category allocation remain visible under their summary label.
        fallback = db.execute(select(
            func.coalesce(AnalyticsOrderFact.category_summary, "Unclassified"),
            func.count(AnalyticsOrderFact.id),
            func.coalesce(func.sum(AnalyticsOrderFact.order_value), 0),
        ).where(*eligible, AnalyticsOrderFact.category_breakdown.is_(None))
         .group_by(AnalyticsOrderFact.category_summary)).all()
        result.extend({"category": str(row[0]), "orders": int(row[1] or 0),
                       "order_value": round(float(row[2] or 0), 2)} for row in fallback)
        result.sort(key=lambda item: item["order_value"], reverse=True)
        return result[:12]

    # Portable fallback for unsupported SQL dialects; stream only the required columns.
    totals: dict[str, dict] = defaultdict(lambda: {"orders": 0, "order_value": 0.0})
    query = select(AnalyticsOrderFact.category_breakdown, AnalyticsOrderFact.category_summary,
                   AnalyticsOrderFact.order_value).where(*eligible)
    for breakdown, summary, value in db.execute(query.execution_options(yield_per=500)):
        if breakdown:
            for category, amount in breakdown.items():
                totals[category]["orders"] += 1
                totals[category]["order_value"] += float(amount or 0)
        else:
            name = summary or "Unclassified"
            totals[name]["orders"] += 1
            totals[name]["order_value"] += float(value or 0)
    return [{"category": name, "orders": v["orders"], "order_value": round(v["order_value"], 2)}
            for name, v in sorted(totals.items(), key=lambda x: x[1]["order_value"], reverse=True)[:12]]

def operations(db: Session) -> dict:
    issues = db.scalars(select(DataQualityIssue).order_by(DataQualityIssue.created_at.desc()).limit(20)).all()
    runs = db.scalars(select(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(12)).all()
    inventory = db.scalars(select(Inventory).order_by(Inventory.quantity_available).limit(15)).all()
    low_stock_ids = [x.product_id for x in inventory if x.quantity_available <= x.reorder_level]
    product_lookup = dict(db.execute(select(Product.id, Product.name).where(Product.id.in_(low_stock_ids))).all()) if low_stock_ids else {}

    # Aggregate across the full issue history, not just the 20 displayed incidents.
    severity_rows = db.execute(
        select(DataQualityIssue.severity, func.count(DataQualityIssue.id))
        .group_by(DataQualityIssue.severity)
    ).all()
    rule_rows = db.execute(
        select(DataQualityIssue.source_id, DataQualityIssue.rule_code,
               DataQualityIssue.severity, func.count(DataQualityIssue.id))
        .group_by(DataQualityIssue.source_id, DataQualityIssue.rule_code,
                  DataQualityIssue.severity)
        .order_by(func.count(DataQualityIssue.id).desc())
    ).all()
    source_rows = db.execute(
        select(DataQualityIssue.source_id, func.count(DataQualityIssue.id))
        .group_by(DataQualityIssue.source_id)
    ).all()
    raw_counts = dict(db.execute(
        select(RawSourceRecord.source_id, func.count(RawSourceRecord.id))
        .where(RawSourceRecord.entity_name == "orders")
        .group_by(RawSourceRecord.source_id)
    ).all())
    fact_counts = dict(db.execute(
        select(AnalyticsOrderFact.source_id, func.count(AnalyticsOrderFact.id))
        .group_by(AnalyticsOrderFact.source_id)
    ).all())
    fact_without_raw = dict(db.execute(
        select(AnalyticsOrderFact.source_id, func.count(AnalyticsOrderFact.id))
        .outerjoin(RawSourceRecord, and_(
            RawSourceRecord.source_id == AnalyticsOrderFact.source_id,
            RawSourceRecord.entity_name == "orders",
            RawSourceRecord.source_key == AnalyticsOrderFact.source_order_id))
        .where(RawSourceRecord.id.is_(None))
        .group_by(AnalyticsOrderFact.source_id)
    ).all())
    raw_without_fact = dict(db.execute(
        select(RawSourceRecord.source_id, func.count(RawSourceRecord.id))
        .outerjoin(AnalyticsOrderFact, and_(
            AnalyticsOrderFact.source_id == RawSourceRecord.source_id,
            AnalyticsOrderFact.source_order_id == RawSourceRecord.source_key))
        .where(RawSourceRecord.entity_name == "orders", AnalyticsOrderFact.id.is_(None))
        .group_by(RawSourceRecord.source_id)
    ).all())
    lineage = []
    for source_id in sorted(set(raw_counts) | set(fact_counts) | set(fact_without_raw) | set(raw_without_fact)):
        raw_count = int(raw_counts.get(source_id, 0))
        fact_count = int(fact_counts.get(source_id, 0))
        lineage.append({
            "source_id": source_id,
            "raw_order_snapshots": raw_count,
            "analytics_facts": fact_count,
            "facts_without_raw_snapshot": int(fact_without_raw.get(source_id, 0)),
            "raw_snapshots_without_fact": int(raw_without_fact.get(source_id, 0)),
            "coverage_percent": round((fact_count - int(fact_without_raw.get(source_id, 0))) / fact_count * 100, 2) if fact_count else None,
            "provenance_scope": "Selected order-level snapshot; not full source-row or field-level lineage."
        })

    return {"monitoring": evaluate_monitoring_alerts(db),
            "quality_summary": {
                "total_issues": sum(int(count) for _, count in severity_rows),
                "by_severity": {str(severity): int(count) for severity, count in severity_rows},
                "by_source": {str(source): int(count) for source, count in source_rows},
                "by_rule": [{"source_id": source, "rule_code": rule,
                             "severity": severity, "count": int(count)}
                            for source, rule, severity, count in rule_rows[:25]],
                "displayed_recent_issue_count": len(issues),
            },
            "lineage_reconciliation": lineage,
            "pipeline_runs": [
                {"id": r.id, "run_type": r.run_type, "status": r.status,
                 "records_read": r.records_read, "records_loaded": r.records_loaded,
                 "records_updated": r.records_updated, "records_rejected": r.records_rejected, "duplicates_skipped": r.duplicates_skipped,
                 "duration_seconds": r.duration_seconds, "started_at": r.started_at.isoformat(),
                 "finished_at": r.finished_at.isoformat() if r.finished_at else None,
                 "message": r.message} for r in runs],
            "quality_issues": [{"severity": x.severity, "rule_code": x.rule_code,
                                "details": x.details, "record_key": x.record_key,
                                "created_at": x.created_at.isoformat()} for x in issues],
            "low_stock": [{"product_id": x.product_id,
                           "product_name": product_lookup[x.product_id] if x.product_id in product_lookup else "Unknown",
                           "quantity_available": x.quantity_available, "reorder_level": x.reorder_level}
                          for x in inventory if x.quantity_available <= x.reorder_level]}
