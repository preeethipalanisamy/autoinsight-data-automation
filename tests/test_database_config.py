from app.core.database import _normalize_url


def test_postgres_url_is_normalized_to_psycopg():
    assert _normalize_url("postgresql://user:pass@host/db?sslmode=require") == (
        "postgresql+psycopg://user:pass@host/db?sslmode=require"
    )


def test_legacy_postgres_url_is_normalized_to_psycopg():
    assert _normalize_url("postgres://user:pass@host/db") == (
        "postgresql+psycopg://user:pass@host/db"
    )


def test_all_model_tables_compile_for_postgresql():
    # Compile schema DDL with PostgreSQL's dialect without requiring a live Neon account.
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateTable
    from app.core.database import Base
    import app.models  # noqa: F401

    dialect = postgresql.dialect()
    statements = [str(CreateTable(table).compile(dialect=dialect)) for table in Base.metadata.sorted_tables]
    assert len(statements) >= 15
    assert all("CREATE TABLE" in statement for statement in statements)
    assert any("analytics_order_facts" in statement for statement in statements)

