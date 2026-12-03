const $=id=>document.getElementById(id);
const icons={monitor:'▣',shirt:'◩',lamp:'◈',sparkles:'✳',dumbbell:'╱',book:'▤',headphones:'◖',watch:'◉',speaker:'◒',hub:'▦',coffee:'◍',pan:'◒',bed:'▱',bag:'▰',jacket:'▧',shoe:'◢',bottle:'◉',mat:'▰',bands:'∞',serum:'◉',cream:'◍',box:'◇'};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money=v=>new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:0}).format(Number(v||0));
function toast(msg){$('toast').textContent=msg;$('toast').classList.add('show');setTimeout(()=>$('toast').classList.remove('show'),2200);}
function readCart(){
  try {
    const value=JSON.parse(localStorage.getItem('ai_cart')||'[]');
    if(!Array.isArray(value)) return [];
    return value.filter(x=>x&&Number.isSafeInteger(Number(x.product_id))&&Number(x.product_id)>0
      &&Number.isSafeInteger(Number(x.quantity))&&Number(x.quantity)>0)
      .map(x=>({...x,product_id:Number(x.product_id),quantity:Math.min(Number(x.quantity),99)}));
  } catch { localStorage.removeItem('ai_cart'); return []; }
}
(async()=>{const id=Number(location.pathname.split('/').pop());try{const r=await fetch(`/api/products/${id}`);const p=await r.json();if(!r.ok)throw new Error(p.detail||'Product not found');document.title=`${p.name} | AutoInsight Market`;$('product-detail').innerHTML=`
  <div class="product-detail-art"><span class="product-detail-category">${esc(p.category)}</span><div>${icons[p.image_key]||'◇'}</div><span class="product-detail-edition">AUTOINSIGHT MARKET · PRODUCT ${esc(p.sku)}</span></div>
  <section class="product-detail-copy"><div class="section-kicker">THE DETAILS</div><div class="product-detail-seller">SOLD BY ${esc(p.seller).toUpperCase()}</div><h1>${esc(p.name)}</h1><div class="product-detail-price">${money(p.price)}</div><p>${esc(p.description)}</p><div class="detail-stock ${p.low_stock?'detail-low-stock':''}">${p.stock>0?`${p.stock} currently available`:'Currently out of stock'}</div><div class="detail-spec"><span>SKU</span><b>${esc(p.sku)}</b><span>Category</span><b>${esc(p.category)}</b><span>Marketplace</span><b>AutoInsight Market</b></div><button id="detail-add" class="primary-button detail-add" ${p.stock<=0?'disabled':''}>Add to bag ↗</button><p class="detail-note">This fictional product is part of a synthetic marketplace demonstration. Checkout uses simulated payment outcomes only.</p></section>`;
  $('detail-add').addEventListener('click',()=>{const cart=readCart();const item=cart.find(x=>x.product_id===p.id);if(item){if(item.quantity>=p.stock){toast('Available stock limit reached.');return;}item.quantity++;}else cart.push({product_id:p.id,quantity:1,name:p.name,price:p.price,image_key:p.image_key,stock:p.stock});localStorage.setItem('ai_cart',JSON.stringify(cart));toast('Added to your bag.');});
}catch(e){$('product-detail').innerHTML=`<div class="loading-state">${esc(e.message)} <a href="/">Return to shop</a></div>`;}})();
