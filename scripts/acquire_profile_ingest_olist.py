"""Acquire Olist from Kaggle, profile all source files, and load facts to PostgreSQL.

Run this from a trusted local machine. Raw CSVs stay local; only the governed
order-grain facts, selected order provenance and quality issues are written to
DATABASE_URL. Never commit Kaggle credentials, raw CSVs or the generated profile.
"""
from __future__ import annotations

import argparse
import json
import os
import hashlib
from datetime import datetime, timezone
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.database import SessionLocal, initialize_database
from app.services.pipeline import ingest_olist_csvs
from app.services.olist_archive import archive_olist_source_files
from scripts.profile_olist_dataset import profile_dataset

DATASET = "olistbr/brazilian-ecommerce"
REQUIRED_FILES = {
    "olist_orders_dataset.csv", "olist_customers_dataset.csv",
    "olist_order_items_dataset.csv", "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv", "olist_products_dataset.csv",
    "olist_sellers_dataset.csv", "olist_geolocation_dataset.csv",
    "product_category_name_translation.csv",
}


def download_dataset(raw_dir: Path) -> None:
    kaggle = shutil.which("kaggle")
    if not kaggle:
        raise RuntimeError("Kaggle CLI not found. Install it with: python -m pip install kaggle")
    raw_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run([kaggle, "datasets", "download", "-d", DATASET,
                    "-p", str(raw_dir), "--unzip", "--force"], check=True)


def extract_existing_archives(raw_dir: Path) -> None:
    for archive in sorted(raw_dir.glob("*.zip")):
        with zipfile.ZipFile(archive) as zf:
            unsafe = []
            for name in zf.namelist():
                normalized = name.replace("\\", "/")
                member = PurePosixPath(normalized)
                if member.is_absolute() or ".." in member.parts or (member.parts and ":" in member.parts[0]):
                    unsafe.append(name)
            if unsafe:
                raise RuntimeError(f"Unsafe archive member path in {archive.name}")
            zf.extractall(raw_dir)


def main() -> int:
    parser = argparse.ArgumentParser(description="Acquire, profile and optionally ingest Olist into PostgreSQL/Neon.")
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--skip-download", action="store_true", help="Use CSV files already present in --raw-dir.")
    parser.add_argument("--profile-only", action="store_true", help="Profile the dataset but do not connect to a database.")
    parser.add_argument("--ingest-to-postgres", action="store_true", help="Run migrations and load analytics facts into DATABASE_URL.")
    parser.add_argument("--accept-license", action="store_true", help="Confirm non-commercial CC BY-NC-SA 4.0 use and attribution.")
    args = parser.parse_args()

    if not args.accept_license:
        parser.error("Pass --accept-license only after reviewing the current Kaggle dataset licence and confirming permitted use.")
    args.raw_dir = args.raw_dir.resolve()
    if not args.skip_download:
        download_dataset(args.raw_dir)
    extract_existing_archives(args.raw_dir)

    missing = sorted(name for name in REQUIRED_FILES if not (args.raw_dir / name).is_file())
    if missing:
        raise RuntimeError("Dataset acquisition is incomplete; missing: " + ", ".join(missing))

    report = profile_dataset(args.raw_dir)
    export_path = ROOT / "data" / "exports" / "olist_profile.json"
    export_path.parent.mkdir(parents=True, exist_ok=True)
    export_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    manifest = {"source": "OLIST_HISTORICAL", "dataset_slug": DATASET,
                "acquired_at_utc": datetime.now(timezone.utc).isoformat(),
                "licence": "CC BY-NC-SA 4.0; non-commercial use and attribution required",
                "files": {}}
    for filename in sorted(REQUIRED_FILES):
        file_path = args.raw_dir / filename
        digest = hashlib.sha256()
        with file_path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        manifest["files"][filename] = {
            "bytes": file_path.stat().st_size,
            "sha256": digest.hexdigest(),
            "rows": report["tables"].get(filename, {}).get("rows")
        }
    manifest_path = ROOT / "data" / "exports" / "olist_source_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"profile_path": str(export_path), "manifest_path": str(manifest_path),
                      "tables_profiled": report["summary"]["tables_found"],
                      "all_expected_tables_present": report["summary"]["all_expected_tables_present"],
                      "relationship_checks_with_orphans": report["summary"]["relationship_checks_with_orphans"]}, indent=2))
    if not report["summary"]["all_expected_tables_present"]:
        raise RuntimeError("Olist profile did not find every expected source file; ingestion stopped.")
    if args.profile_only or not args.ingest_to_postgres:
        print("Profile completed. No database ingestion was performed.")
        return 0

    database_url = os.getenv("DATABASE_URL", "")
    scheme = urlparse(database_url).scheme
    if not scheme.startswith("postgres"):
        raise RuntimeError("Refusing ingestion: set DATABASE_URL to the intended persistent PostgreSQL/Neon database.")
    print("Initializing the configured PostgreSQL schema. Secret values are not displayed.")
    initialize_database()
    with SessionLocal() as db:
        result = ingest_olist_csvs(db, args.raw_dir)
        archive_result = archive_olist_source_files(db, args.raw_dir, report)
    print(json.dumps({"ingestion": result, "source_archive": archive_result,
                      "target_database": "PostgreSQL (connection string not displayed)",
                      "raw_files_persisted_to_database": True,
                      "raw_archive_format": "gzip-compressed CSV bytes in olist_source_archives",
                      "analytics_source_id": "OLIST_HISTORICAL"}, indent=2))
    print("Attribution: Olist, Brazilian E-Commerce Public Dataset, Kaggle; CC BY-NC-SA 4.0.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.CalledProcessError, zipfile.BadZipFile) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
