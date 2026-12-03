from __future__ import annotations

from pathlib import Path
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from app.core.config import ROOT_DIR, settings


class Base(DeclarativeBase):
    pass


def _normalize_url(url: str) -> str:
    if url.startswith("sqlite:///./"):
        path = ROOT_DIR / url.removeprefix("sqlite:///./")
        path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{path.as_posix()}"
    # Render/Neon commonly provide postgresql:// URLs. Use psycopg 3 explicitly.
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


DATABASE_URL = _normalize_url(settings.database_url)
_engine_kwargs = {"pool_pre_ping": True}
if not settings.database_url.startswith("sqlite"):
    # Keep connection counts low for small serverless Postgres compute tiers.
    _engine_kwargs.update({"pool_size": 3, "max_overflow": 2, "pool_recycle": 300, "pool_timeout": 30})
if DATABASE_URL.startswith("sqlite"):
    _engine_kwargs.update({"connect_args": {"check_same_thread": False}})
    engine = create_engine(DATABASE_URL, **_engine_kwargs)
else:
    engine = create_engine(DATABASE_URL, **_engine_kwargs)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def upgrade_database(target_engine=None) -> None:
    """Apply Alembic migrations, adopting only a schema proven to match metadata."""
    from alembic import command
    from alembic.autogenerate import compare_metadata
    from alembic.config import Config
    from alembic.migration import MigrationContext
    from app import models  # noqa: F401

    migration_engine = target_engine or engine
    config = Config(str(ROOT_DIR / "alembic.ini"))
    with migration_engine.begin() as connection:
        config.attributes["connection"] = connection
        inspector = inspect(connection)
        existing = set(inspector.get_table_names())
        expected = set(Base.metadata.tables)
        has_version = "alembic_version" in existing

        if not has_version and existing:
            if not expected.issubset(existing):
                missing = sorted(expected - existing)
                raise RuntimeError(
                    "Refusing to migrate a non-empty partial database without an Alembic version. "
                    f"Missing expected tables: {', '.join(missing)}. Back up and reconcile the schema first."
                )
            differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)
            if differences:
                raise RuntimeError(
                    "Refusing to adopt a database whose schema differs from the current model metadata. "
                    "Review the schema differences and create a deliberate migration."
                )
            # Only a structurally matching legacy create_all() schema is stamped.
            command.stamp(config, "head")

        command.upgrade(config, "head")


def initialize_database() -> None:
    upgrade_database()
