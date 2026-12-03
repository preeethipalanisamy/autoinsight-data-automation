from pathlib import Path
import pandas as pd
from scripts.profile_olist_dataset import profile_dataset, TABLES


def test_olist_profiler_checks_all_nine_tables_and_relationships(tmp_path: Path):
    frames = {
        "olist_orders_dataset.csv": pd.DataFrame([
            {"order_id":"o1","customer_id":"c1","order_status":"delivered",
             "order_purchase_timestamp":"2017-01-01 10:00:00","order_approved_at":None,
             "order_delivered_carrier_date":None,"order_delivered_customer_date":None,
             "order_estimated_delivery_date":"2017-01-10 00:00:00"},
            {"order_id":"o2","customer_id":"missing-customer","order_status":"canceled",
             "order_purchase_timestamp":"bad-date","order_approved_at":None,
             "order_delivered_carrier_date":None,"order_delivered_customer_date":None,
             "order_estimated_delivery_date":None},
        ]),
        "olist_customers_dataset.csv": pd.DataFrame([{"customer_id":"c1"}]),
        "olist_order_items_dataset.csv": pd.DataFrame([
            {"order_id":"o1","order_item_id":1,"product_id":"p1","seller_id":"s1","price":10,"freight_value":2},
            {"order_id":"o1","order_item_id":1,"product_id":"missing-product","seller_id":"s1","price":-1,"freight_value":2},
        ]),
        "olist_order_payments_dataset.csv": pd.DataFrame([
            {"order_id":"o1","payment_sequential":1,"payment_value":12,"payment_installments":1}
        ]),
        "olist_order_reviews_dataset.csv": pd.DataFrame([
            {"review_id":"r1","order_id":"o1","review_score":5}
        ]),
        "olist_products_dataset.csv": pd.DataFrame([{"product_id":"p1"}]),
        "olist_sellers_dataset.csv": pd.DataFrame([{"seller_id":"s1"}]),
        "olist_geolocation_dataset.csv": pd.DataFrame([
            {"geolocation_zip_code_prefix":1,"geolocation_lat":-10.0,"geolocation_lng":-40.0}
        ]),
        "product_category_name_translation.csv": pd.DataFrame([
            {"product_category_name":"books","product_category_name_english":"books"}
        ]),
    }
    for name, frame in frames.items():
        frame.to_csv(tmp_path / name, index=False)

    report = profile_dataset(tmp_path)
    assert report["summary"]["tables_found"] == 9
    assert report["summary"]["all_expected_tables_present"] is True
    assert report["relationship_checks"]["orders.customer_id -> customers.customer_id"]["orphan_rows"] == 1
    assert report["relationship_checks"]["items.product_id -> products.product_id"]["orphan_rows"] == 1
    assert report["tables"]["olist_order_items_dataset.csv"]["numeric_checks"]["price"]["negative_rows"] == 1
    assert report["dataset_period"]["invalid_purchase_timestamps"] == 1


def test_olist_profiler_reports_missing_tables(tmp_path: Path):
    pd.DataFrame([{"order_id":"o1","customer_id":"c1","order_status":"delivered",
                   "order_purchase_timestamp":"2017-01-01"}]).to_csv(tmp_path/"olist_orders_dataset.csv", index=False)
    report = profile_dataset(tmp_path)
    assert report["summary"]["tables_found"] == 1
    assert len(report["missing_files"]) == len(TABLES) - 1


def test_acquisition_script_profiles_nine_local_csvs_and_writes_hash_manifest(tmp_path, monkeypatch):
    import sys
    import json
    from scripts import acquire_profile_ingest_olist as acquisition
    frames = {
        "olist_orders_dataset.csv": pd.DataFrame([{"order_id":"o1","customer_id":"c1","order_status":"delivered","order_purchase_timestamp":"2017-01-01"}]),
        "olist_customers_dataset.csv": pd.DataFrame([{"customer_id":"c1"}]),
        "olist_order_items_dataset.csv": pd.DataFrame([{"order_id":"o1","order_item_id":1,"product_id":"p1","seller_id":"s1","price":10,"freight_value":2}]),
        "olist_order_payments_dataset.csv": pd.DataFrame([{"order_id":"o1","payment_sequential":1,"payment_value":12,"payment_installments":1}]),
        "olist_order_reviews_dataset.csv": pd.DataFrame([{"review_id":"r1","order_id":"o1","review_score":5}]),
        "olist_products_dataset.csv": pd.DataFrame([{"product_id":"p1"}]),
        "olist_sellers_dataset.csv": pd.DataFrame([{"seller_id":"s1"}]),
        "olist_geolocation_dataset.csv": pd.DataFrame([{"geolocation_zip_code_prefix":1,"geolocation_lat":-10,"geolocation_lng":-40}]),
        "product_category_name_translation.csv": pd.DataFrame([{"product_category_name":"books","product_category_name_english":"books"}]),
    }
    for name, frame in frames.items():
        frame.to_csv(tmp_path / name, index=False)
    monkeypatch.setattr(sys, "argv", ["acquire_profile_ingest_olist.py", "--skip-download",
        "--accept-license", "--profile-only", "--raw-dir", str(tmp_path)])
    assert acquisition.main() == 0
    manifest_path = acquisition.ROOT / "data" / "exports" / "olist_source_manifest.json"
    profile_path = acquisition.ROOT / "data" / "exports" / "olist_profile.json"
    manifest = json.loads(manifest_path.read_text())
    profile = json.loads(profile_path.read_text())
    assert len(manifest["files"]) == 9
    assert profile["summary"]["all_expected_tables_present"] is True
    assert all(len(item["sha256"]) == 64 for item in manifest["files"].values())
