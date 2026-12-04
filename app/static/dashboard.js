'use strict';
const $ = id => document.getElementById(id);
const money = value => new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',minimumFractionDigits:2,maximumFractionDigits:2}).format(Number(value||0));
const number = value => new Intl.NumberFormat('en-IN').format(Number(value||0));
const esc = value => String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let token = localStorage.getItem('ai_admin_token');
let activeTab = 'orders';
const loadedTabs = new Set();
let managementData = {orders:[],products:[],sellers:[],customers:[],payments:[],categories:[]};
const api = async (path, options={}) => {
  const headers = {'Content-Type':'application/json',...(options.headers||{})};
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(path,{...options,headers});
  const body = await response.json().catch(()=>({detail:`Unexpected server response (HTTP ${response.status})`}));
  if (!response.ok) throw new Error(body.detail||`Request failed (${response.status})`);
  return body;
};
function toast(message) { $('toast').textContent=message; $('toast').classList.add('show'); window.setTimeout(()=>$('toast').classList.remove('show'),2600); }
function showLogin() { $('admin-login').classList.remove('hidden'); $('dashboard-app').classList.add('hidden'); }
function showApp() { $('admin-login').classList.add('hidden'); $('dashboard-app').classList.remove('hidden'); }
function drawMarketplaceSummary(summary) {
  const metrics = [
    ['Orders',summary.orders,'All recorded marketplace orders','stat-coral'],
    ['Open fulfilment',summary.open_orders,'Paid, processing or shipped','stat-blue'],
    ['Active sellers',summary.active_sellers,'Currently enabled seller accounts','stat-violet'],
    ['Active customers',summary.active_customers,'Non-administrator customer accounts','stat-gold'],
    ['Active products',summary.active_products,'Available catalogue items','stat-mint'],
    ['Low stock',summary.low_stock_products,'At or below reorder threshold','stat-rose']
  ];
  $('marketplace-overview-grid').innerHTML=metrics.map(([label,value,caption,color])=>`<article class="marketplace-stat ${color}"><span>${esc(label)}</span><strong>${number(value)}</strong><small>${esc(caption)}</small></article>`).join('');
}
function setBusy(button, busy, text) { button.disabled=busy; button.textContent=text; }
async function loadDashboard(loadList=true) {
  const refresh=$('refresh-button');
  if(refresh) setBusy(refresh,true,'Refreshing…');
  try {
    const summary=await api('/api/admin/marketplace/summary');
    drawMarketplaceSummary(summary);
    $('admin-refresh-label').textContent=`Operational snapshot refreshed ${new Date().toLocaleString()}.`;
    if(loadList) await loadManagementTab(activeTab,true);
  } catch(error) {
    toast(error.message);
    if(/unauthorized|token|authentication/i.test(error.message)) { token=null; localStorage.removeItem('ai_admin_token'); showLogin(); }
  } finally { if(refresh) setBusy(refresh,false,'↻ Refresh'); }
}
function managementTable(head, rows, empty='No records available.') {
  return `<div class="table-wrap"><table><thead><tr>${head.map(item=>`<th>${esc(item)}</th>`).join('')}</tr></thead><tbody>${rows||`<tr><td colspan="${head.length}">${esc(empty)}</td></tr>`}</tbody></table></div>`;
}
function updateTabButtons() {
  document.querySelectorAll('[data-admin-tab]').forEach(button=>{
    const active=button.dataset.adminTab===activeTab;
    button.classList.toggle('active',active); button.setAttribute('aria-selected',String(active));
  });
}
async function fetchTabData(tab) {
  if(tab==='orders') managementData.orders=await api('/api/admin/orders');
  if(tab==='products') {
    managementData.products=await api('/api/admin/products');
    managementData.categories=await api('/api/categories');
    managementData.sellers=await api('/api/admin/sellers');
  }
  if(tab==='sellers') managementData.sellers=await api('/api/admin/sellers');
  if(tab==='customers') managementData.customers=await api('/api/admin/customers');
  if(tab==='payments') managementData.payments=await api('/api/admin/payments');
  loadedTabs.add(tab);
}
async function loadManagementTab(tab=activeTab, force=false) {
  activeTab=tab; updateTabButtons();
  if(force||!loadedTabs.has(tab)) {
    $('management-content').innerHTML='<p class="muted">Loading marketplace records…</p>';
    try { await fetchTabData(tab); }
    catch(error) { $('management-content').innerHTML=`<p class="form-message error">${esc(error.message)}</p>`; return; }
  }
  renderManagement();
}
function renderManagement() {
  updateTabButtons();
  const el=$('management-content');
  if(activeTab==='orders') {
    const rows=managementData.orders.map(order=>{
      const next={paid:'processing',processing:'shipped',shipped:'delivered'}[order.status];
      const due=order.lifecycle_due_at?`<small class="admin-subline">Next stage eligible: ${new Date(order.lifecycle_due_at).toLocaleString()}</small>`:'';
      return `<tr><td><b>${esc(order.order_code)}</b><small class="admin-subline">${esc(order.customer_name)} · ${esc(order.customer_email)}</small></td><td>${new Date(order.created_at).toLocaleString()}</td><td><span class="status-pill ${order.status==='payment_failed'||order.status==='cancelled'?'failed':''}">${esc(order.status.replaceAll('_',' '))}</span></td><td>${money(order.total_amount)}</td><td>${order.items.length} line(s)</td><td>${next?`${due}<button class="secondary-button tiny-button" data-advance-order="${order.id}" data-next-status="${next}">Manual override → ${next}</button>`:'—'}</td></tr>`;
    }).join('');
    el.innerHTML=managementTable(['Order & customer','Created','Status','Order value','Items','Lifecycle'],rows,'No orders have been recorded yet.');
  } else if(activeTab==='products') {
    const rows=managementData.products.map(product=>`<tr><td><b>${esc(product.name)}</b><small class="admin-subline">${esc(product.sku)} · ${esc(product.category)} · ${esc(product.seller)}</small></td><td><input class="admin-number" id="price-${product.id}" type="number" min="1" step="0.01" value="${product.price}"></td><td><input class="admin-number" id="stock-${product.id}" type="number" min="0" step="1" value="${product.stock}"></td><td><input class="admin-number" id="reorder-${product.id}" type="number" min="0" step="1" value="${product.reorder_level??5}"></td><td><select class="admin-number" id="product-profile-${product.id}" aria-label="Fulfilment profile for ${esc(product.name)}"><option value="standard" ${product.fulfillment_profile==='standard'?'selected':''}>Standard</option><option value="fragile" ${product.fulfillment_profile==='fragile'?'selected':''}>Fragile</option><option value="bulky" ${product.fulfillment_profile==='bulky'?'selected':''}>Bulky</option><option value="made_to_order" ${product.fulfillment_profile==='made_to_order'?'selected':''}>Made to order</option></select></td><td><span class="status-pill ${product.is_active?'':'failed'}">${product.is_active?'Active':'Inactive'}</span></td><td><button class="secondary-button tiny-button" data-save-product="${product.id}">Save</button> <button class="text-button tiny-button" data-toggle-product="${product.id}" data-active="${product.is_active?'1':'0'}">${product.is_active?'Deactivate':'Activate'}</button></td></tr>`).join('');
    const categories=managementData.categories.map(category=>`<option value="${category.id}">${esc(category.name)}</option>`).join('');
    const sellers=managementData.sellers.filter(seller=>seller.is_active).map(seller=>`<option value="${seller.id}">${esc(seller.seller_name)}</option>`).join('');
    el.innerHTML=`<form id="create-product-form" class="admin-create-form"><div class="admin-form-heading"><b>Add catalogue product</b><span>New product and opening stock</span></div><input name="sku" placeholder="SKU (e.g. AUTO-NEW-01)" required minlength="3"><input name="name" placeholder="Product name" required minlength="2"><input name="price" type="number" min="1" step="0.01" placeholder="Price (INR)" required><input name="stock" type="number" min="0" step="1" placeholder="Opening stock" required><select name="category_id" required>${categories}</select><select name="seller_id" required>${sellers}</select><select name="fulfillment_profile" aria-label="Product fulfilment profile"><option value="standard">Standard handling</option><option value="fragile">Fragile</option><option value="bulky">Bulky</option><option value="made_to_order">Made to order</option></select><button class="primary-button">Add product</button></form>${managementTable(['Product','Price (₹)','Available stock','Reorder level','Product handling','Status','Actions'],rows,'No catalogue products are available.')}`;
    $('create-product-form').addEventListener('submit',async event=>{
      event.preventDefault(); const form=new FormData(event.currentTarget);
      try { await api('/api/admin/products',{method:'POST',body:JSON.stringify({sku:form.get('sku'),name:form.get('name'),description:'Admin-created AutoInsight Market catalogue item',price:Number(form.get('price')),stock:Number(form.get('stock')),category_id:Number(form.get('category_id')),seller_id:Number(form.get('seller_id')),fulfillment_profile:form.get('fulfillment_profile')})}); toast('Product created.'); loadedTabs.delete('products'); await loadDashboard(false); await loadManagementTab('products',true); }
      catch(error) { toast(error.message); }
    });
  } else if(activeTab==='sellers') {
    const rows=managementData.sellers.map(seller=>`<tr><td><b>${esc(seller.seller_name)}</b><small class="admin-subline">${esc(seller.seller_code)}</small></td><td>${esc(seller.city)}, ${esc(seller.state)}</td><td><select class="admin-number" id="seller-profile-${seller.id}" aria-label="Fulfilment profile for ${esc(seller.seller_name)}"><option value="express" ${seller.fulfillment_profile==='express'?'selected':''}>Express</option><option value="standard" ${seller.fulfillment_profile==='standard'?'selected':''}>Standard</option><option value="economy" ${seller.fulfillment_profile==='economy'?'selected':''}>Economy</option></select></td><td><span class="status-pill ${seller.is_active?'':'failed'}">${seller.is_active?'Active':'Inactive'}</span></td><td><button class="secondary-button tiny-button" data-save-seller="${seller.id}">Save profile</button> <button class="text-button tiny-button" data-toggle-seller="${seller.id}" data-active="${seller.is_active?'1':'0'}">${seller.is_active?'Deactivate':'Activate'}</button></td></tr>`).join('');
    el.innerHTML=`<form id="create-seller-form" class="admin-create-form seller-create-form"><div class="admin-form-heading"><b>Register seller</b><span>Fictional marketplace seller</span></div><input name="seller_code" placeholder="Seller code" required><input name="seller_name" placeholder="Seller name" required><input name="city" placeholder="City" required><input name="state" placeholder="State" required><select name="fulfillment_profile" aria-label="Seller fulfilment profile"><option value="express">Express</option><option value="standard" selected>Standard</option><option value="economy">Economy</option></select><button class="primary-button">Add seller</button></form>${managementTable(['Seller','Location','Seller service','Status','Actions'],rows,'No sellers are registered yet.')}`;
    $('create-seller-form').addEventListener('submit',async event=>{
      event.preventDefault(); const form=new FormData(event.currentTarget);
      try { await api('/api/admin/sellers',{method:'POST',body:JSON.stringify(Object.fromEntries(form.entries()))}); toast('Seller registered.'); loadedTabs.delete('sellers'); loadedTabs.delete('products'); await loadDashboard(false); await loadManagementTab('sellers',true); }
      catch(error) { toast(error.message); }
    });
  } else if(activeTab==='customers') {
    const rows=managementData.customers.map(customer=>`<tr><td><b>${esc(customer.full_name)}</b><small class="admin-subline">${esc(customer.email)}${customer.is_admin?' · Administrator':''}</small></td><td>${esc(customer.city)}, ${esc(customer.state)}</td><td><span class="status-pill ${customer.is_active?'':'failed'}">${customer.is_active?'Active':'Inactive'}</span></td><td>${customer.is_admin?'Protected role':`<button class="text-button tiny-button" data-toggle-customer="${customer.id}" data-active="${customer.is_active?'1':'0'}">${customer.is_active?'Deactivate':'Activate'}</button>`}</td></tr>`).join('');
    el.innerHTML=managementTable(['Customer','Location','Status','Access'],rows,'No customers are registered yet.');
  } else if(activeTab==='payments') {
    const rows=managementData.payments.map(payment=>`<tr><td><b>${esc(payment.payment_reference)}</b><small class="admin-subline">${esc(payment.order_code||'')}</small></td><td>${esc(payment.method.replaceAll('_',' '))}</td><td>${money(payment.amount)}</td><td><span class="status-pill ${payment.status==='failed'?'failed':''}">${esc(payment.status)}</span></td><td>${new Date(payment.created_at).toLocaleString()}</td></tr>`).join('');
    el.innerHTML=managementTable(['Payment reference / order','Method','Amount (₹)','Outcome','Recorded'],rows,'No payments have been recorded yet.');
  }
}
async function refreshCurrentTab() { loadedTabs.delete(activeTab); await loadManagementTab(activeTab,true); }
$('admin-login-form').addEventListener('submit',async event=>{
  event.preventDefault(); const form=new FormData(event.currentTarget);
  try {
    const data=await api('/api/auth/login',{method:'POST',body:JSON.stringify({email:form.get('email'),password:form.get('password')})});
    if(!data.user.is_admin) throw new Error('This account does not have administrator access.');
    token=data.access_token; localStorage.setItem('ai_admin_token',token); showApp(); await loadDashboard(true);
  } catch(error) { $('admin-login-message').textContent=error.message; $('admin-login-message').classList.add('error'); }
});
$('logout-button').addEventListener('click',()=>{token=null;localStorage.removeItem('ai_admin_token');loadedTabs.clear();showLogin();});
$('refresh-button').addEventListener('click',()=>loadDashboard(true));
$('run-pipeline-button').addEventListener('click',async()=>{
  const button=$('run-pipeline-button'); setBusy(button,true,'Processing bounded batch…');
  try {
    const result=await api('/api/admin/pipeline/run',{method:'POST'});
    $('pipeline-result').textContent=`Run ${result.status} · ${number(result.records_read)} read · ${number(result.records_loaded)} new · ${number(result.records_updated)} updated · ${number(result.records_rejected)} rejected · ${Number(result.duration_seconds||0).toFixed(2)}s`;
    toast(`Pipeline ${result.status}.`);
  } catch(error) { $('pipeline-result').textContent=error.message; toast(error.message); }
  finally { setBusy(button,false,'Run pipeline'); }
});
$('generate-batch-button').addEventListener('click',async()=>{
  const button=$('generate-batch-button'); setBusy(button,true,'Generating bounded batch…');
  try {
    const result=await api('/api/admin/simulator/batch',{method:'POST',body:JSON.stringify({count:Number($('batch-count').value),payment_failure_rate:Number($('failure-rate').value)/100,cancellation_rate:Number($('cancellation-rate').value)/100,quality_scenario_rate:Number($('quality-rate').value)/100})});
    const pipeline=result.pipeline||{};
    $('simulator-message').textContent=`Created ${number(result.created)} orders · ${number(result.payment_failed)} payment failures · ${number(result.cancelled)} cancellations · ${number(result.quality_scenarios)} labeled quality cases. Analytics processing: ${pipeline.status||'pending'} (${number(pipeline.records_loaded)} new facts).`;
    toast('Synthetic batch created.'); await loadDashboard(activeTab==='orders');
  } catch(error) { $('simulator-message').textContent=error.message; $('simulator-message').classList.add('error'); }
  finally { setBusy(button,false,'Generate batch'); }
});
$('management-content').addEventListener('click',async event=>{
  const advance=event.target.closest('[data-advance-order]'), save=event.target.closest('[data-save-product]'), saveSeller=event.target.closest('[data-save-seller]');
  const productToggle=event.target.closest('[data-toggle-product]'), sellerToggle=event.target.closest('[data-toggle-seller]');
  const customerToggle=event.target.closest('[data-toggle-customer]');
  try {
    if(advance) await api(`/api/admin/orders/${advance.dataset.advanceOrder}/advance?next_status=${advance.dataset.nextStatus}`,{method:'POST'});
    else if(save) {
      const id=save.dataset.saveProduct;
      await api(`/api/admin/products/${id}`,{method:'PATCH',body:JSON.stringify({price:Number($(`price-${id}`).value),fulfillment_profile:$(`product-profile-${id}`).value})});
      await api(`/api/admin/inventory/${id}`,{method:'PATCH',body:JSON.stringify({quantity_available:Number($(`stock-${id}`).value),reorder_level:Number($(`reorder-${id}`).value)})});
    } else if(saveSeller) {
      const id=saveSeller.dataset.saveSeller;
      await api(`/api/admin/sellers/${id}`,{method:'PATCH',body:JSON.stringify({fulfillment_profile:$(`seller-profile-${id}`).value})});
    } else if(productToggle) await api(`/api/admin/products/${productToggle.dataset.toggleProduct}`,{method:'PATCH',body:JSON.stringify({is_active:productToggle.dataset.active!=='1'})});
    else if(sellerToggle) await api(`/api/admin/sellers/${sellerToggle.dataset.toggleSeller}`,{method:'PATCH',body:JSON.stringify({is_active:sellerToggle.dataset.active!=='1'})});
    else if(customerToggle) await api(`/api/admin/customers/${customerToggle.dataset.toggleCustomer}/status`,{method:'PATCH',body:JSON.stringify({is_active:customerToggle.dataset.active!=='1'})});
    else return;
    toast('Marketplace record updated.'); loadedTabs.delete(activeTab); await loadDashboard(false); await loadManagementTab(activeTab,true);
  } catch(error) { toast(error.message); }
});
document.querySelectorAll('[data-admin-tab]').forEach(button=>button.addEventListener('click',()=>loadManagementTab(button.dataset.adminTab)));
for (const [id, outputId, suffix] of [['batch-count','batch-count-value',''],['failure-rate','failure-rate-value','%'],['cancellation-rate','cancellation-rate-value','%'],['quality-rate','quality-rate-value','%']]) {
  const slider=$(id), output=$(outputId); const update=()=>{output.value=`${slider.value}${suffix}`;output.textContent=output.value;};
  slider.addEventListener('input',update); update();
}
if(token) { showApp(); loadDashboard(true); } else showLogin();
