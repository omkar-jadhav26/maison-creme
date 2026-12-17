(()=>{
 const $=s=>document.querySelector(s), side=$('#mc-side'), menu=$('#mc-menu');
 if(side&&menu){
  const narrow=matchMedia('(max-width: 1020px)');
  function open(on){side.hidden=!on;menu.setAttribute('aria-expanded',String(on))}
  open(!narrow.matches);
  menu.onclick=()=>open(side.hidden);
  narrow.onchange=()=>open(!narrow.matches);
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!side.hidden&&narrow.matches){open(false);menu.focus()}});
  document.addEventListener('click',e=>{if(narrow.matches&&!side.contains(e.target)&&!menu.contains(e.target))open(false)});
  $('#mc-find').oninput=e=>side.querySelectorAll('section').forEach(g=>{
   g.querySelectorAll('a').forEach(a=>a.hidden=!a.textContent.toLowerCase().includes(e.target.value.trim().toLowerCase()));
   g.hidden=!g.querySelector('a:not([hidden])');
  });
  const here=side.querySelector('[aria-current]');
  if(here&&here.offsetTop>side.clientHeight-60)side.scrollTop=here.offsetTop-side.clientHeight/2;
 }
 const search=$('#searchbar');
 if(search)search.placeholder='Search '+($('h1')?.firstChild.textContent.trim().toLowerCase()||'records')+'…';
 const filter=$('#changelist-filter'),list=$('#changelist');
 if(filter&&list){
  const b=document.createElement('button');b.type='button';b.className='mc-filter';
  const display=on=>{filter.hidden=!on;b.textContent=on?'Hide filters':'Show filters';b.setAttribute('aria-expanded',String(on))};
  b.setAttribute('aria-controls',filter.id);b.onclick=()=>display(filter.hidden);
  const wide=matchMedia('(min-width:1101px)');display(wide.matches);wide.onchange=()=>display(wide.matches);list.before(b);
 }
 const imgs=JSON.parse($('#mc-images')?.textContent||'{}');
 for(const row of document.querySelectorAll('#result_list tbody tr')){
  const name=row.querySelector('.field-product_name a'),key=row.querySelector('.field-product_code')?.textContent.trim();
  if(name&&Object.hasOwn(imgs,key)){
   const pic=new Image();pic.src=imgs[key];pic.alt='';pic.className='mc-pic';pic.onerror=()=>pic.remove();name.prepend(pic);
  }
  for(const td of row.querySelectorAll('td')){
   if(td.children.length)continue;
   const s=td.textContent.trim();
   if(!s||s==='—'||s==='-')continue;
   if([...td.classList].some(c=>c.startsWith('field-')&&c.endsWith('status'))){
    const tag=document.createElement('span'),v=s.toLowerCase().replaceAll('_',' ').replace(/[.]$/,'');
    tag.className='mc-tag '+(/^(paid|completed|active|available|in stock|delivered|ready|approved|resolved)$/.test(v)?'ok':/^(cancelled|failed|inactive|low stock|out of stock|unavailable|sold out|overdue|rejected)$/.test(v)?'bad':/^(pending|scheduled|open|planned|unpaid)$/.test(v)?'wait':'work');
    tag.textContent=v.replace(/\b\w/g,x=>x.toUpperCase());td.replaceChildren(tag);
   }else if(td.matches('.field-final_amount,.field-selling_price,.field-amount_paid,.field-unit_price,.field-total_amount')&&/^\d+(\.\d+)?$/.test(s)){
    td.textContent='₹'+Number(s).toLocaleString('en-IN',{minimumFractionDigits:2});td.classList.add('mc-price');
   }
  }
 }
 window.lucide?.createIcons();
})();
