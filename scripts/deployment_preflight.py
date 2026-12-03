#!/usr/bin/env python3
"""Validate required environment configuration before a hosted deployment."""
from __future__ import annotations

import importlib.util
import os
import sys
from urllib.parse import urlparse


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []
    env = os.getenv("APP_ENV", "development").lower()
    database_url = os.getenv("DATABASE_URL", "sqlite:///./data/autoinsight.db")
    app_secret = os.getenv("APP_SECRET", "")
    admin_password = os.getenv("ADMIN_PASSWORD", "")

    if env == "production":
        if database_url.startswith("sqlite"):
            errors.append("Production DATABASE_URL must use a persistent PostgreSQL database, not SQLite.")
        if len(app_secret) < 32 or app_secret == "local-development-secret-change-before-use":
            errors.append("APP_SECRET must be a unique value of at least 32 characters.")
        if len(admin_password) < 14 or admin_password == "ChangeThisAdminPassword!2026":
            errors.append("ADMIN_PASSWORD must be unique and at least 14 characters.")
        if os.getenv("ENABLE_IN_PROCESS_SCHEDULER", "false").lower() != "false":
            warnings.append("Disable the process-local scheduler for a sleeping/free hosted service.")
        if os.getenv("ENABLE_IN_PROCESS_SIMULATOR", "false").lower() != "false":
            warnings.append("Disable continuous in-process simulation for a sleeping/free hosted service.")
        if not os.getenv("QSTASH_CURRENT_SIGNING_KEY") or not os.getenv("QSTASH_NEXT_SIGNING_KEY"):
            warnings.append("Unattended scheduled transactions remain unavailable until both QStash signing keys are configured.")
        if not os.getenv("QSTASH_DESTINATION_URL"):
            warnings.append("Set QSTASH_DESTINATION_URL to the exact public /api/scheduler/transactions URL to make signature subject verification deterministic.")

    parsed = urlparse(database_url)
    if parsed.scheme.startswith("postgres"):
        if importlib.util.find_spec("psycopg") is None:
            errors.append("PostgreSQL URL configured but psycopg 3 is not installed. Install requirements.txt.")
        if not parsed.hostname or not parsed.path.strip("/"):
            errors.append("DATABASE_URL does not contain a valid PostgreSQL host and database name.")
        if parsed.query and "sslmode" not in parsed.query and env == "production":
            warnings.append("Production PostgreSQL URL has no sslmode parameter; verify TLS requirements.")

    for warning in warnings:
        print(f"WARNING: {warning}")
    for error in errors:
        print(f"ERROR: {error}")
    if errors:
        print(f"Preflight failed: {len(errors)} error(s), {len(warnings)} warning(s).")
        return 1
    print(f"Preflight passed for APP_ENV={env}; database scheme={parsed.scheme}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
