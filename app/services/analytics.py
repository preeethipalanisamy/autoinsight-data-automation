from __future__ import annotations
from collections import defaultdict
from datetime import datetime
from sqlalchemy import select, func, and_
from sqlalchemy.orm import Session
from app.models import (AnalyticsOrderFact, DataQualityIssue, Inventory, Order,
                        PipelineRun, Product, RawSourceRecord)
from app.services.monitoring import evaluate_monitoring_alerts


def _facts(db: Session, source_id: str | None = None):
    query = select(AnalyticsOrderFact)
    if source_id:
        query = query.where(AnalyticsOrderFact.source_id == source_id)
    return db.scalars(query).all()


def overview(db: Session) -> dict:
    result = []
    for source in ("AUTOINSIGHT_SYNTHETIC", "OLIST_HISTORICAL"):
        rows = _facts(db, source)
        if not rows:
            result.append({"source_id": source,
                           "currency_code": "BRL" if source == "OLIST_HISTORICAL" else "INR",
                           "value_basis": "eligible_item_order_value",
                           "order_count": 0, "eligible_order_count": 0,
                           "order_value": 0, "average_order_value": 0, "unique_customers": 0,
                           "cancelled_orders": 0, "cancellation_rate": 0})
            continue
        count = len(rows)
        eligible = [r for r in rows if r.order_status not in {"cancelled", "canceled", "payment_failed"}]
        value = sum(float(r.order_value or 0) for r in eligible)
        customers = {r.customer_key for r in rows if r.customer_key}
        cancelled = sum(1 for r in rows if r.order_status in {"cancelled", "canceled"})
        result.append({"source_id": source,
                       "currency_code": "BRL" if source == "OLIST_HISTORICAL" else "INR",
                       "value_basis": "eligible_item_order_value",
                       "order_count": count, "eligible_order_count": len(eligible),
                       "order_value": round(value, 2),
                       "average_order_value": round(value / len(eligible), 2) if eligible else 0,
                       "unique_customers": len(customers), "cancelled_orders": cancelled,
                       "cancellation_rate": round(cancelled / count * 100, 2) if count else 0})
    operational_orders = db.scalar(select(func.count(Order.id))) or 0
    stock_rows = db.scalars(select(Inventory)).all()
    low_stock = sum(1 for x in stock_rows if x.quantity_available <= x.reorder_level)
    latest = db.scalar(select(PipelineRun).where(PipelineRun.status == "success").order_by(PipelineRun.finished_at.desc()).limit(1))
    return {"sources": result, "operational_order_count": operational_orders,
            "active_sku_count": len(stock_rows), "low_stock_sku_count": low_stock,
            "last_successful_refresh": latest.finished_at.isoformat() if latest and latest.finished_at else None,
            "data_note": "Olist is historical (2016–2018); AutoInsight Market records are synthetic simulations."}


def trends(db: Session, source_id: str = "AUTOINSIGHT_SYNTHETIC") -> dict:
    rows = _facts(db, source_id)
    buckets: dict[str, dict] = defaultdict(lambda: {"orders": 0, "order_value": 0.0})
    for row in rows:
        if row.order_timestamp:
            key = row.order_timestamp.strftime("%Y-%m")
            buckets[key]["orders"] += 1
            if row.order_status not in {"cancelled", "canceled", "payment_failed"}:
                buckets[key]["order_value"] += float(row.order_value or 0)
    ordered = sorted(buckets.items())
    return {"source_id": source_id, "labels": [x[0] for x in ordered],
            "orders": [x[1]["orders"] for x in ordered],
            "order_value": [round(x[1]["order_value"], 2) for x in ordered]}


def category_performance(db: Session, source_id: str = "AUTOINSIGHT_SYNTHETIC") -> list[dict]:
    totals: dict[str, dict] = defaultdict(lambda: {"orders": 0, "order_value": 0.0})
    for row in _facts(db, source_id):
        if row.order_status in {"cancelled", "canceled", "payment_failed"}:
            continue
        breakdown = row.category_breakdown or {}
        if breakdown:
            for category, amount in breakdown.items():
                totals[category]["orders"] += 1
                totals[category]["order_value"] += float(amount or 0)
        else:
            totals[row.category_summary or "Unclassified"]["orders"] += 1
            totals[row.category_summary or "Unclassified"]["order_value"] += float(row.order_value or 0)
    return [{"category": name, "orders": v["orders"], "order_value": round(v["order_value"], 2)}
            for name, v in sorted(totals.items(), key=lambda x: x[1]["order_value"], reverse=True)[:12]]


def operations(db: Session) -> dict:
    issues = db.scalars(select(DataQualityIssue).order_by(DataQualityIssue.created_at.desc()).limit(20)).all()
    runs = db.scalars(select(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(12)).all()
    inventory = db.scalars(select(Inventory).order_by(Inventory.quantity_available).limit(15)).all()
    product_lookup = {p.id: p for p in db.scalars(select(Product)).all()}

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
                           "product_name": product_lookup[x.product_id].name if x.product_id in product_lookup else "Unknown",
                           "quantity_available": x.quantity_available, "reorder_level": x.reorder_level}
                          for x in inventory if x.quantity_available <= x.reorder_level]}
