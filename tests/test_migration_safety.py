import pytest
from sqlalchemy import create_engine, inspect, text

from app.core.database import Base, upgrade_database
from app import models  # noqa: F401


def test_empty_database_upgrades_to_alembic_head(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'fresh.db'}")
    try:
        upgrade_database(engine)
        tables = set(inspect(engine).get_table_names())
        assert set(Base.metadata.tables).issubset(tables)
        assert {"scheduled_transaction_config", "scheduled_transaction_runs", "olist_source_archives"}.issubset(tables)
        with engine.connect() as connection:
            revision = connection.scalar(text("SELECT version_num FROM alembic_version"))
        assert revision == "20261203_01"
    finally:
        engine.dispose()


def test_matching_legacy_create_all_schema_is_adopted_without_recreating_tables(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    try:
        Base.metadata.create_all(engine)
        with engine.begin() as connection:
            connection.execute(text(
                "INSERT INTO categories (slug, name, description) VALUES ('keep-me', 'Keep Me', '')"
            ))
        upgrade_database(engine)
        with engine.connect() as connection:
            kept = connection.scalar(text("SELECT name FROM categories WHERE slug='keep-me'"))
            revision = connection.scalar(text("SELECT version_num FROM alembic_version"))
        assert kept == "Keep Me"
        assert revision == "20261203_01"
    finally:
        engine.dispose()


def test_partial_unversioned_database_fails_closed(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'partial.db'}")
    try:
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE unrelated (id INTEGER PRIMARY KEY)"))
        with pytest.raises(RuntimeError, match="partial database"):
            upgrade_database(engine)
    finally:
        engine.dispose()


def test_mismatched_unversioned_legacy_schema_is_not_stamped(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'mismatch.db'}")
    try:
        Base.metadata.create_all(engine)
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE categories ADD COLUMN unexpected TEXT"))
        with pytest.raises(RuntimeError, match="differs from the current model metadata"):
            upgrade_database(engine)
        assert "alembic_version" not in inspect(engine).get_table_names()
    finally:
        engine.dispose()



def test_repeated_upgrade_is_idempotent_and_preserves_data(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'repeat.db'}")
    try:
        upgrade_database(engine)
        with engine.begin() as connection:
            connection.execute(text(
                "INSERT INTO categories (slug, name, description) VALUES ('repeat-safe', 'Repeat Safe', '')"
            ))
        upgrade_database(engine)
        upgrade_database(engine)
        with engine.connect() as connection:
            assert connection.scalar(text(
                "SELECT COUNT(*) FROM categories WHERE slug='repeat-safe'"
            )) == 1
            assert connection.scalar(text("SELECT COUNT(*) FROM alembic_version")) == 1
    finally:
        engine.dispose()
