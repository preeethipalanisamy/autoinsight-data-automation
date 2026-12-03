"""Generate a repeatable business report for one source.

Schedule this script with the host OS scheduler (cron / Windows Task Scheduler).
It does not create an in-app scheduler or send notifications.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.database import SessionLocal, initialize_database
from app.services.reporting import build_business_report, business_report_csv


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a source-separated AutoInsight business report.")
    parser.add_argument("--source-id", choices=["AUTOINSIGHT_SYNTHETIC", "OLIST_HISTORICAL"],
                        default="AUTOINSIGHT_SYNTHETIC")
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--start-date", type=date.fromisoformat)
    parser.add_argument("--end-date", type=date.fromisoformat)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data" / "exports" / "business_reports")
    args = parser.parse_args()
    if args.days < 1 or args.days > 3660:
        parser.error("--days must be between 1 and 3660")
    end_date = args.end_date or date.today()
    start_date = args.start_date or (end_date - timedelta(days=args.days - 1))
    if start_date > end_date:
        parser.error("--start-date must not be after --end-date")

    initialize_database()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        report = build_business_report(db, args.source_id, start_date, end_date)
    stem = f"business_report_{args.source_id.lower()}_{start_date}_{end_date}"
    json_path = args.output_dir / f"{stem}.json"
    csv_path = args.output_dir / f"{stem}.csv"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    csv_path.write_text(business_report_csv(report), encoding="utf-8-sig")
    print(f"JSON report: {json_path}")
    print(f"CSV report:  {csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
