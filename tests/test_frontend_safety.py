from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_storefront_recovers_from_corrupt_local_storage_and_removes_redundant_category_filter():
    source = (ROOT / "app/static/store.js").read_text(encoding="utf-8")
    assert "function readStoredJson" in source
    assert "function normalizeCart" in source
    markup = (ROOT / "app/static/index.html").read_text(encoding="utf-8")
    assert 'id="categories"' not in markup
    assert 'id="category-list"' not in markup
    assert 'id="my-orders-link"' in markup


def test_checkout_disables_submit_while_request_is_in_flight():
    source = (ROOT / "app/static/store.js").read_text(encoding="utf-8")
    assert "if(submit?.disabled)return" in source
    assert "submit.disabled=true" in source
    assert "finally{if(submit)" in source


def test_product_page_handles_corrupt_cart_storage():
    source = (ROOT / "app/static/product.js").read_text(encoding="utf-8")
    assert "function readCart()" in source
    assert "catch { localStorage.removeItem('ai_cart'); return []; }" in source


def test_dashboard_escapes_dynamic_chart_and_pipeline_labels():
    source = (ROOT / "app/static/dashboard.js").read_text(encoding="utf-8")
    assert "esc(label.slice(2))" in source
    assert "esc(String(x.run_type)" in source
    assert "esc(x.status)" in source



def test_dashboard_renders_quality_aggregates_and_lineage_with_escaped_labels():
    source = (ROOT / "app/static/dashboard.js").read_text(encoding="utf-8")
    markup = (ROOT / "app/static/dashboard.html").read_text(encoding="utf-8")
    assert "function drawQualitySummary(summary)" in source
    assert "function drawLineage(rows)" in source
    assert "esc(x.rule_code)" in source
    assert "esc(x.source_id)" in source
    assert 'id="quality-summary"' in markup
    assert 'id="lineage-table"' in markup


def test_dashboard_renders_monitoring_alerts_with_escaped_dynamic_values():
    source = (ROOT / "app/static/dashboard.js").read_text(encoding="utf-8")
    markup = (ROOT / "app/static/dashboard.html").read_text(encoding="utf-8")
    assert "function drawMonitoring(monitoring)" in source
    assert "esc(a.title)" in source and "esc(a.message)" in source
    assert 'id="monitoring-alerts"' in markup
