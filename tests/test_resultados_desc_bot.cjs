const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const os=require('node:os');
const path=require('node:path');
const crypto=require('node:crypto');
const {prepareResultado,deliverConfirmed,isResultadoCommand}=require('../integrations/resultados_desc/bot/resultadoHandler');
const now=new Date('2026-12-08T15:00:00Z'), date='2026-12-08';
const bytes=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/paAAAAAASUVORK5CYII=','base64');
const hash=crypto.createHash('sha256').update(bytes).digest('hex');
async function setup(t) {
  const root=await fs.mkdtemp(path.join(os.tmpdir(),'desc-test-'));
  t.after(()=>fs.rm(root,{recursive:true,force:true}));
  const routes=['NTL-DMV_ADM','PWM-DMV_ADM','MRO-DMV','FTZ-DMV_ADM','JCR-DMV_ADM'];
  const manifest={version:1,mode:'homologacao',date,captured_at:now.toISOString(),inputs:Object.fromEntries(routes.map(r=>[r,hash])),
    metrics:{date,source_rows:Object.fromEntries(routes.map(r=>[r,0]))},images:{}};
  for(const c of ['MRO','PE','CE','NTL']) {
    manifest.images[c]=Object.fromEntries(['resumo','kpis','produtividade'].map(v=>[v,{name:date+'-'+c+'-'+v+'.png',sha256:hash}]));
  }
  return {command:'!resultado',allowed:true,root,now,manifest,readImage:async()=>bytes,
    runProfile:async profile=>({complete:true,ok:true,date,profile}),renderPartial:async()=>[bytes]};
}
test('quatro regiões em ordem e comando filtrado',async t=>{
  const opts=await setup(t),r=await prepareResultado(opts);
  assert.deepEqual(r.regions.map(v=>v.city),['MRO','PE','CE','NTL']);
  assert.ok(r.regions.every(r=>r.images.length===4));
  assert.equal(r.regions[0].caption,'✨ RESULTADO DESCONEXÃO MRO 08/12 ✨');
  assert.equal(isResultadoCommand('!resultado xxx'),false);
  assert.equal(await prepareResultado({...opts,allowed:false}),null);
});
test('parcial de outra cidade e captura antiga bloqueadas',async t=>{
  const opts=await setup(t);
  const r=await prepareResultado({...opts,command:'!resultado ce',runProfile:async()=>({ok:true,complete:true,date,profile:'recife'})});
  assert.equal(r.regions.length,0); assert.ok(r.errors.CE);
  await assert.rejects(()=>prepareResultado({...opts,now:new Date(+now+3600000)}),/janela/);
});
test('envio incerto não se repete e ACK confirmado é retomável',async t=>{
  const opts=await setup(t),r=await prepareResultado({...opts,command:'!resultado pe'});
  let attempts=0;
  const delivery={dir:r.dir,now,ledger:path.join(opts.root,'ledger'),approvedDestinations:{recife:['fixture@g.us']},
    connected:async()=>true,send:async()=>{if(++attempts===2)throw Error('incerto');return {key:{id:'ack'}}}};
  await assert.rejects(()=>deliverConfirmed(delivery),/incerto/);
  await assert.rejects(()=>deliverConfirmed(delivery),/sem confirmação/);
  assert.equal(attempts,2);
});
test('envio concorrente aceita cada imagem uma vez e exige conexão',async t=>{
  const opts=await setup(t),r=await prepareResultado({...opts,command:'!resultado ntl'});
  let calls=0;
  const d={dir:r.dir,now,ledger:path.join(opts.root,'ledger'),approvedDestinations:{natal:['fixture@g.us']},connected:async()=>true,send:async()=>({key:{id:String(++calls)}})};
  await assert.rejects(()=>deliverConfirmed({...d,connected:async()=>false}),/desconectado/);
  await Promise.allSettled([deliverConfirmed(d),deliverConfirmed(d)]);
  await deliverConfirmed(d); assert.equal(calls,4);
});
test('controladores, desconexao e rota regional com destinos confirmados',()=>{
  const {confirmedGroups}=require('../integrations/resultados_desc/bot/destinations');
  const groups=[{id:'c@g.us',subject:'Controladores - Desc DMV'},{id:'d@g.us',subject:'Desconexão NTL_PWM - TechNet 📷'},
    {id:'r@g.us',subject:'Rota Desconexão NTL'}], existing={natal:['r@g.us','d@g.us']};
  assert.deepEqual(confirmedGroups(groups,existing,['natal']),{natal:['c@g.us','d@g.us','r@g.us']});
  assert.throws(()=>confirmedGroups(groups.slice(1),existing,['natal']),/Controladores/);
  assert.throws(()=>confirmedGroups(groups.slice(0,2),existing,['natal']),/ausentes/);
  assert.throws(()=>confirmedGroups(groups.map(g=>g.id==='r@g.us'?{...g,subject:'Rota Fortaleza'}:g),existing,['natal']),/sem confirmacao/);
  assert.deepEqual(confirmedGroups(groups.map(g=>g.id==='r@g.us'?{...g,subject:'Rota DESC RN'}:g),existing,['natal']),{natal:['c@g.us','d@g.us','r@g.us']});
  assert.throws(()=>confirmedGroups([...groups,groups[2]],existing,['natal']),/ambiguos/);
  assert.throws(()=>confirmedGroups(groups,{...existing,fortaleza:['r@g.us','x@g.us']},['natal']),/duplicado/);
  assert.deepEqual(confirmedGroups([...groups,{id:'other@g.us',subject:'Rota Natal'}],existing,['natal']),{natal:['c@g.us','d@g.us','r@g.us']});

});
test('roteamento dos comandos e isolamento dos destinatários de teste',async()=>{
  const {parseCommand,isTestGroup,deliveryTargets}=require('../integrations/resultados_desc/bot/dispatch');
  assert.equal(parseCommand('!edesc ce').name,'edesc');
  assert.deepEqual(parseCommand('!testeDESC pe'),parseCommand('testedesc pe'));
  const visual=parseCommand('!testedesc visual');
  assert.equal(visual.name,'testedesc');
  assert.equal(visual.revision,'painel-v1');
  assert.deepEqual(visual.profiles,parseCommand('testedesc').profiles);
  assert.equal(parseCommand('!edesc visual'),null);
  assert.equal(parseCommand('testedesc visual v2'),null);
  assert.equal(parseCommand('!edesc xyz'),null);
  assert.equal(parseCommand('testedesc outra coisa'),null);
  assert.equal(isTestGroup('rota@g.us'),false);
  const opts={chatId:'rota@g.us',sock:{groupFetchAllParticipating:()=>{throw Error('Consulta indevida')}},productionReady:false};
  await assert.rejects(()=>deliveryTargets(visual,opts),/somente no grupo de teste/);
  await assert.rejects(()=>deliveryTargets(parseCommand('testedesc'),opts),/somente no grupo de teste/);
  await assert.rejects(()=>deliveryTargets(parseCommand('!edesc'),opts),/aguarda homologação/);
  await assert.rejects(()=>deliveryTargets(parseCommand('!resultado'),opts),/Prévia local/);
  if(process.env.DOMINIUM_TEST_JID) {
    const targets=await deliveryTargets(parseCommand('testedesc'),{...opts,chatId:process.env.DOMINIUM_TEST_JID});
    assert.ok(Object.values(targets).every(group=>group.length===1&&group[0]===process.env.DOMINIUM_TEST_JID));
  }
});

test('coletor CSV on demand uses configured WSL paths, not shell', async()=>{
  const {collectOnDemand}=require('../integrations/resultados_desc/bot/capture');
  const calls=[];
  const execute=async(...args)=>{calls.push(args);return {stdout:'F:\\results\n'};};
  assert.equal(await collectOnDemand('/mnt/f/results',{},execute),false);
  const env={DOMINIUM_RESULTADOS_COLLECTOR_PYTHON:'/mnt/f/venv/python.exe',DOMINIUM_RESULTADOS_COLLECTOR_REPO:'/mnt/f/repo'};
  assert.equal(await collectOnDemand('/mnt/f/results',env,execute),true);
  assert.equal(calls[1][0],env.DOMINIUM_RESULTADOS_COLLECTOR_PYTHON);
  assert.deepEqual(calls[1][1],['-B','-m','integrations.resultados_desc.gateway_collect','--root','F:\\results']);
  assert.equal(calls[1][2].cwd,env.DOMINIUM_RESULTADOS_COLLECTOR_REPO);
});
test('CSV capture verifies originals, rejects tampering and hierarchy claims',async t=>{
  const {currentCapture}=require('../integrations/resultados_desc/bot/capture');
  const opts=await setup(t),manifest=opts.manifest;
  const run=path.join(opts.root,'capturas',date,'123456789012-'+'a'.repeat(32));
  await fs.mkdir(path.join(run,'relatorio'),{recursive:true});
  manifest.capture_source='gateway_bucket_csv';manifest.metrics.source_format='csv';manifest.metrics.resource_label='login_tecnico';
  const capture={complete:true,date,source:'gateway_bucket_csv',started_at:manifest.captured_at,routes:{}};
  for(const route of Object.keys(manifest.inputs)){
    const name='Atividades-'+route+'_08_12_26.csv';
    await fs.mkdir(path.join(run,route));
    await fs.writeFile(path.join(run,route,name),bytes);
    capture.routes[route]={format:'csv',hierarchical:null,rows:0,sha256:hash,file:route+'/'+name};
  }
  await fs.writeFile(path.join(run,'relatorio','resultado.json'),JSON.stringify(manifest));
  const info=path.join(run,'captura.json');
  await fs.writeFile(info,JSON.stringify(capture));
  assert.equal((await currentCapture(opts.root,date)).manifest.capture_source,'gateway_bucket_csv');
  const route=Object.keys(capture.routes)[0];
  capture.routes[route].hierarchical=true;
  await fs.writeFile(info,JSON.stringify(capture));
  await assert.rejects(()=>currentCapture(opts.root,date),/divergente/);
  capture.routes[route].hierarchical=null;
  await fs.writeFile(info,JSON.stringify(capture));
  await fs.appendFile(path.join(run,capture.routes[route].file),'altered');
  await assert.rejects(()=>currentCapture(opts.root,date),/alterado/);
});


test('all regions route to controllers and their own two approved groups',async()=>{
  const {parseCommand,deliveryTargets}=require('../integrations/resultados_desc/bot/dispatch');
  const names={mossoro:'MRO',recife:'PE',fortaleza:'CE',natal:'NTL PWM'};
  const groups=[{id:'controller@g.us',subject:'Controladores - Desc DMV'}];
  const existing={};
  for(const [p,city] of Object.entries(names)){
    const desc=p+'-desc@g.us',route=p+'-rota@g.us';
    existing[p]=[desc,route];
    groups.push({id:desc,subject:'Desconexao '+city+' TechNet'},{id:route,subject:'Rota '+city});
  }
  groups.push({id:'unapproved@g.us',subject:'Rota Mossoro'});
  const sock={groupFetchAllParticipating:async()=>Object.fromEntries(groups.map(g=>[g.id,g]))};
  const all=await deliveryTargets(parseCommand('!edesc'),{sock,existing,productionReady:true});
  for(const p of Object.keys(names))assert.deepEqual(all[p],['controller@g.us',...existing[p]]);
  const only=await deliveryTargets(parseCommand('!edesc mro'),{sock,existing,productionReady:true});
  assert.deepEqual(only,{mossoro:['controller@g.us',...existing.mossoro]});
});

test('adding a route keeps earlier receipts and sends only four new images',async t=>{
  const opts=await setup(t),r=await prepareResultado({...opts,command:'!resultado mro'});
  const calls=[];
  const d={dir:r.dir,now,ledger:path.join(opts.root,'ledger'),connected:async()=>true,
    send:async dest=>{calls.push(dest);return {key:{id:String(calls.length)}};}};
  await deliverConfirmed({...d,approvedDestinations:{mossoro:['controller@g.us','desc@g.us']}});
  assert.equal(calls.length,8);
  await deliverConfirmed({...d,approvedDestinations:{mossoro:['controller@g.us','desc@g.us','route@g.us']}});
  assert.deepEqual(calls.slice(8),Array(4).fill('route@g.us'));
  await deliverConfirmed({...d,approvedDestinations:{mossoro:['controller@g.us','desc@g.us','route@g.us']}});
  assert.equal(calls.length,12);
});
