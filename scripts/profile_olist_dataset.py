from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "exports" / "olist_profile.json"

TABLES: dict[str, dict[str, Any]] = {
    "olist_orders_dataset.csv": {
        "key": ["order_id"],
        "dates": ["order_purchase_timestamp", "order_approved_at",
                  "order_delivered_carrier_date", "order_delivered_customer_date",
                  "order_estimated_delivery_date"],
    },
    "olist_customers_dataset.csv": {"key": ["customer_id"]},
    "olist_order_items_dataset.csv": {"key": ["order_id", "order_item_id"],
                                      "numeric": ["price", "freight_value"]},
    "olist_order_payments_dataset.csv": {"key": ["order_id", "payment_sequential"],
                                         "numeric": ["payment_value", "payment_installments"]},
    "olist_order_reviews_dataset.csv": {"key": ["review_id"], "numeric": ["review_score"]},
    "olist_products_dataset.csv": {"key": ["product_id"],
                                   "numeric": ["product_name_lenght", "product_description_lenght",
                                               "product_photos_qty", "product_weight_g",
                                               "product_length_cm", "product_height_cm",
                                               "product_width_cm"]},
    "olist_sellers_dataset.csv": {"key": ["seller_id"]},
    "olist_geolocation_dataset.csv": {"key": [], "numeric": ["geolocation_lat", "geolocation_lng"]},
    "product_category_name_translation.csv": {"key": ["product_category_name"]},
}

RELATIONSHIPS = [
    ("orders.customer_id -> customers.customer_id", "olist_orders_dataset.csv", "customer_id",
     "olist_customers_dataset.csv", "customer_id"),
    ("items.order_id -> orders.order_id", "olist_order_items_dataset.csv", "order_id",
     "olist_orders_dataset.csv", "order_id"),
    ("items.product_id -> products.product_id", "olist_order_items_dataset.csv", "product_id",
     "olist_products_dataset.csv", "product_id"),
    ("items.seller_id -> sellers.seller_id", "olist_order_items_dataset.csv", "seller_id",
     "olist_sellers_dataset.csv", "seller_id"),
    ("payments.order_id -> orders.order_id", "olist_order_payments_dataset.csv", "order_id",
     "olist_orders_dataset.csv", "order_id"),
    ("reviews.order_id -> orders.order_id", "olist_order_reviews_dataset.csv", "order_id",
     "olist_orders_dataset.csv", "order_id"),
]


def _profile_file(path: Path, spec: dict[str, Any]) -> tuple[dict[str, Any], pd.DataFrame]:
    frame = pd.read_csv(path, low_memory=False)
    details: dict[str, Any] = {
        "rows": int(len(frame)),
        "columns": int(len(frame.columns)),
        "column_names": [str(c) for c in frame.columns],
        "dtypes": {str(k): str(v) for k, v in frame.dtypes.items()},
        "missing_values": {str(k): int(v) for k, v in frame.isna().sum().items()},
        "duplicate_rows": int(frame.duplicated().sum()),
    }
    key = spec.get("key", [])
    if key and all(col in frame.columns for col in key):
        details["key_columns"] = key
        details["duplicate_key_rows"] = int(frame.duplicated(key).sum())
        details["null_key_rows"] = int(frame[key].isna().any(axis=1).sum())
    else:
        details["key_columns"] = key
        details["key_check"] = "not applicable" if not key else "required columns missing"

    for col in spec.get("dates", []):
        if col in frame.columns:
            parsed = pd.to_datetime(frame[col], errors="coerce")
            non_null = parsed.dropna()
            details.setdefault("date_columns", {})[col] = {
                "null_rows": int(frame[col].isna().sum()),
                "invalid_non_null_rows": int((frame[col].notna() & parsed.isna()).sum()),
                "min": non_null.min().isoformat() if not non_null.empty else None,
                "max": non_null.max().isoformat() if not non_null.empty else None,
            }
    for col in spec.get("numeric", []):
        if col in frame.columns:
            values = pd.to_numeric(frame[col], errors="coerce")
            details.setdefault("numeric_checks", {})[col] = {
                "invalid_non_null_rows": int((frame[col].notna() & values.isna()).sum()),
                "negative_rows": int((values < 0).sum()),
                "min": float(values.min()) if values.notna().any() else None,
                "max": float(values.max()) if values.notna().any() else None,
            }
    if "review_score" in frame.columns:
        scores = pd.to_numeric(frame["review_score"], errors="coerce")
        details["review_score_outside_1_5"] = int((scores.notna() & ~scores.between(1, 5)).sum())
    return details, frame


def profile_dataset(raw_dir: Path = RAW) -> dict[str, Any]:
    report: dict[str, Any] = {
        "source": "OLIST_HISTORICAL",
        "licence_reference": "CC BY-NC-SA 4.0; verify current Kaggle terms before reuse",
        "currency": "BRL",
        "raw_directory": str(raw_dir),
        "tables": {},
        "missing_files": [],
        "relationship_checks": {},
    }
    frames: dict[str, pd.DataFrame] = {}
    for filename, spec in TABLES.items():
        path = raw_dir / filename
        if not path.exists():
            report["missing_files"].append(filename)
            continue
        details, frame = _profile_file(path, spec)
        report["tables"][filename] = details
        # Retain only columns needed for FK validation to reduce memory use.
        frames[filename] = frame

    for label, child_file, child_col, parent_file, parent_col in RELATIONSHIPS:
        if child_file not in frames or parent_file not in frames:
            report["relationship_checks"][label] = {"status": "not_checked_missing_table"}
            continue
        child = frames[child_file][child_col].dropna()
        parent_keys = set(frames[parent_file][parent_col].dropna().astype(str))
        missing = int((~child.astype(str).isin(parent_keys)).sum())
        report["relationship_checks"][label] = {
            "status": "checked",
            "child_non_null_rows": int(len(child)),
            "orphan_rows": missing,
        }

    orders_name = "olist_orders_dataset.csv"
    if orders_name in frames and "order_purchase_timestamp" in frames[orders_name]:
        parsed = pd.to_datetime(frames[orders_name]["order_purchase_timestamp"], errors="coerce")
        report["dataset_period"] = {
            "min_purchase_timestamp": parsed.min().isoformat() if parsed.notna().any() else None,
            "max_purchase_timestamp": parsed.max().isoformat() if parsed.notna().any() else None,
            "invalid_purchase_timestamps": int(parsed.isna().sum()),
        }
    report["summary"] = {
        "tables_found": len(report["tables"]),
        "expected_tables": len(TABLES),
        "all_expected_tables_present": not report["missing_files"],
        "relationship_checks_with_orphans": sum(
            1 for x in report["relationship_checks"].values()
            if x.get("status") == "checked" and x.get("orphan_rows", 0) > 0
        ),
    }
    return report


def main() -> int:
    report = profile_dataset()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(json.dumps({
        "profile_path": str(OUT),
        "tables_profiled": report["summary"]["tables_found"],
        "missing_files": report["missing_files"],
        "relationship_checks_with_orphans": report["summary"]["relationship_checks_with_orphans"],
    }, indent=2))
    return 0 if report["summary"]["all_expected_tables_present"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
