const $ = id => document.getElementById(id);
const moneyFor = (v,currency='INR') => new Intl.NumberFormat(currency==='BRL'?'pt-BR':'en-IN',{style:'currency',currency,minimumFractionDigits:2,maximumFractionDigits:2}).format(Number(v||0));
const money = v => moneyFor(v,source==='OLIST_HISTORICAL'?'BRL':'INR');
const moneyINR = v => moneyFor(v,'INR');
const number = v => new Intl.NumberFormat('en-IN').format(Number(v||0));
const esc = v => String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let managementTab='orders';
let managementData={orders:[],products:[],sellers:[],customers:[],payments:[],categories:[]};
let token=localStorage.getItem('ai_admin_token');
let source=$('source-select')?.value||'AUTOINSIGHT_SYNTHETIC';
const api=async(path,options={})=>{const headers={'Content-Type':'application/json',...(options.headers||{})};if(token)headers.Authorization=`Bearer ${token}`;const r=await fetch(path,{...options,headers});const data=await r.json().catch(()=>({detail:`Server returned a non-JSON response (HTTP ${r.status}). The service may be restarting or temporarily unavailable.`}));if(!r.ok)throw new Error(data.detail||`Request failed (${r.status})`);return data;};
function message(id,text,isError=false){$(id).textContent=text;$(id).classList.toggle('error',isError);}
function toast(text){$('toast').textContent=text;$('toast').classList.add('show');setTimeout(()=>$('toast').classList.remove('show'),2300);}
function kpi(label,value,caption){return `<div class="kpi-card"><div class="kpi-label">${label}</div><div class="kpi-value">${value}</div><div class="kpi-caption">${caption}</div></div>`;}
function drawTrends(data){
  const el=$('trend-chart');if(!data.labels.length){el.innerHTML='<div class="empty-chart">No analytical facts yet. Run the pipeline after creating orders.</div>';return;}
  const maxOrder=Math.max(1,...data.orders),maxValue=Math.max(1,...data.order_value);
  el.innerHTML=data.labels.map((label,i)=>{const h1=Math.max(3,data.orders[i]/maxOrder*100),h2=Math.max(3,data.order_value[i]/maxValue*100);return `<div class="chart-column"><div class="chart-bars"><div class="chart-bar" style="height:${h1}%" title="${number(data.orders[i])} orders"></div><div class="chart-bar value" style="height:${h2}%" title="${money(data.order_value[i])}"></div></div><div class="chart-label">${esc(label.slice(2))}</div></div>`;}).join('')+'';
  el.parentElement.querySelectorAll('.chart-legend').forEach(x=>x.remove());el.insertAdjacentHTML('afterend','<div class="chart-legend"><span><i class="legend-swatch light"></i>Orders (relative)</span><span><i class="legend-swatch"></i>Order value (relative)</span></div>');
}
function drawCategories(rows){const el=$('category-chart');if(!rows.length){el.innerHTML='<p class="empty-chart">Category results appear after the first ETL run.</p>';return;}const max=Math.max(1,...rows.map(x=>x.order_value));el.innerHTML=rows.slice(0,8).map(x=>`<div class="category-row"><span>${esc(x.category.replaceAll('_',' '))}</span><b>${money(x.order_value)}</b><div class="category-track"><div class="category-fill" style="width:${Math.max(2,x.order_value/max*100)}%"></div></div></div>`).join('');}
function drawRuns(rows){$('pipeline-table').innerHTML=rows.length?rows.map(x=>`<tr><td>#${x.id}</td><td>${esc(String(x.run_type).replaceAll('_',' '))}</td><td><span class="status-pill ${x.status==='failed'?'failed':''}">${esc(x.status)}</span></td><td>${number(x.records_read)}</td><td>${number(x.records_loaded)}</td><td>${number(x.records_updated||0)}</td><td>${number(x.records_rejected)}</td><td>${number(x.duplicates_skipped||0)}</td><td>${Number(x.duration_seconds||0).toFixed(2)}s</td></tr>`).join(''):'<tr><td colspan="9">No pipeline executions yet. Use “Run pipeline now”.</td></tr>';}
function drawMonitoring(monitoring){
  const el=$('monitoring-alerts');
  $('monitoring-window').textContent=`LAST ${number(monitoring?.window_hours||24)} HOURS`;
  $('monitoring-delivery-note').textContent=monitoring?.delivery||'Alerts are evaluated on dashboard refresh.';
  const alerts=monitoring?.alerts||[];
  el.innerHTML=alerts.length?alerts.map(a=>`<div class="quality-item"><b>${esc(a.severity.toUpperCase())} · ${esc(a.title)}</b><p>${esc(a.message)}</p><small>${esc(a.code)} · Threshold: ${number(a.threshold)}</small></div>`).join(''):'<div class="quality-item"><b>No active monitoring alerts</b><p>Current pipeline and quality history are within the configured thresholds.</p></div>';
}
function drawDataProfile(profile){
  if(!profile)return;
  const metrics=[['Orders inspected',profile.orders_inspected],['Orders without items',profile.orders_without_line_items],['Negative order totals',profile.orders_with_negative_total],['Orders without payment record',profile.orders_without_payment_record],['Failed payments',profile.failed_payment_records],['Products without inventory',profile.products_without_inventory_record]];
  $('data-profile-grid').innerHTML=metrics.map(([label,value])=>kpi(esc(label),number(value),'Current operational records')).join('');
  $('data-profile-checks').innerHTML=(profile.checks||[]).map(x=>`<div class="quality-item"><b>${esc(x.name)} · ${esc(x.status.toUpperCase())}</b><p>${number(x.affected_rows)} affected row(s)</p></div>`).join('');
  $('data-profile-note').textContent=profile.method_note||'';
}
function drawAnalystBriefing(briefing){
  if(!briefing)return;
  $('analyst-headline').textContent=briefing.headline||'No business summary is available.';
  $('analyst-observations').innerHTML=(briefing.observations||[]).map(x=>`<div class="quality-item"><p>${esc(x)}</p></div>`).join('')||'<p class="muted">No observations yet.</p>';
  $('analyst-actions').innerHTML=(briefing.recommended_actions||[]).map(x=>`<div class="quality-item"><p>${esc(x)}</p></div>`).join('')||'<p class="muted">No actions suggested.</p>';
  $('analyst-limitations').textContent=(briefing.limitations||[]).join(' ');
}
function drawQuality(rows){const el=$('quality-list');el.innerHTML=rows.length?rows.map(x=>`<div class="quality-item"><b>${esc(x.rule_code)} · ${esc(x.severity)}</b><p>${esc(x.details)}${x.record_key?` (${esc(x.record_key)})`:''}</p></div>`).join(''):'<p class="muted">No quality incidents recorded in recent runs.</p>';}

function drawQualitySummary(summary){
  const el=$('quality-summary');
  const severities=Object.entries(summary?.by_severity||{}).sort((a,b)=>b[1]-a[1]);
  const rules=(summary?.by_rule||[]).slice(0,6);
  el.innerHTML=`<div class="quality-item"><b>${number(summary?.total_issues||0)} recorded issue events</b><p>${number(summary?.displayed_recent_issue_count||0)} recent details shown below.</p></div>${severities.map(([severity,count])=>`<div class="quality-item"><b>${esc(severity)} · ${number(count)}</b></div>`).join('')}${rules.length?'<p class="muted">Most frequent rules</p>'+rules.map(x=>`<div class="quality-item"><b>${esc(x.rule_code)}</b><p>${esc(x.source_id)} · ${esc(x.severity)} · ${number(x.count)} event(s)</p></div>`).join(''):'<p class="muted">No quality rules have been recorded.</p>'}`;
}
function drawLineage(rows){
  $('lineage-table').innerHTML=rows.length?rows.map(x=>`<tr><td>${esc(x.source_id)}</td><td>${number(x.raw_order_snapshots)}</td><td>${number(x.analytics_facts)}</td><td>${number(x.facts_without_raw_snapshot)}</td><td>${number(x.raw_snapshots_without_fact)}</td><td>${x.coverage_percent===null?'—':`${Number(x.coverage_percent).toFixed(2)}%`}</td></tr>`).join(''):'<tr><td colspan="6">No source snapshots or analytical facts yet.</td></tr>';
}

function drawStudio(bundle){
  const profile=bundle.data_profile||{}, ops=bundle.operations||{}, runs=ops.pipeline_runs||[];
  const latest=runs[0], checks=profile.checks||[], failedChecks=checks.filter(x=>x.status!=='pass').length;
  const issues=ops.quality_summary?.total_issues||0;
  $('studio-profile-state').textContent=profile.orders_inspected===undefined?'WAITING':(failedChecks?'REVIEW':'READY');
  $('studio-profile-result').textContent=profile.orders_inspected===undefined?'Profile did not load.':`${number(profile.orders_inspected)} orders · ${number(profile.products_inspected)} products checked`;
  $('studio-pipeline-state').textContent=latest?(latest.status==='success'?'CURRENT':latest.status.toUpperCase()):'READY';
  $('studio-pipeline-result').textContent=latest?`Run #${latest.id} · ${number(latest.records_read)} read · ${number(latest.records_loaded)} new · ${number(latest.records_updated||0)} updated`: 'No pipeline history is available yet.';
  $('studio-quality-state').textContent=failedChecks||issues?'REVIEW':'READY';
  $('studio-quality-result').textContent=`${number(failedChecks)} operational checks need review · ${number(issues)} issue events recorded`;
  $('studio-report-state').textContent=currentBusinessReport?'COMPLETE':'READY';
  $('studio-report-result').textContent=currentBusinessReport?`${currentBusinessReport.source.source_id} · ${currentBusinessReport.period.start_date} to ${currentBusinessReport.period.end_date}`:'Report runs on request; no report history is stored.';
  $('studio-source-note').textContent=`Selected source: ${source.replaceAll('_',' ')} · ${source==='OLIST_HISTORICAL'?'legacy BRL archive':'INR AutoInsight dataset'}.`;
}

let currentBusinessReport=null;
function reportQuery(){
  const params=new URLSearchParams({source_id:source});
  if($('report-start').value)params.set('start_date',$('report-start').value);
  if($('report-end').value)params.set('end_date',$('report-end').value);
  return params.toString();
}
function drawBusinessReport(report){
  currentBusinessReport=report;
  $('download-report-button').disabled=false;
  const k=report.kpis,currency=report.source.currency_code;
  $('report-preview').innerHTML=`<div class="quality-item"><b>${esc(report.source.source_id)} · ${esc(report.period.start_date)} to ${esc(report.period.end_date)}</b><p>${esc(report.source.data_classification)} · ${esc(currency)}</p></div><div class="quality-item"><b>${number(k.orders)} orders · ${number(k.eligible_orders)} eligible</b><p>${moneyFor(k.eligible_item_order_value,currency)} eligible item order value · ${moneyFor(k.average_order_value,currency)} average order value</p></div><div class="quality-item"><b>${number(k.unique_customers)} customers · ${Number(k.cancellation_rate_pct).toFixed(2)}% cancellation rate</b><p>${number(k.quality_issue_events)} quality issue events · ${esc(JSON.stringify(k.pipeline_runs_by_status))} pipeline runs by status</p></div><p class="muted">Business observations</p>${report.business_observations.map(x=>`<div class="quality-item"><p>${esc(x)}</p></div>`).join('')}<p class="muted">${report.limitations.map(x=>esc(x)).join(' ')}</p>`;
}
$('generate-report-button').addEventListener('click',async()=>{
  const start=$('report-start').value,end=$('report-end').value;
  if(start&&end&&start>end){toast('Start date must be on or before end date.');return;}
  const b=$('generate-report-button');b.disabled=true;b.textContent='Generating…';
  try{const report=await api(`/api/admin/reports/business?${reportQuery()}`);drawBusinessReport(report);}
  catch(e){toast(e.message);}finally{b.disabled=false;b.textContent='Generate report';}
});
$('download-report-button').addEventListener('click',async()=>{
  if(!currentBusinessReport)return;
  const b=$('download-report-button');b.disabled=true;
  try{
    const response=await fetch(`/api/admin/reports/business.csv?${reportQuery()}`,{headers:{Authorization:`Bearer ${token}`}});
    if(!response.ok){const err=await response.json().catch(()=>({detail:'Report download failed'}));throw new Error(err.detail||'Report download failed');}
    const blob=await response.blob(),url=URL.createObjectURL(blob),a=document.createElement('a');
    a.href=url;a.download=`autoinsight_business_report_${source.toLowerCase()}_${currentBusinessReport.period.start_date}_${currentBusinessReport.period.end_date}.csv`;
    document.body.appendChild(a);a.click();a.remove();URL.revokeObjectURL(url);
  }catch(e){toast(e.message);}finally{b.disabled=false;}
});


async function loadOlistArchive(){const rows=await api('/api/admin/olist/source-files');const total=rows.reduce((n,x)=>n+Number(x.compressed_size_bytes||0),0);$('olist-archive-status').innerHTML=rows.length?`<b>${number(rows.length)} source CSV files stored in PostgreSQL</b><br>${number(total)} compressed bytes · ${rows.map(x=>esc(x.file_name)).join(', ')}`:'No Olist source archive is stored in this database yet. Run the local acquisition/profile/Neon import script after configuring Kaggle and Neon access.';}

async function loadDashboard(){
  const refreshButton=$('refresh-button');
  if(refreshButton){refreshButton.disabled=true;refreshButton.textContent='Refreshing…';}
  try{
    const bundle=await api(`/api/admin/dashboard?source_id=${encodeURIComponent(source)}`);const ov=bundle;const trend=bundle.trends;const cats=bundle.categories;const ops=bundle.operations;
    const stats=ov.sources.find(x=>x.source_id===source)||{order_count:0,order_value:0,average_order_value:0,unique_customers:0,cancelled_orders:0,cancellation_rate:0};
    $('kpi-grid').innerHTML=kpi('Eligible item order value',moneyFor(stats.order_value,stats.currency_code||'INR'),'Excludes cancelled and payment-failed orders')+kpi('Orders',number(stats.order_count),'Distinct order records loaded')+kpi('Average order value',moneyFor(stats.average_order_value,stats.currency_code||'INR'),'Eligible item order value ÷ eligible order count')+kpi('Unique customers',number(stats.unique_customers),'Distinct customer identifiers');
    $('refresh-label').textContent=ov.last_successful_refresh?`Last successful refresh: ${new Date(ov.last_successful_refresh).toLocaleString()}`:'No successful refresh yet — create transactions and run the pipeline.';
    $('source-description').textContent=source==='AUTOINSIGHT_HISTORICAL'?'Pre-generated synthetic historical activity · INR · clearly labelled simulation.':(source==='OLIST_HISTORICAL'?'Retired legacy Olist archive · BRL.':'Live simulated AutoInsight Market activity · INR.');
    drawTrends(trend);drawCategories(cats);drawDataProfile(bundle.data_profile);drawAnalystBriefing(bundle.analyst_briefing);drawRuns(ops.pipeline_runs);drawMonitoring(ops.monitoring);drawQuality(ops.quality_issues);drawQualitySummary(ops.quality_summary);drawLineage(ops.lineage_reconciliation);drawStudio(bundle);drawSimulator({});await loadManagement();
  }catch(e){toast(e.message);message('refresh-label',`Refresh failed: ${e.message}`,true);if(e.message.toLowerCase().includes('authentication')||e.message.toLowerCase().includes('token')||e.message.toLowerCase().includes('unauthorized')){token=null;localStorage.removeItem('ai_admin_token');showLogin();}}finally{if(refreshButton){refreshButton.disabled=false;refreshButton.textContent='↻ Refresh view';}}
}
function drawSimulator(s){if($('simulator-state'))$('simulator-state').textContent='Manual batch mode';if($('simulator-last-tick'))$('simulator-last-tick').textContent='No background transaction generator is running.';}
function showLogin(){ $('admin-login').classList.remove('hidden');$('dashboard-app').classList.add('hidden'); }
function showApp(){ $('admin-login').classList.add('hidden');$('dashboard-app').classList.remove('hidden'); }
$('admin-login-form').addEventListener('submit',async e=>{e.preventDefault();const f=new FormData(e.currentTarget);try{const data=await api('/api/auth/login',{method:'POST',body:JSON.stringify({email:f.get('email'),password:f.get('password')})});if(!data.user.is_admin)throw new Error('This account does not have administrator access.');token=data.access_token;localStorage.setItem('ai_admin_token',token);showApp();await loadDashboard();}catch(err){message('admin-login-message',err.message,true);}});
$('logout-button').addEventListener('click',()=>{token=null;localStorage.removeItem('ai_admin_token');showLogin();});
$('refresh-button').addEventListener('click',loadDashboard);
$('source-select').addEventListener('change',e=>{source=e.target.value;currentBusinessReport=null;$('download-report-button').disabled=true;loadDashboard();});
$('run-pipeline-button').addEventListener('click',async()=>{const b=$('run-pipeline-button');b.disabled=true;b.textContent='Running…';try{const r=await api('/api/admin/pipeline/run',{method:'POST'});toast(`Pipeline complete · ${number(r.records_loaded)} records loaded`);await loadDashboard();}catch(e){toast(e.message);}finally{b.disabled=false;b.textContent='Run pipeline now';}});
$('studio-run-pipeline').addEventListener('click',async()=>{const b=$('studio-run-pipeline');b.disabled=true;b.textContent='Processing bounded batch…';try{const r=await api('/api/admin/pipeline/run',{method:'POST'});toast(`Pipeline complete · ${number(r.records_loaded)} new records`);await loadDashboard();}catch(e){toast(e.message);}finally{b.disabled=false;b.textContent='Run incremental pipeline';}});
document.querySelectorAll('[data-studio-action]').forEach(button=>button.addEventListener('click',()=>{
  const target=button.dataset.studioAction;
  document.querySelector(`[data-analytics-tab="${target}"]`)?.click();
}));
$('generate-batch-button').addEventListener('click',async()=>{const b=$('generate-batch-button');b.disabled=true;b.textContent='Generating…';try{const r=await api('/api/admin/simulator/batch',{method:'POST',body:JSON.stringify({count:Number($('batch-count').value),period:$('batch-period').value,period_start:$('batch-period-start').value||null,payment_failure_rate:Number($('failure-rate').value),cancellation_rate:Number($('cancellation-rate').value)})});message('simulator-message',`Created ${r.created} synthetic transactions for the ${r.period} period · ${r.payment_failed} payment failures · ${r.cancelled} cancellations. Run ETL to load the new records.`);toast('Manual synthetic batch committed.');await loadDashboard();}catch(e){message('simulator-message',e.message,true);}finally{b.disabled=false;b.textContent='Generate batch';}});
$('run-scenario-button').addEventListener('click',async()=>{const b=$('run-scenario-button');b.disabled=true;b.textContent='Running…';try{const r=await api('/api/admin/simulator/scenario',{method:'POST',body:JSON.stringify({scenario:$('scenario-select').value,volume:Number($('scenario-volume').value)})});message('simulator-message',`Scenario ${r.scenario} completed. ${r.note||r.action||''}`);await loadDashboard();}catch(e){message('simulator-message',e.message,true);}finally{b.disabled=false;b.textContent='Run scenario';}});

async function loadManagement(){
  // Serialize management fetches to avoid six concurrent DB-backed requests
  // competing for memory on the 512 MB Render instance.
  const orders=await api('/api/admin/orders');
  const products=await api('/api/admin/products');
  const sellers=await api('/api/admin/sellers');
  const customers=await api('/api/admin/customers');
  const payments=await api('/api/admin/payments');
  const categories=await api('/api/categories');
  managementData={orders,products,sellers,customers,payments,categories};renderManagement();
}
function managementTable(head,rows){return `<div class="table-wrap"><table><thead><tr>${head.map(x=>`<th>${x}</th>`).join('')}</tr></thead><tbody>${rows||'<tr><td colspan="8">No records available.</td></tr>'}</tbody></table></div>`;}
function renderManagement(){
  document.querySelectorAll('[data-admin-tab]').forEach(x=>x.classList.toggle('active',x.dataset.adminTab===managementTab));
  const el=$('management-content');
  if(managementTab==='orders'){
    const rows=managementData.orders.map(o=>{const next={paid:'processing',processing:'shipped',shipped:'delivered'}[o.status];return `<tr><td><b>${esc(o.order_code)}</b><small class="admin-subline">${esc(o.customer_name)} · ${esc(o.customer_email)}</small></td><td>${new Date(o.created_at).toLocaleString()}</td><td><span class="status-pill ${o.status==='payment_failed'||o.status==='cancelled'?'failed':''}">${esc(o.status.replaceAll('_',' '))}</span></td><td>${moneyINR(o.total_amount)}</td><td>${o.items.length} line(s)</td><td>${next?`<button class="secondary-button tiny-button" data-advance-order="${o.id}" data-next-status="${next}">Advance → ${next}</button>`:'—'}</td></tr>`;}).join('');
    el.innerHTML=managementTable(['Order & customer','Created','Status','Order value','Items','Lifecycle'],rows);
  }else if(managementTab==='products'){
    const rows=managementData.products.map(p=>`<tr><td><b>${esc(p.name)}</b><small class="admin-subline">${esc(p.sku)} · ${esc(p.category)} · ${esc(p.seller)}</small></td><td><input class="admin-number" id="price-${p.id}" type="number" min="1" step="0.01" value="${p.price}"></td><td><input class="admin-number" id="stock-${p.id}" type="number" min="0" step="1" value="${p.stock}"></td><td><input class="admin-number" id="reorder-${p.id}" type="number" min="0" step="1" value="${p.reorder_level??5}"></td><td><span class="status-pill ${p.is_active?'':'failed'}">${p.is_active?'Active':'Inactive'}</span></td><td><button class="secondary-button tiny-button" data-save-product="${p.id}">Save</button> <button class="text-button tiny-button" data-toggle-product="${p.id}" data-active="${p.is_active?'1':'0'}">${p.is_active?'Deactivate':'Activate'}</button></td></tr>`).join('');
    const categories=managementData.categories.map(c=>`<option value="${c.id}">${esc(c.name)}</option>`).join('');
    const sellers=managementData.sellers.filter(x=>x.is_active).map(x=>`<option value="${x.id}">${esc(x.seller_name)}</option>`).join('');
    el.innerHTML=`<form id="create-product-form" class="admin-create-form"><div class="admin-form-heading"><b>Add catalogue product</b><span>New product and stock record</span></div><input name="sku" placeholder="SKU (e.g. AUTO-NEW-01)" required minlength="3"><input name="name" placeholder="Product name" required minlength="2"><input name="price" type="number" min="1" step="0.01" placeholder="Price (INR-like)" required><input name="stock" type="number" min="0" step="1" placeholder="Opening stock" required><select name="category_id" required>${categories}</select><select name="seller_id" required>${sellers}</select><button class="primary-button">Add product</button></form>${managementTable(['Product','Price (₹)','Available stock','Reorder level','Status','Actions'],rows)}`;
    $('create-product-form').addEventListener('submit',async e=>{e.preventDefault();const f=new FormData(e.currentTarget);try{const payload={sku:f.get('sku'),name:f.get('name'),description:'Admin-created AutoInsight Market catalogue item',price:Number(f.get('price')),stock:Number(f.get('stock')),category_id:Number(f.get('category_id')),seller_id:Number(f.get('seller_id'))};await api('/api/admin/products',{method:'POST',body:JSON.stringify(payload)});toast('Product created.');await loadManagement();}catch(err){toast(err.message);}});
  }else if(managementTab==='sellers'){
    const rows=managementData.sellers.map(s=>`<tr><td><b>${esc(s.seller_name)}</b><small class="admin-subline">${esc(s.seller_code)}</small></td><td>${esc(s.city)}, ${esc(s.state)}</td><td><span class="status-pill ${s.is_active?'':'failed'}">${s.is_active?'Active':'Inactive'}</span></td><td><button class="text-button tiny-button" data-toggle-seller="${s.id}" data-active="${s.is_active?'1':'0'}">${s.is_active?'Deactivate':'Activate'}</button></td></tr>`).join('');
    el.innerHTML=`<form id="create-seller-form" class="admin-create-form seller-create-form"><div class="admin-form-heading"><b>Register seller</b><span>Fictional marketplace seller</span></div><input name="seller_code" placeholder="Seller code" required><input name="seller_name" placeholder="Seller name" required><input name="city" placeholder="City" required><input name="state" placeholder="State" required><button class="primary-button">Add seller</button></form>${managementTable(['Seller','Location','Status','Actions'],rows)}`;
    $('create-seller-form').addEventListener('submit',async e=>{e.preventDefault();const f=new FormData(e.currentTarget);try{await api('/api/admin/sellers',{method:'POST',body:JSON.stringify(Object.fromEntries(f.entries()))});toast('Seller created.');await loadManagement();}catch(err){toast(err.message);}});
  }else if(managementTab==='customers'){
    const rows=managementData.customers.map(c=>`<tr><td><b>${esc(c.full_name)}</b><small class="admin-subline">${esc(c.email)}${c.is_admin?' · Administrator':''}</small></td><td>${esc(c.city)}, ${esc(c.state)}</td><td><span class="status-pill ${c.is_active?'':'failed'}">${c.is_active?'Active':'Inactive'}</span></td><td>${c.is_admin?'Protected role':`<button class="text-button tiny-button" data-toggle-customer="${c.id}" data-active="${c.is_active?'1':'0'}">${c.is_active?'Deactivate':'Activate'}</button>`}</td></tr>`).join('');
    el.innerHTML=managementTable(['Customer','Location','Status','Access'],rows);
  }else if(managementTab==='payments'){
    const rows=managementData.payments.map(p=>`<tr><td><b>${esc(p.payment_reference)}</b><small class="admin-subline">${esc(p.order_code||'')}</small></td><td>${esc(p.method.replaceAll('_',' '))}</td><td>${moneyINR(p.amount)}</td><td><span class="status-pill ${p.status==='failed'?'failed':''}">${esc(p.status)}</span></td><td>${new Date(p.created_at).toLocaleString()}</td></tr>`).join('');
    el.innerHTML=managementTable(['Payment reference / order','Method','Amount (₹)','Outcome','Recorded'],rows);
  }
}
$('management-content').addEventListener('click',async e=>{
  const advance=e.target.closest('[data-advance-order]');
  const save=e.target.closest('[data-save-product]');
  const productToggle=e.target.closest('[data-toggle-product]');
  const sellerToggle=e.target.closest('[data-toggle-seller]');
  const customerToggle=e.target.closest('[data-toggle-customer]');
  try{
    if(advance){await api(`/api/admin/orders/${advance.dataset.advanceOrder}/advance?next_status=${advance.dataset.nextStatus}`,{method:'POST'});toast('Order lifecycle advanced.');}
    else if(save){const id=save.dataset.saveProduct;await api(`/api/admin/products/${id}`,{method:'PATCH',body:JSON.stringify({price:Number($(`price-${id}`).value)})});await api(`/api/admin/inventory/${id}`,{method:'PATCH',body:JSON.stringify({quantity_available:Number($(`stock-${id}`).value),reorder_level:Number($(`reorder-${id}`).value)})});toast('Product and inventory saved.');}
    else if(productToggle){const active=productToggle.dataset.active==='1';await api(`/api/admin/products/${productToggle.dataset.toggleProduct}`,{method:'PATCH',body:JSON.stringify({is_active:!active})});toast('Product status updated.');}
    else if(sellerToggle){const active=sellerToggle.dataset.active==='1';await api(`/api/admin/sellers/${sellerToggle.dataset.toggleSeller}`,{method:'PATCH',body:JSON.stringify({is_active:!active})});toast('Seller status updated.');}
    else if(customerToggle){const active=customerToggle.dataset.active==='1';await api(`/api/admin/customers/${customerToggle.dataset.toggleCustomer}/status`,{method:'PATCH',body:JSON.stringify({is_active:!active})});toast('Customer access updated.');}
    else return;
    await loadManagement();
  }catch(err){toast(err.message);}
});
document.querySelectorAll('[data-admin-tab]').forEach(btn=>btn.addEventListener('click',()=>{managementTab=btn.dataset.adminTab;renderManagement();}));
document.querySelectorAll('[data-analytics-tab]').forEach(btn=>btn.addEventListener('click',()=>{const selected=btn.dataset.analyticsTab;document.querySelectorAll('[data-analytics-tab]').forEach(x=>{const active=x===btn;x.classList.toggle('active',active);x.setAttribute('aria-selected',String(active));});document.querySelectorAll('[data-analytics-view]').forEach(x=>x.classList.toggle('analytics-view-hidden',x.dataset.analyticsView!==selected));}));


const reportEndDefault=new Date(),reportStartDefault=new Date();reportStartDefault.setDate(reportStartDefault.getDate()-29);
const isoDate=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
$('report-start').value=isoDate(reportStartDefault);$('report-end').value=isoDate(reportEndDefault);
$('report-start').addEventListener('change',()=>{currentBusinessReport=null;$('download-report-button').disabled=true;});
$('report-end').addEventListener('change',()=>{currentBusinessReport=null;$('download-report-button').disabled=true;});
if(token){showApp();loadDashboard().catch(()=>showLogin());}else showLogin();
setInterval(()=>{if(token&&!document.hidden&&!$('dashboard-app').classList.contains('hidden'))loadDashboard();},120000);
document.addEventListener('visibilitychange',()=>{if(token&&!document.hidden&&!$('dashboard-app').classList.contains('hidden'))loadDashboard();});

// Keep marketplace administration separate from the analytics workspace.
document.querySelectorAll('[data-workspace-tab]').forEach(btn=>btn.addEventListener('click',()=>{
  const selected=btn.dataset.workspaceTab;
  document.querySelectorAll('[data-workspace-tab]').forEach(x=>{const active=x===btn;x.classList.toggle('active',active);x.setAttribute('aria-selected',String(active));});
  $('analytics-workspace').classList.toggle('hidden',selected!=='analytics');
  $('management-workspace').classList.toggle('hidden',selected!=='management');
  if(selected==='management')renderManagement();
}));
