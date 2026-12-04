from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_data_intelligence_studio_exposes_governed_analyst_workflow():
    markup = (ROOT / "app/static/dashboard.html").read_text(encoding="utf-8")
    script = (ROOT / "app/static/dashboard.js").read_text(encoding="utf-8")
    for action in ("Profile", "Prepare & validate", "Inspect quality & lineage", "Analyze & share"):
        assert action in markup
    assert 'data-analytics-tab="studio"' in markup
    assert 'id="studio-run-pipeline"' in markup
    assert "function drawStudio(bundle)" in script
    assert "bundle.data_profile" in script
    assert "bundle.operations" in script
    assert "api('/api/admin/pipeline/run'" in script
    assert "data-studio-action" in script


def test_studio_uses_existing_bounded_and_compact_workflows():
    markup = (ROOT / "app/static/dashboard.html").read_text(encoding="utf-8")
    script = (ROOT / "app/static/dashboard.js").read_text(encoding="utf-8")
    pipeline = (ROOT / "app/services/pipeline.py").read_text(encoding="utf-8")
    main = (ROOT / "app/main.py").read_text(encoding="utf-8")
    assert ".limit(100)" in pipeline
    assert "last_cursor" in pipeline
    assert '"/api/admin/dashboard"' in main
    assert 'result["data_profile"] = profile_operational_data(db)' in main
    assert 'result["operations"] = operations(db)' in main
    assert "refreshes reuse the compact admin dashboard response" in markup
    assert "drawStudio(bundle)" in script
    assert script.count("setInterval(") == 1
    assert "},120000);" in script


def test_studio_report_state_is_traceable_and_not_persisted():
    markup = (ROOT / "app/static/dashboard.html").read_text(encoding="utf-8")
    script = (ROOT / "app/static/dashboard.js").read_text(encoding="utf-8")
    assert "Report runs on request; no report history is stored." in script
    assert "currentBusinessReport.period.start_date" in script
    assert "Build business report" in markup
    assert "Download CSV" in markup
