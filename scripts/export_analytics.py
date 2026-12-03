from __future__ import annotations
import sys
from pathlib import Path
import pandas as pd
from sqlalchemy import select
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.core.database import SessionLocal, initialize_database
from app.models import AnalyticsOrderFact
from app.services.analytics import category_performance, overview, trends
OUT = ROOT / "data" / "exports"
OUT.mkdir(parents=True, exist_ok=True)
initialize_database()
with SessionLocal() as db:
    facts = db.scalars(select(AnalyticsOrderFact)).all()
    df = pd.DataFrame([{
        "source_id": x.source_id, "source_order_id": x.source_order_id,
        "customer_key": x.customer_key, "order_status": x.order_status,
        "order_value": float(x.order_value or 0), "payment_status": x.payment_status,
        "payment_value": float(x.payment_value or 0), "review_score": x.review_score,
        "item_count": x.item_count, "order_timestamp": x.order_timestamp,
        "category_summary": x.category_summary,
    } for x in facts])
    df.to_csv(OUT / "analytics_order_facts.csv", index=False)
    for source in ("AUTOINSIGHT_SYNTHETIC", "OLIST_HISTORICAL"):
        pd.DataFrame(category_performance(db, source)).to_csv(OUT / f"category_performance_{source.lower()}.csv", index=False)
        t = trends(db, source)
        pd.DataFrame({"month":t["labels"],"orders":t["orders"],"item_order_value":t["order_value"]}).to_csv(OUT / f"monthly_trends_{source.lower()}.csv", index=False)
    (OUT / "export_note.txt").write_text("Exports are generated from current local analytics facts. Preserve source_id and currency separation. Values are not accounting revenue.\n", encoding="utf-8")
print(f"Exported {len(df)} analytics facts to {OUT}")
