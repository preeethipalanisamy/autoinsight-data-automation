from __future__ import annotations

import gzip
import hashlib
import tempfile
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import OlistSourceArchive, utcnow

OLIST_SOURCE = "OLIST_HISTORICAL"


def _compress_file(path: Path) -> bytes:
    with tempfile.TemporaryFile() as compressed:
        with path.open("rb") as source, gzip.GzipFile(fileobj=compressed, mode="wb", compresslevel=6) as target:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                target.write(chunk)
        compressed.seek(0)
        return compressed.read()


def archive_olist_source_files(db: Session, raw_dir: Path, profile: dict) -> dict:
    """Persist exact compressed copies of all available source CSVs in PostgreSQL.

    Analytical facts remain in AnalyticsOrderFact. This archive preserves the
    original CSV bytes for reproducibility without storing 1.3M JSON ORM rows.
    """
    table_profiles = profile.get("tables", {})
    archived = []
    for file_name, details in table_profiles.items():
        path = Path(raw_dir) / file_name
        if not path.is_file():
            continue
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        compressed = _compress_file(path)
        row = db.scalar(select(OlistSourceArchive).where(
            OlistSourceArchive.source_id == OLIST_SOURCE,
            OlistSourceArchive.file_name == file_name))
        if row is None:
            row = OlistSourceArchive(source_id=OLIST_SOURCE, file_name=file_name,
                sha256=digest.hexdigest(), row_count=int(details.get("rows", 0)),
                column_count=int(details.get("columns", 0)),
                original_size_bytes=path.stat().st_size,
                compressed_size_bytes=len(compressed), compression="gzip",
                content_gzip=compressed, acquired_at=utcnow())
            db.add(row)
        else:
            row.sha256 = digest.hexdigest()
            row.row_count = int(details.get("rows", 0))
            row.column_count = int(details.get("columns", 0))
            row.original_size_bytes = path.stat().st_size
            row.compressed_size_bytes = len(compressed)
            row.compression = "gzip"
            row.content_gzip = compressed
            row.acquired_at = utcnow()
        archived.append({"file_name": file_name, "sha256": digest.hexdigest(),
                         "rows": int(details.get("rows", 0)),
                         "original_size_bytes": path.stat().st_size,
                         "compressed_size_bytes": len(compressed)})
    db.commit()
    return {"source_id": OLIST_SOURCE, "files_archived": len(archived),
            "original_size_bytes": sum(x["original_size_bytes"] for x in archived),
            "compressed_size_bytes": sum(x["compressed_size_bytes"] for x in archived),
            "files": archived, "stored_as": "gzip-compressed source CSV bytes in PostgreSQL"}
