"""Export and verify Olist source CSVs archived in PostgreSQL/Neon."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.database import SessionLocal, initialize_database
from app.models import OlistSourceArchive
from sqlalchemy import select


def main() -> int:
    parser = argparse.ArgumentParser(description="Restore the compressed Olist source CSV archive from PostgreSQL.")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data" / "restored_olist")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    initialize_database()
    with SessionLocal() as db:
        rows = db.scalars(select(OlistSourceArchive).where(
            OlistSourceArchive.source_id == "OLIST_HISTORICAL").order_by(OlistSourceArchive.file_name)).all()
        if not rows:
            raise RuntimeError("No Olist source archive files were found in the configured database.")
        restored = []
        for row in rows:
            content = gzip.decompress(row.content_gzip)
            digest = hashlib.sha256(content).hexdigest()
            if digest != row.sha256:
                raise RuntimeError(f"SHA-256 mismatch while restoring {row.file_name}; output aborted.")
            (args.output_dir / row.file_name).write_bytes(content)
            restored.append({"file_name": row.file_name, "sha256_verified": True,
                             "bytes": len(content), "rows": row.row_count})
    print(f"Restored and verified {len(restored)} Olist source CSV files to {args.output_dir}")
    for item in restored:
        print(f"{item['file_name']}: {item['rows']} rows · SHA-256 verified")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
