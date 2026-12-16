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


def test_public_dashboard_escapes_dynamic_chart_and_category_labels():
    source = (ROOT / "app/static/public-dashboard.js").read_text(encoding="utf-8")
    markup = (ROOT / "app/static/public-dashboard.html").read_text(encoding="utf-8")

    assert "const esc = value => String(value ?? '').replace(" in source
    assert "esc(label)" in source
    assert "esc(row.category.replaceAll('_',' '))" in source
    assert "esc(fmtMoney(row.order_value,currency))" in source

    assert 'id="public-trend-chart"' in markup
    assert 'id="public-category-chart"' in markup


def test_public_dashboard_shows_quality_and_snapshot_workflow_evidence():
    source = (ROOT / "app/static/public-dashboard.js").read_text(encoding="utf-8")
    markup = (ROOT / "app/static/public-dashboard.html").read_text(encoding="utf-8")

    assert "function drawWorkflow(payload, stats, currency)" in source
    assert "flow.recorded_quality_issue_events" in source
    assert "flow.snapshot_coverage_pct" in source

    assert 'id="workflow-coverage-metric"' in markup
    assert 'id="workflow-coverage-caption"' in markup
    assert 'id="workflow-clean-metric"' in markup


def test_public_dashboard_escapes_quick_read_and_report_content():
    source = (ROOT / "app/static/public-dashboard.js").read_text(encoding="utf-8")
    markup = (ROOT / "app/static/public-dashboard.html").read_text(encoding="utf-8")

    assert "esc(finding)" in source
    assert "esc(recency.trim())" in source
    assert "esc(report.report_name)" in source
    assert "esc(item)" in source
    assert ".map(esc)" in source

    assert 'id="quick-read"' in markup
    assert 'id="report-preview"' in markup
