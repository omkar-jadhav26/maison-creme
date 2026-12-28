(() => {
  const form=document.querySelector('form');
  const links=[...document.querySelectorAll('.actions a')];
  links.forEach(link=>link.dataset.target=link.href);
  function update(){
    const pending=[...form.querySelectorAll('input,select')].some(el=>
      el.value!==(el.tagName==='SELECT'?el.querySelector('[selected]').value:el.defaultValue));
    document.querySelector('#notice').hidden=!pending;
    links.forEach(a=>{
      if(pending){a.removeAttribute('href');a.setAttribute('aria-disabled','true')}
      else{a.href=a.dataset.target;a.removeAttribute('aria-disabled')}
    });
  }
  ['input','change'].forEach(event=>form.addEventListener(event,update));
  window.addEventListener('pageshow',update);
  update();
  if(!window.Chart){document.querySelector('details').open=true;return}
  const points=JSON.parse(document.querySelector('#sales-data').textContent);
  const money=new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR'});
  function display(event,items){
    if(items.length){
      const [day,value]=points[items[0].index];
      document.querySelector('#readout').textContent=day+' · '+money.format(value);
    }
  }
  const dense=points.length>45;
  new Chart(document.querySelector('#trend'),{
    type:dense?'line':'bar',
    data:{labels:points.map(([d])=>new Date(d+'T00:00:00Z').toLocaleDateString('en-GB',{day:'numeric',month:'short',timeZone:'UTC'})),
      datasets:[{data:points.map(p=>p[1]),borderColor:'#276957',backgroundColor:dense?'#27695720':'#276957',
        hoverBackgroundColor:'#b57e2b',borderRadius:5,maxBarThickness:76,pointRadius:0,pointHoverRadius:4,fill:dense}]},
    options:{responsive:true,maintainAspectRatio:false,animation:false,interaction:{mode:'index',intersect:false},
      onHover:display,onClick:display,plugins:{legend:{display:false},tooltip:{backgroundColor:'#34241d',padding:12,
        callbacks:{title:items=>points[items[0].dataIndex][0],label:item=>money.format(item.raw)}}},
      scales:{x:{grid:{display:false},ticks:{maxRotation:0,maxTicksLimit:8}},
        y:{beginAtZero:true,ticks:{maxTicksLimit:6,callback:v=>'₹'+v.toLocaleString('en-IN')}}}}
  });
})();
