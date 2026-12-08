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
test('controladores e desconexão com exclusão de rotas e nomes ambíguos',()=>{
  const {confirmedGroups}=require('../integrations/resultados_desc/bot/destinations');
  const groups=[{id:'c@g.us',subject:'Controladores - Desc DMV'},{id:'d@g.us',subject:'Desconexão NTL_PWM - TechNet 📷'},
    {id:'r@g.us',subject:'Rota Desconexão NTL'}], existing={natal:['r@g.us','d@g.us']};
  assert.deepEqual(confirmedGroups(groups,existing,['natal']),{natal:['c@g.us','d@g.us']});
  assert.throws(()=>confirmedGroups(groups.slice(1),existing,['natal']),/Controladores/);
});
test('roteamento dos comandos e isolamento dos destinatários de teste',async()=>{
  const {parseCommand,isTestGroup,deliveryTargets}=require('../integrations/resultados_desc/bot/dispatch');
  assert.equal(parseCommand('!edesc ce').name,'edesc');
  assert.deepEqual(parseCommand('!testeDESC pe'),parseCommand('testedesc pe'));
  assert.equal(parseCommand('!edesc xyz'),null);
  assert.equal(parseCommand('testedesc outra coisa'),null);
  assert.equal(isTestGroup('rota@g.us'),false);
  const opts={chatId:'rota@g.us',sock:{groupFetchAllParticipating:()=>{throw Error('Consulta indevida')}},productionReady:false};
  await assert.rejects(()=>deliveryTargets(parseCommand('testedesc'),opts),/somente no grupo de teste/);
  await assert.rejects(()=>deliveryTargets(parseCommand('!edesc'),opts),/aguarda homologação/);
  await assert.rejects(()=>deliveryTargets(parseCommand('!resultado'),opts),/Prévia local/);
  if(process.env.DOMINIUM_TEST_JID) {
    const targets=await deliveryTargets(parseCommand('testedesc'),{...opts,chatId:process.env.DOMINIUM_TEST_JID});
    assert.ok(Object.values(targets).every(group=>group.length===1&&group[0]===process.env.DOMINIUM_TEST_JID));
  }
});
