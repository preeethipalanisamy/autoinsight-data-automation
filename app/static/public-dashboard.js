'use strict';
const $ = id => document.getElementById(id);
const fmtNumber = value => new Intl.NumberFormat('en-IN').format(Number(value || 0));
const fmtMoney = (value, currency) => new Intl.NumberFormat(currency === 'BRL' ? 'pt-BR' : 'en-IN', {
  style: 'currency', currency, maximumFractionDigits: 2, minimumFractionDigits: 2
}).format(Number(value || 0));
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let source = $('public-source-select').value;
let currentReport = null;
async function getJson(path) {
  const response = await fetch(path, {headers:{'Accept':'application/json'}});
  const body = await response.json().catch(() => ({detail:'Unexpected server response'}));
  if (!response.ok) throw new Error(body.detail || `Request failed (${response.status})`);
  return body;
}
function reportQuery() {
  const params = new URLSearchParams({source_id:source});
  if ($('report-start').value) params.set('start_date', $('report-start').value);
  if ($('report-end').value) params.set('end_date', $('report-end').value);
  return params.toString();
}
function setTab(name) {
  document.querySelectorAll('[data-public-tab]').forEach(button => {
    const active = button.dataset.publicTab === name;
    button.classList.toggle('active', active);
    button.setAttribute('aria-selected', String(active));
  });
  document.querySelectorAll('[data-public-view]').forEach(view =>
    view.classList.toggle('analytics-view-hidden', view.dataset.publicView !== name));
}
function drawKpis(stats, currency, workflow) {
  $('public-kpi-grid').innerHTML = [
    ['Eligible item order value', fmtMoney(stats.order_value, currency), 'After cancelled and payment-failed orders', 'kpi-violet'],
    ['Analytical orders', fmtNumber(stats.order_count), 'Distinct order facts in this source', 'kpi-coral'],
    ['Average order value', fmtMoney(stats.average_order_value, currency), 'Eligible value ÷ eligible orders', 'kpi-blue'],
    ['Snapshot coverage', workflow.snapshot_coverage_pct === null ? '—' : `${Number(workflow.snapshot_coverage_pct).toFixed(1)}%`, 'Raw order snapshots matched to facts', 'kpi-gold']
  ].map(([label,value,caption,color]) => `<article class="decision-kpi ${color}"><span>${esc(label)}</span><strong>${value}</strong><small>${esc(caption)}</small></article>`).join('');
}
function drawTrends(data, currency) {
  const el = $('public-trend-chart');
  if (!data.labels?.length) { el.innerHTML = '<div class="empty-chart">No analytical facts have been published for this source yet.</div>'; return; }
  const values = data.order_value.map(Number), orders = data.orders.map(Number);
  const maxValue = Math.max(1, ...values), maxOrders = Math.max(1, ...orders);
  el.innerHTML = data.labels.map((label, i) => {
    const valueHeight = Math.max(2, values[i] / maxValue * 100);
    const orderHeight = Math.max(2, orders[i] / maxOrders * 100);
    return `<div class="decision-chart-column" title="${esc(label)} · ${fmtNumber(orders[i])} orders · ${esc(fmtMoney(values[i],currency))}"><div class="decision-bar-pair"><span class="decision-bar orders-bar" style="height:${orderHeight.toFixed(1)}%"></span><span class="decision-bar value-bar" style="height:${valueHeight.toFixed(1)}%"></span></div><small>${esc(label)}</small></div>`;
  }).join('');
}
function drawCategories(rows, currency) {
  const el = $('public-category-chart');
  if (!rows.length) { el.innerHTML = '<p class="muted">Category results appear after the selected source has been processed.</p>'; return; }
  const max = Math.max(1, ...rows.map(row => Number(row.order_value || 0)));
  el.innerHTML = rows.slice(0,7).map((row,index) => {
    const width = Math.max(1, Number(row.order_value || 0) / max * 100);
    return `<div class="decision-category category-${index%5}"><div><span>${esc(row.category.replaceAll('_',' '))}</span><b>${esc(fmtMoney(row.order_value,currency))}</b></div><div class="decision-category-track"><i style="width:${width.toFixed(1)}%"></i></div></div>`;
  }).join('');
}
function drawQuickRead(stats, categories, workflow, currency) {
  const top = categories[0];
  const finding = !Number(stats.order_count)
    ? (Number(workflow.raw_order_snapshots) > 0
      ? 'Source snapshots are stored, but no matching analytical facts were found. Check the historical seed run and source IDs.'
      : 'No order facts or source snapshots are currently available for this dataset.')
    : `${fmtNumber(stats.eligible_order_count)} of ${fmtNumber(stats.order_count)} orders qualify for eligible item order value. ${top ? `${top.category} currently leads recorded category value at ${fmtMoney(top.order_value,currency)}.` : ''}`;
  const recency = workflow.latest_run?.finished_at ? ` Latest source pipeline finished ${new Date(workflow.latest_run.finished_at).toLocaleString()}.` : ' No source-specific pipeline run is recorded.';
  $('quick-read').innerHTML = `<span class="quick-read-mark">↗</span><div><span class="toolbar-kicker">QUICK READ · RULE-BASED</span><h3>${esc(finding)}</h3><p>${esc(recency.trim())} These figures describe the selected source and are not causal explanations or forecasts.</p></div>`;
}
function drawWorkflow(payload, stats, currency) {
  const flow = payload.workflow || {}, run = flow.latest_run;
  const name = source === 'AUTOINSIGHT_SYNTHETIC' ? 'Live simulated AutoInsight Market orders.' :
    'Pre-generated synthetic historical orders.';
  $('workflow-source-copy').textContent = `${name} Currency: ${currency}. Sources remain separate.`;
  $('workflow-source-metric').textContent = fmtNumber(stats.order_count);
  $('workflow-raw-metric').textContent = fmtNumber(flow.raw_order_snapshots);
  $('workflow-coverage-metric').textContent = flow.snapshot_coverage_pct === null ? '—' : `${Number(flow.snapshot_coverage_pct).toFixed(1)}%`;
  $('workflow-coverage-caption').textContent = `${fmtNumber(flow.recorded_quality_issue_events)} quality issue event(s) in history`;
  $('workflow-validate-state').textContent = flow.facts_without_snapshot || flow.snapshots_without_fact ? 'REVIEW' : 'MATCHED';
  if (run) {
    $('workflow-clean-metric').textContent = `${fmtNumber(run.records_read)} read · ${fmtNumber(run.records_rejected)} rejected`;
    $('workflow-clean-caption').textContent = `${run.status.toUpperCase()} · ${fmtNumber(run.records_loaded)} new · ${fmtNumber(run.records_updated)} updated`;
    $('workflow-clean-state').textContent = run.status === 'success' ? 'COMPLETE' : run.status.toUpperCase();
  } else {
    $('workflow-clean-metric').textContent = 'No run recorded';
    $('workflow-clean-caption').textContent = 'No source-specific pipeline execution is available';
    $('workflow-clean-state').textContent = 'WAITING';
  }
}
function renderReport(report) {
  currentReport = report;
  $('download-report-button').disabled = false;
  const k = report.kpis, currency = report.source.currency_code;
  $('report-preview').innerHTML = `<div class="report-sheet-header"><div><span class="toolbar-kicker">${esc(report.report_name)}</span><h3>${esc(report.source.source_id.replaceAll('_',' '))}</h3><p>${esc(report.period.start_date)} — ${esc(report.period.end_date)} · ${esc(report.source.data_classification)} · ${esc(currency)}</p></div><span class="report-generated">Generated ${new Date(report.generated_at).toLocaleString()}</span></div><div class="report-kpi-row"><article><small>Orders</small><b>${fmtNumber(k.orders)}</b></article><article><small>Eligible item order value</small><b>${esc(fmtMoney(k.eligible_item_order_value,currency))}</b></article><article><small>Average order value</small><b>${esc(fmtMoney(k.average_order_value,currency))}</b></article><article><small>Cancellation rate</small><b>${Number(k.cancellation_rate_pct).toFixed(1)}%</b></article></div><div class="report-detail-grid"><section><h4>Business observations</h4>${(report.business_observations||[]).map(item=>`<p class="report-observation"><i>•</i>${esc(item)}</p>`).join('')}</section><section><h4>Top categories</h4>${(report.top_categories||[]).slice(0,5).map(item=>`<p class="report-observation"><i>↗</i>${esc(item.category)} <b>${esc(fmtMoney(item.eligible_item_order_value,currency))}</b></p>`).join('')||'<p class="muted">No category totals in this period.</p>'}</section></div><div class="report-limitations"><b>Read with care</b><p>${(report.limitations||[]).map(esc).join(' ')}</p></div>`;
}
async function loadPublicDashboard() {
  $('public-refresh-button').disabled = true;
  $('public-refresh-button').textContent = 'Refreshing…';
  try {
    const payload = await getJson(`/api/analytics/dashboard?source_id=${encodeURIComponent(source)}`);
    const stats = payload.sources.find(row => row.source_id === source) || {};
    const currency = stats.currency_code || 'INR';
    drawKpis(stats, currency, payload.workflow || {});
    drawTrends(payload.trends, currency);
    drawCategories(payload.categories, currency);
    drawQuickRead(stats, payload.categories || [], payload.workflow || {}, currency);
    drawWorkflow(payload, stats, currency);
    $('public-source-description').textContent = source === 'AUTOINSIGHT_HISTORICAL'
        ? 'Pre-generated synthetic historical transactions · INR · not live activity.'
        : 'Live simulated marketplace activity · INR · fictional transactions.';
    const sourceRefresh = payload.workflow?.latest_run?.finished_at;
    $('public-refresh-label').textContent = sourceRefresh
      ? `Latest ${source === 'AUTOINSIGHT_HISTORICAL' ? 'historical seed' : 'marketplace pipeline'} run: ${new Date(sourceRefresh).toLocaleString()}`
      : 'No source-specific processing run has been recorded yet.';
  } catch (error) {
    $('public-kpi-grid').innerHTML = `<article class="decision-kpi kpi-coral">Analytics temporarily unavailable: ${esc(error.message)}</article>`;
    $('public-toast').textContent = error.message;
    $('public-toast').classList.add('show');
  } finally {
    $('public-refresh-button').disabled = false;
    $('public-refresh-button').textContent = '↻ Refresh data';
  }
}
async function generateReport() {
  const start = $('report-start').value, end = $('report-end').value;
  if (start && end && start > end) { $('public-toast').textContent = 'Start date must be on or before end date.'; $('public-toast').classList.add('show'); return; }
  if (start && end && (Date.parse(`${end}T00:00:00Z`) - Date.parse(`${start}T00:00:00Z`)) / 86400000 > 365) {
    $('public-toast').textContent = 'Choose a date range no longer than 366 days.'; $('public-toast').classList.add('show'); return;
  }
  const button = $('generate-report-button'); button.disabled = true; button.textContent = 'Building report…';
  $('download-report-button').disabled = true;
  try { renderReport(await getJson(`/api/analytics/reports/business?${reportQuery()}`)); }
  catch (error) { $('public-toast').textContent = error.message; $('public-toast').classList.add('show'); }
  finally { button.disabled = false; button.textContent = 'Generate report'; }
}
async function downloadReport() {
  if (!currentReport) return;
  const button = $('download-report-button'); button.disabled = true;
  try {
    const response = await fetch(`/api/analytics/reports/business.csv?${reportQuery()}`, {headers:{'Accept':'text/csv'}});
    if (!response.ok) { const body = await response.json().catch(() => ({detail:'Report download failed'})); throw new Error(body.detail || 'Report download failed'); }
    const blob = await response.blob(), url = URL.createObjectURL(blob), link = document.createElement('a');
    link.href = url; link.download = `autoinsight_${source.toLowerCase()}_${currentReport.period.start_date}_${currentReport.period.end_date}.csv`;
    document.body.appendChild(link); link.click(); link.remove(); URL.revokeObjectURL(url);
  } catch (error) { $('public-toast').textContent = error.message; $('public-toast').classList.add('show'); }
  finally { button.disabled = false; }
}
function resetReport() {
  currentReport = null; $('download-report-button').disabled = true;
  $('report-preview').innerHTML = '<div class="report-empty"><span>✳</span><h3>Your report will appear here.</h3><p>Choose a date range and generate a source-specific summary.</p></div>';
}
function setDateDefaults() {
  const end = new Date(), start = new Date(); start.setDate(start.getDate() - 365);
  const iso = date => `${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}-${String(date.getDate()).padStart(2,'0')}`;
  $('report-start').value = iso(start); $('report-end').value = iso(end);
}
$('public-source-select').addEventListener('change', event => { source = event.target.value; resetReport(); loadPublicDashboard(); });
$('public-refresh-button').addEventListener('click', loadPublicDashboard);
$('generate-report-button').addEventListener('click', generateReport);
$('download-report-button').addEventListener('click', downloadReport);
document.querySelectorAll('[data-public-tab]').forEach(button => button.addEventListener('click', () => setTab(button.dataset.publicTab)));
document.querySelectorAll('[data-open-view]').forEach(button => button.addEventListener('click', () => setTab(button.dataset.openView)));
for (const id of ['report-start','report-end']) $(id).addEventListener('change', resetReport);
setDateDefaults();
loadPublicDashboard();
