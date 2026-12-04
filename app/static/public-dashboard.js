'use strict';
const $ = id => document.getElementById(id);
const fmtNumber = value => new Intl.NumberFormat('en-IN').format(Number(value || 0));
const fmtMoney = (value, currency) => new Intl.NumberFormat(currency === 'BRL' ? 'pt-BR' : 'en-IN', {
  style: 'currency', currency, maximumFractionDigits: 2, minimumFractionDigits: 2
}).format(Number(value || 0));
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let source = 'AUTOINSIGHT_SYNTHETIC';
let refreshTimer = null;
async function getJson(path) {
  const response = await fetch(path, {headers:{'Accept':'application/json'}});
  const body = await response.json().catch(() => ({detail:'Unexpected server response'}));
  if (!response.ok) throw new Error(body.detail || `Request failed (${response.status})`);
  return body;
}
function kpi(label, value, caption) {
  return `<article class="kpi-card"><div class="kpi-label">${esc(label)}</div><div class="kpi-value">${value}</div><div class="kpi-caption">${esc(caption)}</div></article>`;
}
function drawTrends(data, currency) {
  const el = $('public-trend-chart');
  if (!data.labels?.length) { el.innerHTML = '<div class="empty-chart">No analytical facts have been published for this source yet.</div>'; return; }
  const maxValue = Math.max(1, ...data.order_value.map(Number));
  const maxOrders = Math.max(1, ...data.orders.map(Number));
  el.innerHTML = data.labels.map((label, i) => {
    const valueHeight = Math.max(2, Number(data.order_value[i] || 0) / maxValue * 100);
    const orderHeight = Math.max(2, Number(data.orders[i] || 0) / maxOrders * 100);
    return `<div class="chart-column" title="${esc(label)} · ${fmtNumber(data.orders[i])} orders · ${esc(fmtMoney(data.order_value[i], currency))}"><div class="chart-bars"><div class="chart-bar" style="height:${orderHeight.toFixed(1)}%"></div><div class="chart-bar value" style="height:${valueHeight.toFixed(1)}%"></div></div><span class="chart-label">${esc(label)}</span></div>`;
  }).join('');
}
function drawCategories(rows, currency) {
  const el = $('public-category-chart');
  if (!rows.length) { el.innerHTML = '<p class="muted">No category facts are available for this source yet.</p>'; return; }
  const max = Math.max(1, ...rows.map(x => Number(x.order_value || 0)));
  el.innerHTML = rows.slice(0, 8).map(row => {
    const width = Math.max(0, Number(row.order_value || 0) / max * 100);
    return `<div class="category-row"><span>${esc(row.category)}</span><b>${esc(fmtMoney(row.order_value, currency))}</b><div class="category-track"><div class="category-fill" style="width:${width.toFixed(1)}%"></div></div></div>`;
  }).join('');
}
async function loadPublicDashboard() {
  $('public-refresh-button').disabled = true;
  try {
    const overview = await getJson(`/api/analytics/dashboard?source_id=${encodeURIComponent(source)}`);
    const trend = overview.trends;
    const categories = overview.categories;
    const stats = overview.sources.find(x => x.source_id === source) || {};
    const currency = stats.currency_code || (source === 'OLIST_HISTORICAL' ? 'BRL' : 'INR');
    $('public-kpi-grid').innerHTML =
      kpi('Eligible item order value', fmtMoney(stats.order_value, currency), 'Excludes cancelled and payment-failed orders') +
      kpi('Orders', fmtNumber(stats.order_count), 'Distinct analytical order facts') +
      kpi('Average order value', fmtMoney(stats.average_order_value, currency), 'Eligible value ÷ eligible order count') +
      kpi('Unique customers', fmtNumber(stats.unique_customers), 'Distinct non-null customer keys');
    drawTrends(trend, currency);
    drawCategories(categories, currency);
    $('public-source-description').textContent = source === 'AUTOINSIGHT_HISTORICAL' ? 'Pre-generated synthetic historical activity · INR · not live transactions.' : (source === 'OLIST_HISTORICAL'
      ? 'Historical anonymised Brazilian marketplace transactions · 2016–2018 · BRL.'
      : 'Live simulated AutoInsight Market transactions · INR.');
    $('public-refresh-label').textContent = overview.last_successful_refresh
      ? `Latest successful pipeline refresh: ${new Date(overview.last_successful_refresh).toLocaleString()}`
      : 'No successful pipeline refresh has been recorded yet.';
  } catch (error) {
    $('public-kpi-grid').innerHTML = `<div class="kpi-card">Analytics temporarily unavailable: ${esc(error.message)}</div>`;
    $('public-toast').textContent = error.message;
    $('public-toast').classList.add('show');
    clearTimeout(refreshTimer);
    refreshTimer = setTimeout(() => $('public-toast').classList.remove('show'), 3200);
  } finally {
    $('public-refresh-button').disabled = false;
  }
}
$('public-source-select').addEventListener('change', event => { source = event.target.value; loadPublicDashboard(); });
$('public-refresh-button').addEventListener('click', loadPublicDashboard);
document.querySelectorAll('[data-public-tab]').forEach(btn=>btn.addEventListener('click',()=>{const selected=btn.dataset.publicTab;document.querySelectorAll('[data-public-tab]').forEach(x=>{const active=x===btn;x.classList.toggle('active',active);x.setAttribute('aria-selected',String(active));});document.querySelectorAll('[data-public-view]').forEach(x=>x.classList.toggle('analytics-view-hidden',x.dataset.publicView!==selected));}));

loadPublicDashboard();
document.addEventListener('visibilitychange', () => { if (!document.hidden) loadPublicDashboard(); });
