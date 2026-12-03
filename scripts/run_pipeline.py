from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.core.database import SessionLocal, initialize_database
from app.services.pipeline import run_incremental_pipeline
initialize_database()
with SessionLocal() as db:
    print(run_incremental_pipeline(db))
