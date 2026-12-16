from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]


def _load_env_file(path: Path) -> None:
    """Load a small .env file without requiring an extra runtime dependency."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file(ROOT_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./data/autoinsight.db")
    app_secret: str = os.getenv("APP_SECRET", "local-development-secret-change-before-use")
    app_env: str = os.getenv("APP_ENV", "development")
    admin_password: str = os.getenv("ADMIN_PASSWORD", "ChangeThisAdminPassword!2026")
    pipeline_interval_seconds: int = int(os.getenv("PIPELINE_INTERVAL_SECONDS", "60"))
    simulator_interval_seconds: int = int(os.getenv("SIMULATOR_INTERVAL_SECONDS", "10"))
    simulator_orders_per_tick: int = int(os.getenv("SIMULATOR_ORDERS_PER_TICK", "1"))
    alert_rejection_rate_pct: float = float(os.getenv("ALERT_REJECTION_RATE_PCT", "5"))
    alert_failed_runs_threshold: int = int(os.getenv("ALERT_FAILED_RUNS_THRESHOLD", "2"))
    alert_repeated_rule_threshold: int = int(os.getenv("ALERT_REPEATED_RULE_THRESHOLD", "10"))
    alert_stale_success_hours: int = int(os.getenv("ALERT_STALE_SUCCESS_HOURS", "24"))
    enable_in_process_scheduler: bool = os.getenv("ENABLE_IN_PROCESS_SCHEDULER", "true").lower() == "true"
    enable_in_process_simulator: bool = os.getenv("ENABLE_IN_PROCESS_SIMULATOR", "true").lower() == "true"
    qstash_current_signing_key: str = os.getenv("QSTASH_CURRENT_SIGNING_KEY", "")
    qstash_next_signing_key: str = os.getenv("QSTASH_NEXT_SIGNING_KEY", "")
    qstash_destination_url: str = os.getenv("QSTASH_DESTINATION_URL", "")
    order_lifecycle_enabled: bool = os.getenv("ORDER_LIFECYCLE_ENABLED", "false").lower() == "true"
    order_lifecycle_destination_url: str = os.getenv("ORDER_LIFECYCLE_DESTINATION_URL", "")
    order_lifecycle_min_order_id: int = int(os.getenv("ORDER_LIFECYCLE_MIN_ORDER_ID", "0"))
    continuous_orders_enabled: bool = os.getenv("CONTINUOUS_ORDERS_ENABLED", "false").lower() == "true"
    continuous_order_interval_minutes: int = int(os.getenv("CONTINUOUS_ORDER_INTERVAL_MINUTES", "30"))
    scheduler_timezone: str = os.getenv("SCHEDULER_TIMEZONE", "Asia/Kolkata")
    seed_demo_customers: bool = os.getenv(
        "SEED_DEMO_CUSTOMERS", "false" if os.getenv("APP_ENV", "development").lower() == "production" else "true"
    ).lower() == "true"


settings = Settings()
