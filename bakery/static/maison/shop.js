const $=s=>document.querySelector(s),app=$('#app'),modal=$('dialog')
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const icon=n=>`<i data-lucide="${n}"></i>`,icons=()=>lucide.createIcons()
const money=x=>'₹'+Number(x).toLocaleString('en-IN',{maximumFractionDigits:2})
const label=k=>k.replace(/_id$/,'').replaceAll('_',' ').replace(/\b\w/g,c=>c.toUpperCase())
const photos=['Country sourdough','Butter croissant','Strawberry layer cake','Pastel macarons','Chocolate chip cookies','Chocolate mousse','Pain au chocolat','Chocolate layer cake','Raspberry cupcake','Chocolate éclair','Fruit tart','Cinnamon roll','Our pâtisserie','Baker kneading dough','Wedding cake','Gift box','Vanilla cake','White bread','Butter cookies','Chocolate donut']
const img=(i,a=photos[i])=>`<img loading="lazy" src="/static/maison/${i}.webp" alt="${esc(a)}">`
const link=(url,s,cls='')=>`<a class="${cls}" href="#${url}">${s}</a>`
const btn=(url,s)=>link(url,s+icon('arrow-up-right'),'btn')
const ib=(n,fn,title=n)=>`<button aria-label="${title}" onclick="${fn}">${icon(n)}</button>`
const tag=s=>`<small>${s}</small>`
let D,route,arg,cart=JSON.parse(localStorage.maisonDjangoBag||'[]'),timer,slide=0
const product=id=>D.products.find(p=>p.product_id==id),cat=id=>D.categories.find(c=>c.category_id==id)?.name||''
function toast(s){clearTimeout(timer);$('#toast').textContent=s;timer=setTimeout(()=>$('#toast').textContent='',3400)}
async function refresh(){let r=await fetch('/api',{cache:'no-store'});if(!r.ok)throw Error('Start the local bakery server.');D=await r.json();cart=cart.filter(x=>product(x.id))}
async function post(action,data){
 let file=data instanceof FormData
 let r=await fetch('/api/'+action,{method:'POST',headers:{'X-CSRFToken':document.querySelector('[name=csrfmiddlewaretoken]').value,...file?{}:{'Content-Type':'application/json'}},body:file?data:JSON.stringify(data)})
 if(r.status===403)throw Error('Refresh the page and sign in again.');let v=await r.json();if(!r.ok)throw Error(v.error);return v
}
function popup(s){modal.innerHTML=ib('x','modal.close()','Close')+s;modal.showModal();modal.scrollTop=0;icons()}
modal.onclick=e=>{if(e.target===modal&&e.clientX<modal.getBoundingClientRect().left)modal.close()}
const navs={home:'Home',collections:'Collections',story:'Our Story',cakes:'Custom Cakes',gallery:'Gallery',contact:'Contact'}
const nav=()=>Object.entries(navs).map(([k,v])=>link(k,v,route===k?'current':'')).join('')
const brand=link('home','Maison Crème','brand')
function header(){
 return `<div class="notice">${icon('wheat')} Freshly baked daily <b>✦</b> Enjoy 10% off orders of ₹2,000 or more</div>
 <header>${ib('menu','popup(nav())','Menu')}${brand}<nav>${nav()}</nav><div class="tools">${['search','account','bag'].map((k,i)=>link(k,icon(['search','user-round','shopping-bag'][i])+(i==2?'<sup>'+cart.reduce((a,b)=>a+b.qty,0)+'</sup>':'')+`<span class="sr">${k}</span>`)).join('')}</div></header>`
}
const address='14 Rose Lane, Bandra West, Mumbai',hours='Every day · 8 am – 9 pm'
function footer(){return `<footer><div>${brand}<p>The Art of Fine Baking</p><p>${address}<br>${hours}<br>bonjour@maisoncreme.example</p></div><div>${tag('Explore')}${nav()}</div><div>${tag('Your visit')}${link('account','My account')}${link('orders','Track an order')}${link('feedback','Leave feedback')}<a href="/admin/">Maison Crème Studio</a></div><div>${tag('Letters from the Maison')}<p>Seasonal menus and news from the kitchen.</p><form data-action="newsletter"><input type="email" name="email" aria-label="Email address" required placeholder="Your email address"><button class="btn">Subscribe</button></form><p>${icon('instagram')} &nbsp; ${icon('facebook')} &nbsp; @maisoncreme</p></div></footer>`}
function home(){
 return `<section class="hero"><picture><source media="(max-width:600px)" srcset="/static/maison/small.webp"><img src="/static/maison/hero.webp" alt="Golden croissants fresh from the oven"></picture>
 <div class="intro"><small>The Art of Fine Baking</small><h1>An Art. A Passion.<br><em>A Taste of Paris.</em></h1>
 <p>Handcrafted pastries, timeless recipes and extraordinary moments, baked fresh every day.</p>
 <div class="actions">${link('collections','Explore Our Collection '+icon('arrow-right'),'btn gold')}${link('story','Discover Our Story','under')}</div></div>
 <div class="base"><a href="#signature" onclick="event.preventDefault();$('#signature').scrollIntoView()">${icon('arrow-down')} Scroll to explore</a><div class="tools"><span id="number">01</span><progress value="1" max="3"></progress>03 ${ib('arrow-left','advance(-1)','Previous slide')}${ib('arrow-right','advance(1)','Next slide')}</div></div></section>
 <section class="wrap center" id="signature">${tag('The bakery')}<h2>Signature <em>Collections</em></h2><div class="mosaic">${D.categories.filter(c=>D.products.some(p=>p.category_id==c.category_id)).map((c,i)=>link('collections/'+c.category_id,img(D.products.find(p=>p.category_id===c.category_id)?.photo??12)+`<strong>${esc(c.name)} ${icon('arrow-up-right')}</strong>`)).join('')}</div></section>
 ${storyBlock()}<section class="wrap">${tag('From the counter')}<h2>Signature Creations</h2>${cards(D.products.slice().sort((a,b)=>Number(b.bestseller)-Number(a.bestseller)).slice(0,4))}</section>
 <section class="season">${img(19)}<div>${tag('The seasonal edit')}<h2>Chocolate mornings</h2><p>A soft ring of dough finished with a glossy chocolate glaze.</p>${btn('collections/5','Shop desserts')}</div></section>
 ${cakeBlock()}<section class="craft wrap center">${tag('In the kitchen')}<h2>Behind the Craft</h2>${[13,6,15].map(i=>img(i)).join('')}</section>
 <section class="quotes wrap center">${tag('Kind words')}<h2>At our tables</h2><div class="grid">${['The croissant shattered into a hundred buttery flakes. Worth the early train.','Our anniversary cake came dressed in the prettiest fresh berries.','The dark chocolate mousse is the one I keep coming back for.'].map((s,i)=>`<article>★★★★★<h3>“${s}”</h3>${['Aarav Naik','Ananya Sawant','Rohan Kadam'][i]}</article>`).join('')}</div></section>
 <section class="wrap center"><h2>Life at the Maison</h2>${gallery([8,12,9,3])}${btn('gallery','Visit the gallery')}</section>`
}
function advance(n){
 slide=(slide+n+3)%3
 $('.hero picture').innerHTML=slide?img(slide===1?2:3):'<img src="/static/maison/hero.webp" alt="Croissants">'
 $('.intro h1').innerHTML=['An Art. A Passion.<br><em>A Taste of Paris.</em>','A little joy.<br><em>Layer by layer.</em>','Six colours.<br><em>One little box.</em>'][slide]
 $('#number').textContent='0'+(slide+1);$('progress').value=slide+1
}
function split(i,s){return `<section class="split">${img(i)}<div>${s}</div></section>`}
function storyBlock(){return split(12,tag('The Maison Crème experience')+'<h2>Parisian roots.<br><em>Mumbai mornings.</em></h2><p>Our day starts before sunrise. We fold cold butter into dough, let the loaves rise slowly and fill the counter one small batch at a time.</p>'+btn(route=='story'?'collections':'story',route=='story'?'Browse the counter':'Our story'))}
function cakeBlock(){return split(14,tag('Made for you')+'<h2>Bespoke celebration cakes</h2><p>From the first sketch to the last sugar rose, every detail begins with your occasion.</p>'+btn('cakes','Design your cake'))}
function gallery(list){return `<div class="gallery">${list.map(i=>`<button onclick="light(${i})">${img(i)}</button>`).join('')}</div>`}
function light(i){popup(img(i)+`<div class="row">${ib('chevron-left','light('+(i+15)%16+')')}${photos[i]}${ib('chevron-right','light('+(i+1)%16+')')}</div>`)}
function cards(list){return `<div class="grid">${list.map(p=>`<article><div class="pic">${link('product/'+p.product_id,img(p.photo,p.name))}${ib('eye','quick('+p.product_id+')','Quick view')}</div>${tag(esc(cat(p.category_id)))}<h3>${link('product/'+p.product_id,esc(p.name))}</h3><p>${esc(p.description)}</p><div class="row"><b>${money(p.price)}</b>${p.availability=='Available'?`<button class="under" onclick="add(${p.product_id})">Add to bag ＋</button>`:'Sold out'}</div></article>`).join('')||'<p>No matching creations. Try another filter.</p>'}</div>`}
function quick(i){let p=product(i);popup(img(p.photo)+`<h2>${esc(p.name)}</h2><p>${esc(p.description)}</p>${btn('product/'+i,'View details · '+money(p.price))}`)}
function catalog(){return `<section class="wrap">${tag('Fresh from our ovens')}<h1>${route=='search'?'Search the Maison':'Our Collections'}</h1>
<div class="filters"><input id="query" aria-label="Search" placeholder="Search pastries, cakes…" oninput="filterShop()"><select aria-label="Category" id="category" onchange="filterShop()"><option value="">All collections</option>${D.categories.map(c=>`<option value="${c.category_id}" ${arg==c.category_id?'selected':''}>${esc(c.name)}</option>`).join('')}</select><input type="number" min="0" id="price" placeholder="Max ₹" aria-label="Maximum price" oninput="filterShop()"><select id="sort" aria-label="Sort" onchange="filterShop()"><option>Featured</option><option>Price ↑</option><option>Price ↓</option><option>Available only</option></select></div><div id="results"></div></section>`}
function filterShop(){
 let k=$('#sort').selectedIndex,v=$('#category').value
 let list=D.products.filter(p=>(!v||v==p.category_id)&&p.price<=Number($('#price').value||Infinity)&&[p.name,p.description,cat(p.category_id)].join(' ').toLowerCase().includes($('#query').value.toLowerCase())&&(k!=3||p.availability=='Available'))
 if(k==1||k==2)list.sort((a,b)=>(a.price-b.price)*(k==1?1:-1))
 $('#results').innerHTML=cards(list);icons()
}
function detail(p){
 if(!p)return catalog()
 return `<section class="split"><div class="images">${[...p.gallery,15,13].map(i=>img(i)).join('')}</div><div>${tag(esc(cat(p.category_id))+' · '+p.availability)}<h1>${esc(p.name)}</h1><h3>${money(p.price)}</h3><p>${esc(p.description)}</p>
 <details><summary>Ingredients & allergens</summary><p>${esc(p.ingredients)}<br>Allergen information · ${esc(p.allergens)}. Shared kitchen.</p></details>
 <form data-action="add">${p.customizable?field('inscription','?', '', 'Cake message (optional)'):''}<label>Quantity<input type="number" min="1" max="99" required name="qty" value="1"></label><button class="btn" ${p.availability!='Available'?'disabled':''}>Add to bag</button></form><p>Swipe or scroll for more images →</p></div></section><section class="wrap"><h2>You may also like</h2>${cards(D.products.filter(x=>x!==p).sort((a,b)=>(b.category_id==p.category_id)-(a.category_id==p.category_id)).slice(0,4))}</section>`
}
function persist(){localStorage.maisonDjangoBag=JSON.stringify(cart);if($('sup'))$('sup').textContent=cart.reduce((a,b)=>a+b.qty,0)}
function add(id,qty=1,note=''){
 let x=cart.find(x=>x.id==id&&x.note==note)
 if((x?.qty||0)+qty>99)return toast('Maximum quantity is 99.')
 if(x)x.qty+=qty;else cart.push({id,qty,note})
 persist();toast('Added to your bag')
}
function change(i,d){cart[i].qty+=d;if(cart[i].qty<=0)cart.splice(i,1);else cart[i].qty=Math.min(99,cart[i].qty);persist();render()}
function totals(){
 let sub=cart.reduce((s,x)=>s+Math.round(product(x.id).price*100)*x.qty,0),discount=sub>=200000?Math.round(sub/10):0,tax=Math.round((sub-discount)/20)
 return {Subtotal:sub/100,Discount:-discount/100,'Demo tax (5%)':tax/100,Total:(sub-discount+tax)/100}
}
function bag(check=false){
 if(!cart.length)return split(15,'<h2>Your bag is empty</h2>'+btn('collections','Explore collections'))
 let m=D.me||{}
 return `<section class="wrap"><h1>${check?'Checkout':'Your shopping bag'}</h1><div class="columns"><div>${cart.map((x,i)=>`<div class="line">${img(product(x.id).photo)}<div>${esc(product(x.id).name)} × ${x.qty}<br>${esc(x.note)} ${money(product(x.id).price*x.qty)}</div>${check?'':ib('minus','change('+i+',-1)')+ib('plus','change('+i+',1)')+ib('trash-2','change('+i+',-100)','Remove')}</div>`).join('')}
 ${check?form('checkout',field('name','text',m.first_name+' '+m.last_name)+field('phone','text',m.phone)+field('service','Takeaway|Delivery')+field('address','long?',[m.street_address,m.city,m.postal_code].filter(Boolean).join(', '),'Address for delivery')+field('method','Cash|Razorpay')+'<p>Razorpay Test Mode · Use test details only. No real money moves.</p>','Place demo order'):''}</div>
 <aside><h3>Order summary</h3>${Object.entries(totals()).map(([k,v])=>`<p class="row">${k}<b>${money(v)}</b></p>`).join('')}${check?link('bag','Edit bag','under'):btn('checkout','Checkout')}</aside></div></section>`
}
function field(k,type='text',v='',title=label(k)){
 let t=type.replace('?',''),req=type.endsWith('?')?'':'required',attrs=`name="${k}" ${req}`,options
 if(t.includes('|'))options=t.split('|').map(s=>[s,s])
 if(options&&v!==''&&v!=null&&!options.some(([id])=>id==v))options.push([v,v]);if(t.startsWith('@'))options=D.studio[t.slice(1)].map(r=>[idOf(t.slice(1),r),describe(t.slice(1),r)])
 if(k=='image_path')options=photos.map((s,i)=>[i+'.webp',s]);if(t=='photo')options=photos.map((s,i)=>[i,s])
 let numeric=['int','rating','money','integer'].includes(t)
 let input=options?`<select ${attrs}><option value="">Choose…</option>${options.map(([id,s])=>`<option value="${esc(id)}" ${v==id&&v!==''?'selected':''}>${esc(s)}</option>`).join('')}</select>`:t=='long'?`<textarea ${attrs} maxlength="4000">${esc(v)}</textarea>`:`<input ${attrs} type="${numeric?'number':t||'text'}" value="${esc(v)}" ${numeric?(t=='integer'?'min="0"':t=='money'?'step=".01" min="0"':'min="1"'):'maxlength="255"'} ${t=='rating'?'max="5"':''} ${t=='password'?'minlength="8"':''}>`
 return `<label>${esc(title)}${input}</label>`
}
function form(a,s,b){return `<form data-action="${a}">${s}<button class="btn">${b}</button></form>`}
const contactFields=()=>field('name')+field('email','email')
function cakes(){return split(14,tag('The cake atelier')+'<h1>Your celebration</h1>'+form('cake_requests',contactFields()+field('occasion','Birthday|Anniversary|Wedding|Other')+field('flavour','Chocolate|Vanilla|Strawberry|Pistachio')+field('size','500 g|1 kg|2 kg|3 kg|Custom')+field('design','long')+field('instructions','long?')+'<label>Reference image · under 3 MB<input type="file" name="reference" accept="image/png,image/jpeg,image/webp"></label>'+field('required_on','date'),'Send cake request'))}
let challenge=null
function account(register=false){
 const m=D.me
 const wrap=(heading,content)=>split(m?12:15,tag('My Maison')+'<h1>'+heading+'</h1>'+content)
 const email=field('email','email')
 const details=(v={})=>field('first_name','text',v.first_name)+field('last_name','text',v.last_name)+field('phone','tel',v.phone)
 if(m) return wrap('Bonjour, '+esc(m.first_name),link('orders','Order history & tracking','under')+' · '+link('feedback','Feedback','under')+
   form('profile',details(m)+field('email','email',m.email).replace('<input ','<input readonly ')+['street_address','city','postal_code'].map(k=>field(k,'?',m[k])).join(''),'Save profile')+logout)
 if(!register && route!='reset')return wrap('Welcome back',form('login',email+field('password','password'),'Sign in')+
   link('reset','Forgot password?','under')+' · '+link('register','Create an account','under'))
 const purpose=register?'register':'reset', back=link('login','Back to sign in','under')
 if(challenge?.purpose!==purpose)return wrap(register?'Create account':'Reset password',
   '<p>Use an approved demo email. We’ll send an eight-digit code if the address is eligible.</p>'+
   form('code',email+'<input type="hidden" name="purpose" value="'+purpose+'">','Send code')+back)
 const address=esc(challenge.email)
 return wrap('Check your email','<p>If eligible, '+address+' will receive a code valid for 10 minutes. Use the latest code.</p>'+
   '<button type="button" class="under" id="resend">Resend code</button> · <button type="button" class="under" id="changeEmail">Change email</button>'+
   '<p role="status" id="codeStatus"></p>'+
   form(purpose,'<input type="hidden" name="email" value="'+address+'">'+
   '<label>Email code<input required name="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{8}" maxlength="8"></label>'+
   (register?details():'')+'<p>Use 12–128 characters. Avoid common passwords and personal details.</p>'+
   ['password','confirm_password'].map(k=>field(k,'password').replace('minlength="8"','minlength="12" autocomplete="new-password"').replace('maxlength="255"','maxlength="128"')).join(''),
   register?'Verify and register':'Reset password')+back)
}
document.addEventListener('click',async e=>{
 if(e.target.id==='changeEmail'){challenge=null;render()}
 if(e.target.id!=='resend'||!challenge)return
 const out=$('#codeStatus')
 e.target.disabled=true
 try{
  await post('code',challenge)
  out.textContent='Wait at least 60 seconds between requests. Up to five codes per hour.'
 }catch(err){out.textContent=err.message}
 finally{e.target.disabled=false}
})
const logout='<button class="under" onclick="signout()">Sign out</button>'
async function signout(){sessionStorage.removeItem('next');await post('logout',{});await refresh();go('home')}
function timeline(order, delivery){
 const norm = value => String(value || '').trim().replace(/\.+$/, '').toLowerCase()
 const state = norm(order.status), journey = norm(delivery?.status)
 if(state==='cancelled' || journey==='cancelled') return '<p>Order cancelled</p>'
 const stages = ['Pending','Processing','Baking','Ready',...(delivery?['Out for Delivery']:[]),'Completed']
 const index = stages.findIndex(x=>norm(x)===(journey==='out for delivery'?journey:state))
 if(index<0) return ''
 return '<ol aria-label="Order stages" style="display:flex;gap:10px;flex-wrap:wrap;padding:0;list-style:none">'+stages.map((x,i)=>
   '<li style="padding:5px 9px;border-radius:6px;'+(i===index?'background:#412b21;color:white':'background:#f4eee4')+'"'+(i===index?' aria-current="step"':'')+'>'+x+'</li>').join('')+'</ol>'
}
let checkoutLoader
async function openTestPayment(info){
 if(!window.Razorpay){
  if(!checkoutLoader)checkoutLoader=new Promise((resolve,reject)=>{
   const s=document.createElement('script')
   s.src='https://checkout.razorpay.com/v1/checkout.js'
   s.onload=resolve
   s.onerror=()=>{checkoutLoader=null;reject(Error('Checkout unavailable. Retry from order history.'))}
   document.head.appendChild(s)
  })
  await checkoutLoader
 }
 const {id,key,amount,currency,order_id}=info
 let submitted=false
 const checkout=new window.Razorpay({
  key,amount,currency,order_id,name:'Maison Crème',description:'Test order #'+id,
  theme:{color:'#482d21'},
  modal:{ondismiss(){if(!submitted)toast('Payment pending. Check or retry from order history.')}},
  handler:async result=>{
   submitted=true
   try{
    await post('verify_payment',{...result,id})
    await refresh()
    go('confirmed/'+id)
    toast('Test payment verified.')
   }catch(err){toast('Check payment status in order history before retrying.')}
  }
 })
 checkout.on('payment.failed',event=>{
  const error=event?.error || {}
  const tags=['code','source','step','reason'].map(k=>String(error[k]||'unknown'))
   .map(v=>/^[a-zA-Z0-9_-]{1,80}$/.test(v)?v:'unknown')
  console.warn('Test checkout error (code/source/step/reason)',tags.join('/'))
  toast('Test payment failed. Your order remains pending.')
 })
 checkout.open()
}
async function paymentAction(button,id,retry){
 button.disabled=true
 try{
  const state=await post('sync_payment',{id})
  if(state.paid){
   await refresh()
   go('confirmed/'+id)
   toast('Test payment verified.')
  }else if(retry)await openTestPayment(state)
  else toast('No captured payment found. You can retry this order.')
 }catch(err){toast(err.message)}
 finally{button.disabled=false}
}
function paymentTools(id){
 if(!D.payments.some(p=>p.order_id==id&&p.method==='Razorpay'&&p.status==='Pending'))return ''
 return `<p>Test payment pending · Your order is saved.</p>
 <button class="btn" type="button" onclick="paymentAction(this,${Number(id)},true)">Retry payment</button>
 <button class="under" type="button" onclick="paymentAction(this,${Number(id)},false)">Check payment status</button>`
}

function orders(){
 let list=D.orders.slice().reverse().filter(o=>!arg||o.order_id==arg)
 return `<section class="wrap narrow">${tag('My Maison')}<h1>${route=='confirmed'?'Order confirmed':arg?'Track your order':'Order history'}</h1>${list.map(o=>{
 let id=o.order_id,delivery=D.deliveries.find(d=>d.order_id==id)
 return `<aside><div class="row"><h3>Order #${id}</h3><b>${esc(o.status)}</b></div><p>${o.ordered_on} · ${esc(o.service)} · ${money(o.total)}</p>${paymentTools(id)}<p><a class="under" href="/invoice/${id}/" download>Download invoice (PDF)</a> ${navigator.share && navigator.canShare ? ` · <button type="button" class="under" data-share-invoice="${id}">Share PDF</button>` : ''}</p>${arg?`${timeline(o,delivery)}<p>${delivery?'Delivery · '+esc(delivery.status)+' · '+esc(delivery.tracking)+' · '+esc(delivery.address):'Pickup · '+address}</p>${D.order_items.filter(x=>x.order_id==id).map(x=>`<div class="line">${img(product(x.product_id).photo)}${esc(product(x.product_id).name)} × ${x.quantity} ${esc(x.inscription)}</div>`).join('')}${D.payments.filter(x=>x.order_id==id).map(x=>`<p>Demo payment · ${esc(x.method)} · ${esc(x.status)}</p>`).join('')}${link('orders','All orders','under')} · ${link('feedback','Leave feedback','under')}`:btn('track/'+id,'Track order')}</aside>`}).join('')||'<p>No orders found.</p>'}${btn('collections','Continue shopping')}</section>`
}
function feedback(){
 let ids=D.orders.filter(o=>!D.customer_feedback.some(x=>x.order_id===o.order_id))
 return split(8,'<h1>Share your experience</h1>'+(ids.length?form('feedback','<label>Order<select name="order_id">'+ids.map(o=>`<option value="${o.order_id}">#${o.order_id} · ${o.ordered_on}</option>`).join('')+'</select></label>'+field('rating','rating',5,'Rating out of 5')+field('review','long'),'Send feedback'):'<p>No orders awaiting feedback.</p>'+btn('orders','Order history')))
}
function page(){
 if(['orders','feedback','checkout','track','confirmed'].includes(route)&&!D.me){sessionStorage.next=location.hash.slice(1);return account()}
 switch(route){
 case 'collections':case 'search':return catalog()
 case 'product':return detail(product(arg))
 case 'bag':case 'checkout':return bag(route=='checkout')
 case 'cakes':return cakes()
 case 'story':return storyBlock()+split(13,tag('Our method')+'<h2>Time is an ingredient</h2><p>We rest our dough overnight so each loaf develops a deeper flavour. The next morning, we shape each piece by hand and bake in small batches.</p>'+btn('gallery','Inside the Maison'))
 case 'gallery':return '<section class="wrap center">'+tag('A photo journal')+'<h1>Inside the Maison</h1>'+gallery([12,3,9,13,14,6,8,10,7,0,15,5])+'</section>'
 case 'contact':return split(12,'<h1>Visit us</h1><p>'+address+'<br>'+hours+'<br>bonjour@maisoncreme.example</p>'+form('messages',contactFields()+field('message','long'),'Send message'))
 case 'reset':case 'login':case 'register':case 'account':return account(route=='register')
 case 'orders':case 'track':case 'confirmed':return orders()
 case 'feedback':return feedback()
 default:return home()
 }
}
function go(url){if(location.hash=='#'+url)render();else location.hash=url}
document.addEventListener('submit',async e=>{
 e.preventDefault()
 let f=e.target,a=f.dataset.action,data=new FormData(f),d=Object.fromEntries(data),b=f.querySelector('button.btn')
 if(a=='add'){add(+arg,+d.qty,d.inscription);return}
 if(b.disabled) return
 b.disabled=true
 try{
 
 if(a==='checkout'){
  const hash = await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify([D.me.email,d,cart])))
  const fingerprint=Array.from(new Uint8Array(hash)).join('-')
  if(sessionStorage.maisonFingerprint!==fingerprint || !sessionStorage.maisonRequest){
   sessionStorage.maisonRequest=crypto.randomUUID().replaceAll('-','')
   sessionStorage.maisonFingerprint=fingerprint
  }
  d.request_id=sessionStorage.maisonRequest
 }
 let r=await post(a,a=='cake_requests'?data:a=='checkout'?{...d,items:cart,total:totals().Total}:d)
 if(a=='code'){challenge={purpose:d.purpose,email:d.email.trim()};render();return}
 if(a=='register'||a=='reset')challenge=null
 if(a=='reset'){await refresh();go('login');toast('Password updated. Sign in with your new password.');return}
 if(a=='checkout'){cart=[];persist();sessionStorage.removeItem('maisonRequest')}
 await refresh()
 if(a=='checkout' && r.order_id){
  go('track/'+r.id)
  await openTestPayment(r)
  return
 }
 if(a=='checkout')go('confirmed/'+r.id)

 else if(['login','register'].includes(a)){go(sessionStorage.next||'account');sessionStorage.removeItem('next')}
 else {f.reset();if(a!='newsletter')render();toast(({messages:'Message received',newsletter:'You’re on the list',cake_requests:'Cake request received',profile:'Profile saved',feedback:'Thank you for your review'})[a]||'Saved')}
 }catch(err){toast(err.message);if(modal.open&&modal.querySelector('output'))modal.querySelector('output').textContent=err.message}
 finally{b.disabled=false}
})
function render(){
 modal.close();slide=0
 ;[route,arg]=(location.hash.slice(1)||'home').split('/')
 if(!['register','reset'].includes(route))challenge=null
 document.body.className=route=='home'?'landing':route=='studio'?'admin':''
 window.scrollTo(0,0)
 app.innerHTML=header()+'<main>'+page()+'</main>'+footer()
 if($('#results'))filterShop()
 if(route=='search')$('#query').focus()
 if(route=='studio')location.replace('/admin/')
 icons();sticky()
}
function sticky(){document.body.classList.toggle('scrolled',scrollY>36)}
window.onscroll=sticky
window.onhashchange=async()=>{try{await refresh();render()}catch(e){toast(e.message);console.error(e)}}
document.addEventListener('click',e=>{if(e.target.closest('a'))modal.close()})
let touchX
document.addEventListener('touchstart',e=>touchX=e.touches[0].clientX,{passive:true})
document.addEventListener('touchend',e=>{
 let dx=touchX-e.changedTouches[0].clientX
 if(Math.abs(dx)>65){if(e.target.closest('.hero'))advance(dx>0?1:-1);if(modal.open&&modal.querySelector('.row'))modal.querySelectorAll('.row button')[dx>0?1:0].click()}
})

window.onhashchange()

document.addEventListener('click', async event => {
 const button = event.target.closest('[data-share-invoice]')
 if (!button) return
 const id = button.dataset.shareInvoice
 try {
  const response = await fetch('/invoice/' + id + '/', {cache:'no-store'})
  if (!response.ok || !response.headers.get('content-type')?.startsWith('application/pdf')) throw Error()
  const file = new File([await response.blob()], 'MC-' + id.padStart(6,'0') + '.pdf', {type:'application/pdf'})
  if (!navigator.canShare({files:[file]})) throw Error()
  await navigator.share({files:[file], title:'Maison Crème invoice'})
 } catch (error) {
  if (error.name !== 'AbortError') alert('Download the PDF and attach it manually in WhatsApp or email.')
 }
})
