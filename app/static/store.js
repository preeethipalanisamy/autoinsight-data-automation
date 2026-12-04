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
const state = {products:[], cart:normalizeCart(readStoredJson('ai_cart', [])), token:localStorage.getItem('ai_token'), user:null, authMode:'login', productsRequest:0};
const api = async (path, options={}) => {
  const headers = {'Content-Type':'application/json', ...(options.headers||{})};
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  const res = await fetch(path, {...options, headers});
  const data = await res.json().catch(()=>({detail:'Unexpected server response'}));
  if (!res.ok) { const error=new Error(data.detail || `Request failed (${res.status})`); error.status=res.status; throw error; }
  return data;
};

const productPhotos = {
  monitor:'https://images.unsplash.com/photo-1527443224154-c4a3942d3acf?auto=format&fit=crop&w=720&q=78',
  shirt:'https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?auto=format&fit=crop&w=720&q=78',
  lamp:'https://images.unsplash.com/photo-1507473885765-e6ed057f782c?auto=format&fit=crop&w=720&q=78',
  sparkles:'https://images.unsplash.com/photo-1608248543803-ba4f8c70ae0b?auto=format&fit=crop&w=720&q=78',
  dumbbell:'https://images.unsplash.com/photo-1583454110551-21f2fa2afe61?auto=format&fit=crop&w=720&q=78',
  book:'https://images.unsplash.com/photo-1544947950-fa07a98d237f?auto=format&fit=crop&w=720&q=78',
  headphones:'https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=720&q=78',
  watch:'https://images.unsplash.com/photo-1523275335684-37898b6baf30?auto=format&fit=crop&w=720&q=78',
  speaker:'https://images.unsplash.com/photo-1608043152269-423dbba4e7e1?auto=format&fit=crop&w=720&q=78',
  coffee:'https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?auto=format&fit=crop&w=720&q=78',
  pan:'https://images.unsplash.com/photo-1556911220-e15b29be8c8f?auto=format&fit=crop&w=720&q=78',
  bed:'https://images.unsplash.com/photo-1505693416388-ac5ce068fe85?auto=format&fit=crop&w=720&q=78',
  bag:'https://images.unsplash.com/photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=720&q=78',
  jacket:'https://images.unsplash.com/photo-1544923246-77307dd654cb?auto=format&fit=crop&w=720&q=78',
  shoe:'https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=720&q=78',
  bottle:'https://images.unsplash.com/photo-1602143407151-7111542de6e8?auto=format&fit=crop&w=720&q=78',
  mat:'https://images.unsplash.com/photo-1592432678016-e910b452f9a2?auto=format&fit=crop&w=720&q=78',
  bands:'https://images.unsplash.com/photo-1598289431512-b97b0917affc?auto=format&fit=crop&w=720&q=78',
  serum:'https://images.unsplash.com/photo-1608248543803-ba4f8c70ae0b?auto=format&fit=crop&w=720&q=78',
  cream:'https://images.unsplash.com/photo-1556229010-6c3f2c9ca5f8?auto=format&fit=crop&w=720&q=78',
  box:'https://images.unsplash.com/photo-1544816155-12df9643f363?auto=format&fit=crop&w=720&q=78'
};
function productImage(key){return productPhotos[key] || 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=720&q=78';}
function renderProducts(products){
  const grid=$('product-grid');
  if(!products.length){grid.innerHTML='<div class="empty-products"><h3>No products found</h3><p>Try another search or clear your filters.</p></div>';return;}
  grid.innerHTML=products.map(p=>`<article class="product-card"><a class="product-visual product-photo" href="/products/${p.id}" aria-label="View ${escapeHtml(p.name)}"><img src="${productImage(p.image_key)}" alt="${escapeHtml(p.name)}" loading="lazy" decoding="async"><span class="product-label">${escapeHtml(p.category)}</span></a><div class="product-meta"><div class="product-category">${escapeHtml(p.seller)}</div><h3><a href="/products/${p.id}">${escapeHtml(p.name)}</a></h3><div class="product-bottom"><span class="product-price">${currency(p.price)}</span><span class="stock-label">${p.stock>0?`${p.stock} available`:'Out of stock'}</span></div><button class="product-add" data-add-product="${p.id}" aria-label="Add ${escapeHtml(p.name)} to bag" ${p.stock<=0?'disabled':''}>+</button></div></article>`).join('');
  grid.querySelectorAll('.product-photo img').forEach(img=>img.addEventListener('error',()=>{img.remove();img.parentElement.classList.add('image-fallback');if(!img.parentElement.querySelector('.product-symbol'))img.parentElement.insertAdjacentHTML('beforeend','<span class="product-symbol">◇</span>');},{once:true}));
  grid.querySelectorAll('[data-add-product]').forEach(b=>b.addEventListener('click',()=>addToCart(Number(b.dataset.addProduct))));
}
async function loadProducts(){
  const request=++state.productsRequest, grid=$('product-grid');
  grid.innerHTML='<div class="loading-state" role="status">Loading products…</div>';
  const params=new URLSearchParams({search:$('search-input').value.trim(),sort:$('sort-select').value});
  try{const products=await api(`/api/products?${params.toString()}`,{headers:{'Cache-Control':'max-age=30'}});if(request!==state.productsRequest)return;state.products=Array.isArray(products)?products:[];renderProducts(state.products);$('active-filter').textContent=$('search-input').value.trim()?`Results for “${$('search-input').value.trim()}”`:'All products';}
  catch(err){if(request!==state.productsRequest)return;grid.innerHTML=`<div class="empty-products"><h3>We couldn't load the collection</h3><p>${escapeHtml(err.message)}</p><button class="secondary-button" id="retry-products">Try again</button></div>`;$('retry-products').addEventListener('click',loadProducts);}
}

function toast(message){const el=$('toast');el.textContent=message;el.classList.add('show');setTimeout(()=>el.classList.remove('show'),2400);}
function persistCart(){localStorage.setItem('ai_cart',JSON.stringify(state.cart));renderCart();}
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
function setUser(user,token){state.user=user;state.token=token;localStorage.setItem('ai_user',JSON.stringify(user));localStorage.setItem('ai_token',token);$('account-label').textContent='Sign out';$('my-orders-link').classList.remove('hidden');$('my-orders-action').classList.remove('hidden');}
$('account-button').addEventListener('click',()=>{if(!state.user){openAuth();return;}state.user=null;state.token=null;localStorage.removeItem('ai_user');localStorage.removeItem('ai_token');$('account-label').textContent='Sign in';$('my-orders-link').classList.add('hidden');$('my-orders-action').classList.add('hidden');toast('You have signed out.');});
$('my-orders-link').addEventListener('click',e=>{e.preventDefault();if(state.user)showOrders();else openAuth();});
$('my-orders-action').addEventListener('click',()=>{if(state.user)showOrders();else openAuth();});
async function showOrders(){try{const orders=await api('/api/orders/me');$('order-title').textContent='Your orders';$('order-message').textContent=orders.length?`${orders.length} order record(s) · all activity is part of the AutoInsight simulation.`:'No orders yet. Your first order is waiting.';$('order-details').innerHTML=orders.length?orders.map(o=>`<article class="order-history-entry"><div><b>${escapeHtml(o.order_code)}</b><span class="order-status">${escapeHtml(o.status.replaceAll('_',' '))}</span></div><p>${escapeHtml(o.items.map(i=>`${i.product_name} × ${i.quantity}`).join(', '))}</p><div class="order-history-actions"><strong>${currency(o.total_amount)}</strong>${o.status==='payment_failed'?'<span class="muted">Tracking unavailable until payment succeeds</span>':`<button class="text-button" data-track-order="${o.id}">Track order</button>`}${['paid','processing'].includes(o.status)?`<button class="text-button" data-cancel-order="${o.id}">Cancel order</button>`:''}</div><div class="order-tracking-history" id="tracking-${o.id}"></div></article>`).join(''):'<p class="muted">No orders have been placed using this account.</p>';$('order-details').querySelectorAll('[data-track-order]').forEach(btn=>btn.addEventListener('click',async()=>{try{const detail=await api(`/api/orders/${btn.dataset.trackOrder}/tracking`);const box=$(`tracking-${btn.dataset.trackOrder}`);box.innerHTML=detail.history.map(h=>`<div><b>${escapeHtml(h.to_status.replaceAll('_',' '))}</b> · ${new Date(h.occurred_at).toLocaleString()}</div>`).join('')+detail.events.map(ev=>`<div>${escapeHtml(ev.event_type.replaceAll('_',' '))} · ${new Date(ev.occurred_at).toLocaleString()}</div>`).join('');}catch(err){toast(err.message);}}));$('order-details').querySelectorAll('[data-cancel-order]').forEach(btn=>btn.addEventListener('click',async()=>{try{await api(`/api/orders/${btn.dataset.cancelOrder}/cancel`,{method:'POST'});toast('Order cancelled. Stock was restored where applicable.');await showOrders();}catch(err){toast(err.message);}}));showLayer('order-modal');}catch(e){if(e.status===401||e.status===403){state.user=null;state.token=null;$('my-orders-link').classList.add('hidden');$('my-orders-action').classList.add('hidden');$('account-label').textContent='Sign in';localStorage.removeItem('ai_user');localStorage.removeItem('ai_token');openAuth();}else toast(`Could not load your orders: ${e.message}`);}}
document.querySelectorAll('[data-auth-mode]').forEach(x=>x.addEventListener('click',()=>setAuthMode(x.dataset.authMode)));
$('auth-form').addEventListener('submit',async e=>{e.preventDefault();const form=new FormData(e.currentTarget);const mode=state.authMode;const payload={email:form.get('email'),password:form.get('password')};if(mode==='register')Object.assign(payload,{full_name:form.get('full_name')});
  try{const data=await api(`/api/auth/${mode==='login'?'login':'register'}`,{method:'POST',body:JSON.stringify(payload)});setUser(data.user,data.access_token);closeLayers();toast(`Welcome, ${data.user.full_name.split(' ')[0]}.`);}catch(err){$('auth-message').textContent=err.message;$('auth-message').classList.add('error');}
});
$('cart-button').addEventListener('click',()=>{renderCart();showLayer('cart-drawer');});
$('checkout-button').addEventListener('click',()=>{if(!state.cart.length){toast('Your bag is empty.');return;}if(!state.user){closeLayers();openAuth();toast('Sign in to continue to checkout.');return;}closeLayers();showLayer('checkout-modal');});
$('checkout-form').addEventListener('submit',async e=>{e.preventDefault();const submit=e.currentTarget.querySelector('[type="submit"]');if(submit?.disabled)return;const form=new FormData(e.currentTarget);if(submit){submit.disabled=true;submit.textContent='Processing…';}$('checkout-message').textContent='Processing simulated transaction…';$('checkout-message').classList.remove('error');try{
  const payload={items:state.cart.map(x=>({product_id:x.product_id,quantity:x.quantity})),payment_method:form.get('payment_method'),simulated_payment_outcome:form.get('outcome')};
  const order=await api('/api/orders',{method:'POST',headers:{'Idempotency-Key':crypto.randomUUID()},body:JSON.stringify(payload)});
  state.cart=[];persistCart();closeLayers();$('order-title').textContent=order.status==='paid'?'Your order is confirmed.':'Payment needs another try.';$('order-modal').querySelector('.order-success-icon').textContent=order.status==='paid'?'✓':'!';$('order-modal').querySelector('.order-success-icon').classList.toggle('payment-failed-icon',order.status!=='paid');$('order-message').textContent=order.status==='paid'?'Your simulated payment succeeded. Inventory and order records have been updated.':'The simulated payment was declined. No inventory was deducted.';$('order-details').innerHTML=`<b>${order.order_code}</b><br>${order.items.length} line item(s) · ${currency(order.total_amount)}<br>Status: ${order.status.replaceAll('_',' ')}`;showLayer('order-modal');
  }catch(err){$('checkout-message').textContent=err.message;$('checkout-message').classList.add('error');}finally{if(submit){submit.disabled=false;submit.textContent='Place simulated order';}}
});
$('search-input').addEventListener('input',()=>{clearTimeout(window.searchTimer);window.searchTimer=setTimeout(loadProducts,220);});
$('sort-select').addEventListener('change',loadProducts);
$('clear-filter').addEventListener('click',()=>{$('search-input').value='';loadProducts();});
$('overlay').addEventListener('click',closeLayers);document.querySelectorAll('[data-close]').forEach(x=>x.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();closeLayers();}));document.addEventListener('keydown',e=>{if(e.key==='Escape')closeLayers();});document.querySelectorAll('.modal,.drawer').forEach(x=>x.addEventListener('click',e=>e.stopPropagation()));
(async function init(){renderCart();if(state.token){try{state.user=await api('/api/auth/me');$('account-label').textContent='Sign out';$('my-orders-link').classList.remove('hidden');$('my-orders-action').classList.remove('hidden');}catch{state.user=null;state.token=null;$('my-orders-link').classList.add('hidden');$('my-orders-action').classList.add('hidden');localStorage.removeItem('ai_token');localStorage.removeItem('ai_user');}}
  try{await loadProducts();if(new URLSearchParams(location.search).get('bag')==='1'){showLayer('cart-drawer');}}catch(e){$('product-grid').innerHTML=`<div class="loading-state">${escapeHtml(e.message)}</div>`;}
})();
