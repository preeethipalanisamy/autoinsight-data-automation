const $ = (id) => document.getElementById(id);
const escapeHtml = (s) => String(s ?? '').replace(/[&<>\"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',"'":'&#39;'}[c]));
const currency = (n) => new Intl.NumberFormat('en-IN', {style:'currency', currency:'INR', maximumFractionDigits:0}).format(Number(n || 0));
const symbols = {monitor:'▣',shirt:'◩',lamp:'◈',sparkles:'✳',dumbbell:'╱',book:'▤',headphones:'◖',watch:'◉',speaker:'◒',hub:'▦',coffee:'◍',pan:'◒',bed:'▱',bag:'▰',jacket:'▧',shoe:'◢',bottle:'◉',mat:'▰',bands:'∞',serum:'◉',cream:'◍',box:'◇'};
function readStoredJson(key, fallback) {
  try { const value = JSON.parse(localStorage.getItem(key) || 'null'); return value ?? fallback; }
  catch { localStorage.removeItem(key); return fallback; }
}
function normalizeCart(value) {
  if (!Array.isArray(value)) return [];
  return value.filter(x => x && Number.isSafeInteger(Number(x.product_id)) && Number(x.product_id) > 0
      && Number.isSafeInteger(Number(x.quantity)) && Number(x.quantity) > 0)
    .map(x => ({product_id:Number(x.product_id), quantity:Math.min(Number(x.quantity), 99),
      name:String(x.name ?? 'Product').slice(0,160), price:Number.isFinite(Number(x.price)) ? Math.max(0,Number(x.price)) : 0,
      image_key:String(x.image_key ?? '').slice(0,40), stock:Number.isFinite(Number(x.stock)) ? Math.max(0,Number(x.stock)) : 0}));
}
const state = {products:[], categories:[], filter:null, cart:normalizeCart(readStoredJson('ai_cart', [])), token:localStorage.getItem('ai_token'), user:readStoredJson('ai_user', null), authMode:'login'};
const api = async (path, options={}) => {
  const headers = {'Content-Type':'application/json', ...(options.headers||{})};
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  const res = await fetch(path, {...options, headers});
  const data = await res.json().catch(()=>({detail:'Unexpected server response'}));
  if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`);
  return data;
};
function toast(message){const el=$('toast');el.textContent=message;el.classList.add('show');setTimeout(()=>el.classList.remove('show'),2400);}
function persistCart(){localStorage.setItem('ai_cart',JSON.stringify(state.cart));renderCart();}
function renderCategories(){
  $('category-list').innerHTML = `<button class="category-pill ${state.filter===null?'active':''}" data-category="">All finds</button>` + state.categories.map(c=>`<button class="category-pill ${state.filter===c.slug?'active':''}" data-category="${escapeHtml(c.slug)}">${escapeHtml(c.name)}</button>`).join('');
  $('category-list').querySelectorAll('[data-category]').forEach(btn=>btn.addEventListener('click',()=>{state.filter=btn.dataset.category||null;renderCategories();loadProducts();}));
}
async function loadProducts(){
  const grid=$('product-grid');grid.innerHTML='<div class="loading-state">Finding the good stuff…</div>';
  try{
    const params=new URLSearchParams();if(state.filter)params.set('category',state.filter);if($('search-input').value.trim())params.set('search',$('search-input').value.trim());params.set('sort',$('sort-select').value);
    state.products=await api(`/api/products?${params}`);
    $('active-filter').textContent=state.filter ? state.categories.find(x=>x.slug===state.filter)?.name || 'Filtered products' : 'All products';
    grid.innerHTML=state.products.length?state.products.map(p=>`<article class="product-card">
      <div class="product-visual"><span class="product-label">${escapeHtml(p.category)}</span><span class="product-symbol">${symbols[p.image_key]||'◇'}</span><button class="product-add" data-add="${p.id}" aria-label="Add ${escapeHtml(p.name)}">+</button></div>
      <div class="product-meta"><div class="product-category">${escapeHtml(p.seller)}</div><h3><a class="product-title-link" href="/products/${p.id}">${escapeHtml(p.name)}</a></h3><a class="view-product-link" href="/products/${p.id}">View details ↗</a><div class="product-bottom"><span class="product-price">${currency(p.price)}</span><span class="stock-label">${p.stock>0?`${p.stock} available`:'Out of stock'}</span></div></div></article>`).join(''):'<div class="loading-state">No products match this search. Try another category or keyword.</div>';
    grid.querySelectorAll('[data-add]').forEach(btn=>btn.addEventListener('click',()=>addToCart(Number(btn.dataset.add))));
  }catch(err){grid.innerHTML=`<div class="loading-state">${escapeHtml(err.message)}</div>`;}
}
function addToCart(id){const p=state.products.find(x=>x.id===id);if(!p)return;if(p.stock<1){toast('This item is currently out of stock.');return;}const line=state.cart.find(x=>x.product_id===id);if(line){if(line.quantity>=p.stock){toast('Available stock limit reached.');return;}line.quantity++;}else state.cart.push({product_id:id,quantity:1,name:p.name,price:p.price,image_key:p.image_key,stock:p.stock});persistCart();toast('Added to your bag.');}
function renderCart(){
  $('cart-count').textContent=state.cart.reduce((a,x)=>a+x.quantity,0);
  const box=$('cart-lines');
  if(!state.cart.length){box.innerHTML='<p class="muted">Your bag is empty. Find something useful.</p>';}
  else box.innerHTML=state.cart.map(x=>`<div class="cart-line"><div class="cart-thumb">${symbols[x.image_key]||'◇'}</div><div><h4>${escapeHtml(x.name)}</h4><small>${currency(x.price)} · Qty ${x.quantity}</small></div><button data-remove="${x.product_id}" aria-label="Remove item">×</button></div>`).join('');
  box.querySelectorAll('[data-remove]').forEach(b=>b.addEventListener('click',()=>{state.cart=state.cart.filter(x=>x.product_id!==Number(b.dataset.remove));persistCart();}));
  $('cart-total').textContent=currency(state.cart.reduce((a,x)=>a+x.price*x.quantity,0));
}
function showLayer(id){$('overlay').classList.add('show');$(id).classList.add(id==='cart-drawer'?'open':'open');}
function closeLayers(){$('overlay').classList.remove('show');document.querySelectorAll('.drawer,.modal').forEach(x=>x.classList.remove('open'));}
function openAuth(mode='login'){state.authMode=mode;setAuthMode(mode);showLayer('auth-modal');}
function setAuthMode(mode){state.authMode=mode;document.querySelectorAll('[data-auth-mode]').forEach(x=>x.classList.toggle('active',x.dataset.authMode===mode));$('auth-title').textContent=mode==='login'?'Good to see you.':'Make yourself at home.';$('name-field').classList.toggle('hidden',mode!=='register');$('auth-submit').textContent=mode==='login'?'Sign in':'Create account';$('auth-message').textContent='';$('auth-form').elements.password.autocomplete=mode==='login'?'current-password':'new-password';}
function setUser(user,token){state.user=user;state.token=token;localStorage.setItem('ai_user',JSON.stringify(user));localStorage.setItem('ai_token',token);$('account-label').textContent=user.full_name.split(' ')[0];}
$('account-button').addEventListener('click',()=>state.user?showOrders():openAuth());
async function showOrders(){try{const orders=await api('/api/orders/me');$('order-title').textContent='Your orders';$('order-message').textContent=orders.length?`${orders.length} order record(s) · all activity is part of the AutoInsight simulation.`:'No orders yet. Your first order is waiting.';$('order-details').innerHTML=orders.length?orders.map(o=>`<article class="order-history-entry"><div><b>${escapeHtml(o.order_code)}</b><span class="order-status">${escapeHtml(o.status.replaceAll('_',' '))}</span></div><p>${escapeHtml(o.items.map(i=>`${i.product_name} × ${i.quantity}`).join(', '))}</p><div class="order-history-actions"><strong>${currency(o.total_amount)}</strong><button class="text-button" data-track-order="${o.id}">Track order</button>${['paid','processing'].includes(o.status)?`<button class="text-button" data-cancel-order="${o.id}">Cancel order</button>`:''}</div><div class="order-tracking-history" id="tracking-${o.id}"></div></article>`).join(''):'<p class="muted">No orders have been placed using this account.</p>';$('order-details').querySelectorAll('[data-track-order]').forEach(btn=>btn.addEventListener('click',async()=>{try{const detail=await api(`/api/orders/${btn.dataset.trackOrder}/tracking`);const box=$(`tracking-${btn.dataset.trackOrder}`);box.innerHTML=detail.history.map(h=>`<div><b>${escapeHtml(h.to_status.replaceAll('_',' '))}</b> · ${new Date(h.occurred_at).toLocaleString()}</div>`).join('')+detail.events.map(ev=>`<div>${escapeHtml(ev.event_type.replaceAll('_',' '))} · ${new Date(ev.occurred_at).toLocaleString()}</div>`).join('');}catch(err){toast(err.message);}}));$('order-details').querySelectorAll('[data-cancel-order]').forEach(btn=>btn.addEventListener('click',async()=>{try{await api(`/api/orders/${btn.dataset.cancelOrder}/cancel`,{method:'POST'});toast('Order cancelled. Stock was restored where applicable.');await showOrders();}catch(err){toast(err.message);}}));$('order-details').insertAdjacentHTML('beforeend','<div class=\"account-actions\"><button type=\"button\" class=\"text-button\" id=\"customer-signout\">Sign out</button></div>');$('customer-signout').addEventListener('click',()=>{state.user=null;state.token=null;localStorage.removeItem('ai_user');localStorage.removeItem('ai_token');$('account-label').textContent='Sign in';closeLayers();toast('You have signed out.');});$('order-details').insertAdjacentHTML('beforeend','<div class=\"account-actions\"><button type=\"button\" class=\"text-button\" id=\"customer-signout\">Sign out</button></div>');$('customer-signout').addEventListener('click',()=>{state.user=null;state.token=null;localStorage.removeItem('ai_user');localStorage.removeItem('ai_token');$('account-label').textContent='Sign in';closeLayers();toast('You have signed out.');});showLayer('order-modal');}catch(e){state.user=null;state.token=null;localStorage.removeItem('ai_user');localStorage.removeItem('ai_token');openAuth();}}
document.querySelectorAll('[data-auth-mode]').forEach(x=>x.addEventListener('click',()=>setAuthMode(x.dataset.authMode)));
$('auth-form').addEventListener('submit',async e=>{e.preventDefault();const form=new FormData(e.currentTarget);const mode=state.authMode;const payload={email:form.get('email'),password:form.get('password')};if(mode==='register')Object.assign(payload,{full_name:form.get('full_name')});
  try{const data=await api(`/api/auth/${mode==='login'?'login':'register'}`,{method:'POST',body:JSON.stringify(payload)});setUser(data.user,data.access_token);closeLayers();toast(`Welcome, ${data.user.full_name.split(' ')[0]}.`);}catch(err){$('auth-message').textContent=err.message;$('auth-message').classList.add('error');}
});
$('cart-button').addEventListener('click',()=>{renderCart();showLayer('cart-drawer');});
$('checkout-button').addEventListener('click',()=>{if(!state.cart.length){toast('Your bag is empty.');return;}if(!state.user){closeLayers();openAuth();toast('Sign in to continue to checkout.');return;}closeLayers();showLayer('checkout-modal');});
$('checkout-form').addEventListener('submit',async e=>{e.preventDefault();const submit=e.currentTarget.querySelector('[type="submit"]');if(submit?.disabled)return;const form=new FormData(e.currentTarget);if(submit){submit.disabled=true;submit.textContent='Processing…';}$('checkout-message').textContent='Processing simulated transaction…';$('checkout-message').classList.remove('error');try{
  const payload={items:state.cart.map(x=>({product_id:x.product_id,quantity:x.quantity})),payment_method:form.get('payment_method'),simulated_payment_outcome:form.get('outcome')};
  const order=await api('/api/orders',{method:'POST',headers:{'Idempotency-Key':crypto.randomUUID()},body:JSON.stringify(payload)});
  state.cart=[];persistCart();closeLayers();$('order-title').textContent=order.status==='paid'?'Your order is confirmed.':'Payment needs another try.';$('order-message').textContent=order.status==='paid'?'Your simulated payment succeeded. Inventory and order records have been updated.':'The simulated payment was declined. No inventory was deducted.';$('order-details').innerHTML=`<b>${order.order_code}</b><br>${order.items.length} line item(s) · ${currency(order.total_amount)}<br>Status: ${order.status.replaceAll('_',' ')}`;showLayer('order-modal');
  }catch(err){$('checkout-message').textContent=err.message;$('checkout-message').classList.add('error');}finally{if(submit){submit.disabled=false;submit.textContent='Place simulated order';}}
});
$('search-input').addEventListener('input',()=>{clearTimeout(window.searchTimer);window.searchTimer=setTimeout(loadProducts,220);});
$('sort-select').addEventListener('change',loadProducts);
$('clear-filter').addEventListener('click',()=>{state.filter=null;$('search-input').value='';renderCategories();loadProducts();});
$('overlay').addEventListener('click',closeLayers);document.querySelectorAll('[data-close]').forEach(x=>x.addEventListener('click',closeLayers));
(async function init(){renderCart();if(state.token){try{state.user=await api('/api/auth/me');$('account-label').textContent=state.user.full_name.split(' ')[0];}catch{state.user=null;state.token=null;localStorage.removeItem('ai_token');localStorage.removeItem('ai_user');}}
  try{state.categories=await api('/api/categories');renderCategories();await loadProducts();if(new URLSearchParams(location.search).get('bag')==='1'){showLayer('cart-drawer');}}catch(e){$('product-grid').innerHTML=`<div class="loading-state">${escapeHtml(e.message)}</div>`;}
})();
