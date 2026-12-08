'use strict';
const paint = ['#4facfe','#764ba2','#f093fb','#f5576c','#00f2fe','#43e97b','#38ef7d','#ff6b6b','#ffc107','#17a2b8'];
const kpis = [
  ['Total de Atividades','total','clipboard-list','#667eea','#764ba2'],
  ['Atividades Produtivas','productive','circle-check-big','#4facfe','#00f2fe'],
  ['Atividades Improdutivas','unproductive','circle-x','#ef4444','#ff6b6b'],
  ['Atividades Canceladas','cancelled','ban','#8e9eab','#eef2f3'],
  ['Técnicos Ativos','active_technicians','users','#43e97b','#38ef7d'],
  ['Produtivas por Técnico','productive_per_tech','trending-up','#11998e','#38ef7d'],
  ['Improdutivas por Técnico','unproductive_per_tech','trending-down','#f7971e','#ffd200'],
  ['Tempo Médio de Atendimento','average_duration','clock','#f093fb','#f5576c']
];
const esc = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct = value => value.toFixed(1)+'%';
const icon = (name,color) => '<svg class="icon" '+(color?'style="color:'+color+'"':'')+'><use href="#'+name+'"/></svg>';
const bar = value => '<div class="track"><i style="width:'+Math.max(0,Math.min(100,value))+'%"></i></div>';
const empty = msg => '<div class="empty">'+msg+'</div>';

function summary(s) {
  if (!s.total) return empty('Nenhum dado para exibir');
  const tables = [
    ['Atividades por Tipo','list-tree','#151515',s.services.slice(0,10).map(v=>[v.service,'<span class="good">'+v.productive+'</span><span class="muted">/</span><span class="bad">'+v.total+'</span>'])],
    ['Produtividade por Tipo','check-check','#43e97b',s.services.slice(0,10).map(v=>[v.service,'<span class="'+(v.productivity>=80?'good':'bad')+'">'+pct(v.productivity)+'</span>'])],
    ['Tempo Médio por Atendimento','clock','#f5a623',s.times_by_service.map(v=>[v.service,esc(v.average_duration)])],
    ['Códigos de Baixa','git-branch','#f093fb',s.close_codes.map(v=>[v.code,v.count])]
  ];
  return '<div class="summary">'+tables.map(([title,symbol,color,rows])=>
    '<section class="panel"><h4>'+icon(symbol,color)+title+'</h4><ul>'+rows.map(([label,val])=>
      '<li><span>'+esc(label)+'</span><b>'+val+'</b></li>').join('')+'</ul></section>').join('')+'</div>';
}

function card(label,value,symbol,background,footer='') {
  return '<article class="kpi" style="--paint:'+background+'"><div class="head"><div><div class="value">'+esc(value)+'</div><div class="caption">'+esc(label)+'</div></div><div class="tile">'+symbol+'</div></div>'+footer+'</article>';
}
function indicators(s) {
  return '<div class="kpis">'+kpis.map(([title,key,symbol,start,end])=>{
    const value = key.endsWith('_per_tech') ? s[key].toFixed(1).replace('.',',') : s[key];
    return card(title,value,icon(symbol),'linear-gradient(135deg,'+start+','+end+')');
  }).join('')+'</div>';
}

function sourceOrder(s) {
  // times_by_service preserves first appearance in the export for the first ten services.
  const order = new Map(s.times_by_service.map((v,i)=>[v.service,i]));
  return [...s.services].sort((a,b)=>(order.get(a.service)??Infinity)-(order.get(b.service)??Infinity));
}

function donut(s) {
  const colors=new Map(sourceOrder(s).map((v,i)=>[v.service,paint[i%paint.length]]));
  const radius=70, length=2*Math.PI*radius;
  let offset=0;
  const wedges=s.services.map(v=>{
    const segment=v.total/s.total*length;
    const gap=s.services.length>1 ? Math.min(2.5,segment/2) : 0;
    const size=segment-gap;
    const wedge='<circle cx="90" cy="90" r="70" fill="none" stroke="'+colors.get(v.service)+'" stroke-width="30" stroke-dasharray="'+size+' '+(length-size)+'" stroke-dashoffset="'+(-offset)+'"/>';
    offset+=segment;
    return wedge;
  }).join('');
  return '<div class="plot"><svg width="180" height="180" viewBox="0 0 180 180"><g transform="translate(0 180) scale(1 -1)">'+wedges+'</g></svg><div class="center"><b>'+Math.round(s.productivity)+'%</b>Produtividade</div></div><p class="total">Total de OS: '+s.total+'</p>';
}

function keyCards(services) {
  // The source dashboard reserves its first slots for these three activity families.
  const priority=[['INST GPON - INST CABO','INST. GPON/CABO','🔧','#28a745'],['INSTALACAO','INSTALACAO','🔌','#17a2b8'],['MUDANCA DE PACOTE','MUDANCA DE PACOTE','🔄','#ffc107']];
  const groups=priority.map(([key,label,symbol,color])=>{
    const members=services.filter(v=>v.service.toUpperCase().includes(key));
    const total=members.reduce((a,v)=>a+v.total,0), productive=members.reduce((a,v)=>a+v.productive,0);
    return {service:key,label,symbol,color,total,productive,productivity:total?100*productive/total:0};
  });
  const ranked=[...services.filter(v=>!groups.some(g=>g.service===v.service)),...groups].sort((a,b)=>b.productivity-a.productivity);
  const chosen=groups.map(g=>g.productivity>0?g:null);
  for (let i=0;i<chosen.length;i++) if (!chosen[i]) chosen[i]=ranked.find(v=>!chosen.some(x=>x?.service===v.service));
  return chosen.filter(Boolean).map((v,i)=>{
    const color=v.productivity>=80?'#43e97b':'#f5576c';
    const foot='<div class="foot"><span>Produtivas: <b>'+v.productive+'</b></span><b style="color:'+color+'">'+pct(v.productivity)+'</b></div>';
    return card(v.label||v.service,v.total,v.symbol||'*',v.color||paint[i],foot);
  }).join('');
}

function productivity(s) {
  const services=[...s.services].sort((a,b)=>b.productivity-a.productivity||b.total-a.total||a.service.localeCompare(b.service,'pt-BR'));
  const rows=services.slice(0,3).map(v=>'<div class="row"><div class="between"><span>'+esc(v.service)+'</span><b>'+pct(v.productivity)+'</b></div><small>Produtivas: '+v.productive+' de '+v.total+' OS</small>'+bar(v.productivity)+'</div>').join('');
  return '<div class="kpis keys">'+keyCards(sourceOrder(s))+'</div>'+
    '<div class="split"><section class="panel"><h4>'+icon('chart-pie')+'Distribuição por Tipo de Serviço</h4>'+donut(s)+'</section><div class="side"><section class="panel"><h4>'+icon('users')+'Técnicos Ativos</h4><div class="active">'+s.active_technicians+'</div><p class="small">Técnicos únicos no filtro atual</p></section>'+
    '<section class="service-table"><div class="between table-head"><b class="label">'+icon('chart')+'Produtividade por serviço</b><span class="badge">'+services.length+' serviços</span></div>'+(rows||empty('Nenhum serviço nos filtros atuais.'))+'</section></div></div>';
}

async function drawDashboard(metrics,view) {
  const main=document.getElementById('report');
  main.innerHTML=({resumo:summary,kpis:indicators,produtividade:productivity})[view](metrics);
  await document.fonts.load('500 16px Inter');
  await document.fonts.ready;
  await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
  if (!document.fonts.check('500 16px Inter') || main.scrollWidth>main.clientWidth || !main.innerText.trim()) throw Error('Painel incompleto');
  return {width:main.offsetWidth,height:Math.ceil(main.getBoundingClientRect().height)};
}
