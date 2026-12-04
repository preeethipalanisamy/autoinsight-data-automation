from __future__ import annotations

import json
import time
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from sqlalchemy import select, func, and_, or_, exists
from sqlalchemy.orm import Session, selectinload, joinedload
from app.core.config import ROOT_DIR
from app.models import (AnalyticsOrderFact, DataQualityIssue, Order, PipelineRun,
                        RawSourceRecord, Watermark, Product, OrderItem, utcnow)

SYNTHETIC_SOURCE = "AUTOINSIGHT_SYNTHETIC"
OLIST_SOURCE = "OLIST_HISTORICAL"


def _category_summary(order: Order) -> str:
    labels = sorted({item.product.category.name for item in order.items if item.product and item.product.category})
    return ", ".join(labels) if labels else "Unclassified"


def _seller_summary(order: Order) -> str:
    labels = sorted({item.product.seller.seller_name for item in order.items if item.product and item.product.seller})
    return ", ".join(labels) if labels else "Unassigned"


def run_incremental_pipeline(db: Session) -> dict:
    started = time.perf_counter()
    run = PipelineRun(run_type="incremental", status="running", started_at=utcnow())
    db.add(run)
    db.commit()
    db.refresh(run)
    try:
        watermark = db.scalar(select(Watermark).where(Watermark.pipeline_name == "synthetic_orders"))
        # Composite cursor prevents rows sharing an updated_at timestamp from
        # being skipped when a later order is inserted with that same timestamp.
        last_cursor = None
        if watermark and watermark.last_value:
            stored_cursor = watermark.last_value
            if "|" in stored_cursor:
                timestamp_text, id_text = stored_cursor.rsplit("|", 1)
                last_cursor = (datetime.fromisoformat(timestamp_text), int(id_text))
            else:
                # Backward-compatible adoption of the previous timestamp-only watermark.
                last_cursor = (datetime.fromisoformat(stored_cursor), 0)
        query = select(Order).options(
            selectinload(Order.items).joinedload(OrderItem.product).joinedload(Product.category),
            selectinload(Order.items).joinedload(OrderItem.product).joinedload(Product.seller),
            selectinload(Order.payments),
            joinedload(Order.customer),
        ).where(Order.source_id == SYNTHETIC_SOURCE).order_by(Order.updated_at, Order.id)
        if last_cursor:
            cursor_timestamp, cursor_id = last_cursor
            # A high-water cursor alone loses late-arriving business events when
            # simulated event time is older than the last successful run. Keep
            # the fast cursor path, but always reconcile rows missing either
            # governed-layer representation. This also repairs the V18 backlog
            # without resetting or deleting the existing watermark/data.
            missing_fact = ~exists().where(
                AnalyticsOrderFact.source_id == SYNTHETIC_SOURCE,
                AnalyticsOrderFact.source_order_id == Order.order_code,
            )
            missing_raw = ~exists().where(
                RawSourceRecord.source_id == SYNTHETIC_SOURCE,
                RawSourceRecord.entity_name == "orders",
                RawSourceRecord.source_key == Order.order_code,
            )
            query = query.where(or_(
                Order.updated_at > cursor_timestamp,
                and_(Order.updated_at == cursor_timestamp, Order.id > cursor_id),
                missing_fact,
                missing_raw,
            ))
        # Bound each invocation. The composite watermark resumes the next page
        # on the following run instead of materialising an unbounded backlog.
        orders = db.scalars(query.limit(100)).unique().all()
        max_cursor = last_cursor
        loaded = updated = rejected = duplicates = 0
        for order in orders:
            run.records_read += 1
            # Advance the high-water mark even for rejected rows; the rejected key
            # remains visible in the quality log instead of being retried forever.
            order_cursor = (order.updated_at, order.id)
            if max_cursor is None or order_cursor > max_cursor:
                max_cursor = order_cursor
            if not order.items:
                rejected += 1
                db.add(DataQualityIssue(pipeline_run_id=run.id, source_id=SYNTHETIC_SOURCE,
                                        severity="error", rule_code="ORDER_WITHOUT_ITEMS",
                                        details="Order contains no line items", record_key=order.order_code))
                continue
            item_total = sum((Decimal(str(i.line_total)) for i in order.items), Decimal("0"))
            if item_total < 0 or Decimal(str(order.total_amount)) < 0:
                rejected += 1
                db.add(DataQualityIssue(pipeline_run_id=run.id, source_id=SYNTHETIC_SOURCE,
                                        severity="error", rule_code="NEGATIVE_ORDER_VALUE",
                                        details="Negative monetary amount detected", record_key=order.order_code))
                continue
            payment = order.payments[-1] if order.payments else None
            category_breakdown = {}
            for line in order.items:
                category = line.product.category.name if line.product and line.product.category else "Unclassified"
                category_breakdown[category] = round(category_breakdown.get(category, 0.0) + float(line.line_total), 2)
            existing = db.scalar(select(AnalyticsOrderFact).where(
                AnalyticsOrderFact.source_id == SYNTHETIC_SOURCE,
                AnalyticsOrderFact.source_order_id == order.order_code))
            values = dict(customer_key=order.customer.customer_code if order.customer else None,
                          category_summary=_category_summary(order), category_breakdown=category_breakdown,
                          seller_summary=_seller_summary(order), order_status=order.status, order_value=float(item_total),
                          payment_status=payment.status if payment else "missing",
                          payment_value=float(payment.amount) if payment else 0.0,
                          item_count=sum(i.quantity for i in order.items),
                          order_timestamp=order.created_at, source_updated_at=order.updated_at,
                          loaded_at=utcnow())
            if existing:
                updated += 1
                for key, value in values.items():
                    setattr(existing, key, value)
            else:
                loaded += 1
                db.add(AnalyticsOrderFact(source_id=SYNTHETIC_SOURCE,
                                          source_order_id=order.order_code, **values))
            raw = db.scalar(select(RawSourceRecord).where(
                RawSourceRecord.source_id == SYNTHETIC_SOURCE,
                RawSourceRecord.entity_name == "orders",
                RawSourceRecord.source_key == order.order_code))
            payload = {"order_code": order.order_code, "status": order.status,
                       "total_amount": float(order.total_amount), "created_at": order.created_at.isoformat(),
                       "updated_at": order.updated_at.isoformat(), "customer_code": order.customer.customer_code if order.customer else None}
            if raw:
                raw.payload = payload
                raw.ingested_at = utcnow()
            else:
                db.add(RawSourceRecord(source_id=SYNTHETIC_SOURCE, entity_name="orders",
                                       source_key=order.order_code, payload=payload))
        if max_cursor:
            cursor_value = f"{max_cursor[0].isoformat()}|{max_cursor[1]}"
            if watermark is None:
                watermark = Watermark(pipeline_name="synthetic_orders", last_value=cursor_value)
                db.add(watermark)
            else:
                watermark.last_value = cursor_value
                watermark.updated_at = utcnow()
        run.records_loaded = loaded
        run.records_updated = updated
        run.records_rejected = rejected
        run.duplicates_skipped = duplicates
        run.status = "success"
        run.message = ("Incremental extraction and analytics upsert completed"
                       + ("; additional records remain for the next bounded run" if len(orders) == 100 else ""))
        db.commit()
    except Exception as exc:
        db.rollback()
        run = db.get(PipelineRun, run.id)
        if run:
            run.status = "failed"
            run.message = f"{type(exc).__name__}: {str(exc)[:900]}"
            run.finished_at = utcnow()
            run.duration_seconds = round(time.perf_counter() - started, 3)
            db.commit()
        raise
    run.finished_at = utcnow()
    run.duration_seconds = round(time.perf_counter() - started, 3)
    db.commit()
    return {"run_id": run.id, "status": run.status, "records_read": run.records_read,
            "records_loaded": run.records_loaded, "records_updated": run.records_updated,
            "records_rejected": run.records_rejected, "duplicates_skipped": run.duplicates_skipped, "duration_seconds": run.duration_seconds,
            "message": run.message}


def ingest_olist_csvs(db: Session, raw_dir: Path | None = None) -> dict:
    """Load the Olist historical source into a governed order-level analytical fact.

    Raw files are read locally and are not copied into the repository or ZIP package.
    This deliberately excludes the 1M-row geolocation file from the first KPI model.
    """
    # Keep this heavyweight legacy ingestion dependency out of the web runtime's
    # normal import path. Synthetic order processing uses bounded SQL batches.
    import pandas as pd

    raw_dir = raw_dir or ROOT_DIR / "data" / "raw"
    required = ["olist_orders_dataset.csv", "olist_order_items_dataset.csv",
                "olist_customers_dataset.csv", "olist_order_payments_dataset.csv",
                "olist_products_dataset.csv", "olist_sellers_dataset.csv", "olist_order_reviews_dataset.csv"]
    missing = [name for name in required if not (raw_dir / name).exists()]
    if missing:
        raise FileNotFoundError("Missing Olist CSV files: " + ", ".join(missing))
    start = time.perf_counter()
    run = PipelineRun(run_type="olist_historical", status="running", started_at=utcnow())
    db.add(run)
    db.commit()
    db.refresh(run)
    try:
        # The required columns keep memory use predictable and limit the data to supported KPIs.
        orders = pd.read_csv(raw_dir / required[0], usecols=["order_id", "customer_id", "order_status", "order_purchase_timestamp"])
        item_file = raw_dir / required[1]
        item_columns = pd.read_csv(item_file, nrows=0).columns.tolist()
        item_usecols = ["order_id", "product_id", "seller_id", "price"] + (["order_item_id"] if "order_item_id" in item_columns else [])
        items = pd.read_csv(item_file, usecols=item_usecols)
        customers = pd.read_csv(raw_dir / required[2], usecols=["customer_id", "customer_unique_id"])
        payment_file = raw_dir / required[3]
        payment_columns = pd.read_csv(payment_file, nrows=0).columns.tolist()
        payment_usecols = ["order_id", "payment_value", "payment_type"] + (["payment_sequential"] if "payment_sequential" in payment_columns else [])
        payments = pd.read_csv(payment_file, usecols=payment_usecols)
        products = pd.read_csv(raw_dir / required[4], usecols=["product_id", "product_category_name"])
        sellers = pd.read_csv(raw_dir / required[5], usecols=["seller_id"])
        reviews = pd.read_csv(raw_dir / required[6], usecols=["order_id", "review_score"])

        duplicate_headers = int(orders.duplicated(["order_id"]).sum())
        duplicate_items = int(items.duplicated(["order_id", "order_item_id"]).sum()) if "order_item_id" in items.columns else 0
        duplicate_payments = int(payments.duplicated(["order_id", "payment_sequential"]).sum()) if "payment_sequential" in payments.columns else 0
        duplicate_customers = int(customers.duplicated(["customer_id"]).sum())
        duplicate_products = int(products.duplicated(["product_id"]).sum())
        duplicate_sellers = int(sellers.duplicated(["seller_id"]).sum())
        run.duplicates_skipped = duplicate_headers + duplicate_items + duplicate_payments + duplicate_customers + duplicate_products + duplicate_sellers
        duplicate_counts = {"DUPLICATE_ORDER_HEADERS": duplicate_headers, "DUPLICATE_ORDER_ITEMS": duplicate_items,
                            "DUPLICATE_PAYMENT_ROWS": duplicate_payments, "DUPLICATE_CUSTOMER_KEYS": duplicate_customers,
                            "DUPLICATE_PRODUCT_KEYS": duplicate_products, "DUPLICATE_SELLER_KEYS": duplicate_sellers}
        for rule, count in duplicate_counts.items():
            if count:
                db.add(DataQualityIssue(pipeline_run_id=run.id, source_id=OLIST_SOURCE, severity="warning",
                                        rule_code=rule, details=f"{count} duplicate source row(s) were skipped using the documented key.",
                                        record_key=rule))
        orders = orders.drop_duplicates(["order_id"], keep="last")
        if "order_item_id" in items.columns:
            items = items.drop_duplicates(["order_id", "order_item_id"], keep="last")
        if "payment_sequential" in payments.columns:
            payments = payments.drop_duplicates(["order_id", "payment_sequential"], keep="last")
        customers = customers.drop_duplicates(["customer_id"], keep="last")
        products = products.drop_duplicates(["product_id"], keep="last")
        sellers = sellers.drop_duplicates(["seller_id"], keep="last")

        # Aggregate to order grain before merging to avoid fan-out from payments and items.
        orphan_product_items = int((~items["product_id"].isin(products["product_id"])).sum())
        orphan_seller_items = int((~items["seller_id"].isin(sellers["seller_id"])).sum())
        for rule, count, detail in [
            ("ORPHAN_PRODUCT_REFERENCE", orphan_product_items, "Order-item rows reference product IDs absent from the product source."),
            ("ORPHAN_SELLER_REFERENCE", orphan_seller_items, "Order-item rows reference seller IDs absent from the seller source.")]:
            if count:
                db.add(DataQualityIssue(pipeline_run_id=run.id, source_id=OLIST_SOURCE, severity="warning",
                                        rule_code=rule, details=f"{detail} Affected rows: {count}.", record_key=rule))
        invalid_price_rows = int(pd.to_numeric(items["price"], errors="coerce").isna().sum() + (pd.to_numeric(items["price"], errors="coerce") < 0).sum())
        if invalid_price_rows:
            db.add(DataQualityIssue(pipeline_run_id=run.id, source_id=OLIST_SOURCE, severity="error",
                                    rule_code="INVALID_ITEM_PRICE", details=f"{invalid_price_rows} item row(s) with missing or negative prices were rejected.",
                                    record_key="order_items"))
            numeric_prices = pd.to_numeric(items["price"], errors="coerce")
            items = items[numeric_prices.notna() & (numeric_prices >= 0)].copy()
            items["price"] = numeric_prices[numeric_prices.notna() & (numeric_prices >= 0)]
        item_rows = items.merge(products, on="product_id", how="left")
        if (raw_dir / "product_category_name_translation.csv").exists():
            translations = pd.read_csv(raw_dir / "product_category_name_translation.csv")
            if {"product_category_name", "product_category_name_english"}.issubset(translations.columns):
                item_rows = item_rows.merge(translations, on="product_category_name", how="left")
                item_rows["category_label"] = item_rows["product_category_name_english"].fillna(item_rows["product_category_name"])
            else:
                item_rows["category_label"] = item_rows["product_category_name"]
        else:
            item_rows["category_label"] = item_rows["product_category_name"]
        item_rows["category_label"] = item_rows["category_label"].fillna("Unclassified")
        item_agg = item_rows.groupby("order_id", as_index=False).agg(
            order_value=("price", "sum"), item_count=("product_id", "count"),
            category_summary=("category_label", lambda s: ", ".join(sorted(set(str(x) for x in s.dropna()))[:6]) or "Unclassified"),
            seller_summary=("seller_id", lambda s: str(s.nunique()) + " unique seller(s)"))
        cat_agg = item_rows.groupby(["order_id", "category_label"], as_index=False)["price"].sum()
        category_maps = {str(order_id): {str(cat): round(float(val), 2) for cat, val in group[["category_label", "price"]].itertuples(index=False, name=None)}
                         for order_id, group in cat_agg.groupby("order_id") }
        payment_agg = payments.groupby("order_id", as_index=False).agg(
            payment_value=("payment_value", "sum"), payment_status=("payment_type", lambda s: "recorded" if len(s.dropna()) else "missing"))
        review_agg = reviews.groupby("order_id", as_index=False).agg(review_score=("review_score", "mean"))
        data = orders.merge(item_agg, on="order_id", how="left").merge(payment_agg, on="order_id", how="left").merge(review_agg, on="order_id", how="left").merge(customers, on="customer_id", how="left")
        data["order_purchase_timestamp"] = pd.to_datetime(data["order_purchase_timestamp"], errors="coerce")
        invalid_timestamps = int(data["order_purchase_timestamp"].isna().sum())
        if invalid_timestamps:
            run.records_rejected += invalid_timestamps
            db.add(DataQualityIssue(pipeline_run_id=run.id, source_id=OLIST_SOURCE, severity="error",
                                    rule_code="INVALID_ORDER_TIMESTAMP", details=f"{invalid_timestamps} order(s) had an invalid purchase timestamp and were rejected.",
                                    record_key="order_purchase_timestamp"))
        data = data.dropna(subset=["order_purchase_timestamp"])
        run.records_read = int(len(orders))
        # Preload target keys once. A per-row SELECT for both facts and raw snapshots
        # causes nearly 200,000 round trips for the full public dataset.
        existing_facts = {fact.source_order_id: fact for fact in db.scalars(
            select(AnalyticsOrderFact).where(AnalyticsOrderFact.source_id == OLIST_SOURCE)).all()}
        existing_raw_keys = set(db.scalars(select(RawSourceRecord.source_key).where(
            RawSourceRecord.source_id == OLIST_SOURCE,
            RawSourceRecord.entity_name == "orders")).all())
        for row in data.itertuples(index=False):
            order_key = str(row.order_id)
            if pd.isna(row.item_count) or int(row.item_count) <= 0:
                run.records_rejected += 1
                db.add(DataQualityIssue(pipeline_run_id=run.id, source_id=OLIST_SOURCE, severity="error",
                                        rule_code="ORDER_WITHOUT_LINE_ITEMS", details="Historical order did not match any order-item rows.",
                                        record_key=order_key))
                continue
            if pd.isna(row.customer_unique_id):
                db.add(DataQualityIssue(pipeline_run_id=run.id, source_id=OLIST_SOURCE, severity="warning",
                                        rule_code="MISSING_CUSTOMER_MAPPING", details="Customer unique identifier could not be resolved.",
                                        record_key=order_key))
            valid_review = pd.notna(row.review_score) and 1 <= float(row.review_score) <= 5
            if pd.notna(row.review_score) and not valid_review:
                db.add(DataQualityIssue(pipeline_run_id=run.id, source_id=OLIST_SOURCE, severity="error",
                                        rule_code="INVALID_REVIEW_SCORE", details="Review score is outside the documented 1–5 scale; the invalid score was excluded.",
                                        record_key=order_key))
            existing = existing_facts.get(order_key)
            values = dict(customer_key=str(row.customer_unique_id) if pd.notna(row.customer_unique_id) else None,
                          category_summary=str(row.category_summary) if pd.notna(row.category_summary) else "Unclassified",
                          category_breakdown=category_maps.get(order_key, {}),
                          review_score=float(row.review_score) if valid_review else None,
                          seller_summary=str(row.seller_summary) if pd.notna(row.seller_summary) else "Unknown",
                          order_status="cancelled" if str(row.order_status) == "canceled" else str(row.order_status),
                          order_value=float(row.order_value) if pd.notna(row.order_value) else 0.0,
                          payment_status=str(row.payment_status) if pd.notna(row.payment_status) else "unknown",
                          payment_value=float(row.payment_value) if pd.notna(row.payment_value) else 0.0,
                          item_count=int(row.item_count) if pd.notna(row.item_count) else 0,
                          order_timestamp=row.order_purchase_timestamp.to_pydatetime(),
                          source_updated_at=row.order_purchase_timestamp.to_pydatetime(), loaded_at=utcnow())
            if existing:
                run.records_updated += 1
                for key, value in values.items(): setattr(existing, key, value)
            else:
                db.add(AnalyticsOrderFact(source_id=OLIST_SOURCE, source_order_id=order_key, **values))
                run.records_loaded += 1
            # Retain selected raw source-order provenance; full source CSVs remain user-managed.
            payload = {"order_id": order_key, "order_status": str(row.order_status),
                       "customer_id": str(row.customer_id), "source_file": "olist_orders_dataset.csv"}
            if order_key not in existing_raw_keys:
                db.add(RawSourceRecord(source_id=OLIST_SOURCE, entity_name="orders", source_key=order_key, payload=payload))
                existing_raw_keys.add(order_key)
        run.status = "success"
        run.message = "Olist historical order facts loaded; raw CSV files remain outside the repository"
        db.commit()
    except Exception as exc:
        db.rollback()
        current = db.get(PipelineRun, run.id)
        if current:
            current.status = "failed"
            current.message = f"{type(exc).__name__}: {str(exc)[:900]}"
            current.finished_at = utcnow()
            db.commit()
        raise
    run.finished_at = utcnow()
    run.duration_seconds = round(time.perf_counter() - start, 3)
    db.commit()
    return {"run_id": run.id, "status": run.status, "records_read": run.records_read,
            "records_loaded": run.records_loaded, "records_updated": run.records_updated,
            "duplicates_skipped": run.duplicates_skipped, "duration_seconds": run.duration_seconds, "source_id": OLIST_SOURCE}
