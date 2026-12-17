const el = id => document.getElementById(id);
const toggle = el('toggle');
const narrow = matchMedia('(max-width:1060px)');
function menu(open) {
  document.body.classList.toggle('toggled', open !== !narrow.matches);
  toggle.setAttribute('aria-expanded', String(open));
}
menu(!narrow.matches);
toggle.onclick = () => menu(toggle.getAttribute('aria-expanded') !== 'true');
el('shade').onclick = () => menu(false);
window.addEventListener('keydown', e => { if(e.key==='Escape') menu(false) });
narrow.addEventListener('change',()=>menu(!narrow.matches));
if(window.lucide) lucide.createIcons();
const data = JSON.parse(el('metrics').textContent);
const money = n => '₹'+n.toLocaleString('en-IN',{maximumFractionDigits:2});
const gold='#c6a46c',sage='#879681';
const colors=[sage,gold,'#593e31','#cb8571','#907d99','#547880','#a3adb1'];
let chart;
function update(){
  const start = -Number(el('period').value);
  const labels = data.labels.slice(start);
  const income = data.receipts.slice(start), expenses = data.expenses.slice(start);
  el('figures').replaceChildren(...labels.map((l,i)=>{
    const row = document.createElement('div');
    row.textContent = l+' · Revenue '+money(income[i])+' · Expenses '+money(expenses[i]);
    return row;
  }));
  if (!window.Chart) return;
  if(chart) chart.destroy();
  chart = new Chart(el('sales'),{type:'bar',data:{labels,datasets:[
    {label:'Revenue',data:income,backgroundColor:gold},
    {label:'Expenses',data:expenses,backgroundColor:sage}
  ]},options:{responsive:true,maintainAspectRatio:false,animation:false,
    datasets:{bar:{borderRadius:5,maxBarThickness:32}},
    interaction:{mode:'index',intersect:false},
    scales:{x:{grid:{display:false},ticks:{font:{size:10}}},y:{beginAtZero:true,grid:{color:'#ede7df'},ticks:{callback:money,maxTicksLimit:6}}},
    plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>c.dataset.label+' '+money(c.raw)}}}}});
}
el('period').onchange=update;
update();
document.querySelectorAll('.legend b').forEach((node,i)=>node.style.background=colors[i%colors.length]);
if(el('states') && window.Chart){
  new Chart(el('states'),{type:'doughnut',data:{labels:data.statuses.map(s=>s.order_status),
    datasets:[{data:data.statuses.map(s=>s.num),backgroundColor:colors,borderWidth:2}]},
    options:{maintainAspectRatio:false,cutout:'74%',animation:false,plugins:{legend:{display:false}}}});
}
