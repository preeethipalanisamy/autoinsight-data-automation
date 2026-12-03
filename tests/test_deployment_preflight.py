import importlib.util
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "deployment_preflight.py"
SPEC = importlib.util.spec_from_file_location("deployment_preflight", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_production_preflight_rejects_sqlite_and_weak_secrets(monkeypatch, capsys):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./local.db")
    monkeypatch.setenv("APP_SECRET", "weak")
    monkeypatch.setenv("ADMIN_PASSWORD", "ChangeThisAdminPassword!2026")
    assert MODULE.main() == 1
    output = capsys.readouterr().out
    assert "persistent PostgreSQL" in output
    assert "at least 32 characters" in output
    assert "at least 14 characters" in output
    assert "weak" not in output


def test_development_preflight_accepts_local_sqlite(monkeypatch, capsys):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./local.db")
    monkeypatch.delenv("APP_SECRET", raising=False)
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    assert MODULE.main() == 0
    assert "Preflight passed" in capsys.readouterr().out
