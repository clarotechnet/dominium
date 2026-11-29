'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const crypto=require('node:crypto');
const {allowedFortalezaImproductiveClose,validFortalezaImproductiveBody,validFortalezaOperator}=require('../deploy/hostinger-web/operational-policy');
const {createOrderCloseMiddleware}=require('../deploy/hostinger-web/order-close-proxy');
const route='/api/fortaleza-improductive/orders/9/close?profile=fortaleza';
const hash='a'.repeat(64);
const body={fortaleza_improductive:true,contract:'5507751',num_os:'2668212768',toa_activity_id:'206609914',code:'106',transport:'datasnap',operation_source:'imperium_cache',city:'FORTALEZA',scheduled_date:'2026-11-28',materials:[],installed_equipment:[],removed_equipment:[],approved_state_hash:hash,manual_scope:{profile_key:'fortaleza',id_os:9,contract:'5507751',num_os:'2668212768',state_hash:hash,status:'EM CAMPO'}};
const user={id:5,role:'controller',display_name:'Operador',imperium_identities:{fortaleza:{controller_id:90321}}};
const token='x'.repeat(43);
function response(){return {code:200,status(v){this.code=v;return this},set(){return this},json(v){this.payload=v;return this}}}
function req(extra={}){return {method:'POST',originalUrl:route,body,headers:{'content-type':'application/json','x-csrf-token':'csrf','x-dominium-controller-id':'999'},dominiumSession:{csrf_hash:crypto.createHash('sha256').update('csrf').digest('hex')},dominiumUser:user,...extra}}
test('narrow route and code-only body',()=>{
  assert.equal(allowedFortalezaImproductiveClose('POST',route),true);
  assert.equal(validFortalezaImproductiveBody(body,route),true);
  for(const bad of [route.replace('fortaleza','natal'),route.replace('profile=fortaleza','profile=natal'),route+'&a=1',route.replace('/9/','/0/')])assert.equal(allowedFortalezaImproductiveClose('POST',bad),false);
  for(const bad of [{...body,code:'409'},{...body,materials:[{}]},{...body,installed_equipment:[{}]},{...body,removed_equipment:[{}]},{...body,observation:'unexpected'},{...body,manual_scope:{...body.manual_scope,id_os:8}}])assert.equal(validFortalezaImproductiveBody(bad,route),false);
});
test('Hostinger derives identity from session only',async()=>{
  let called=0;
  const handle=createOrderCloseMiddleware({connection:()=>({token}),fetchImpl:async(url,opts)=>{
    called++;assert.equal(opts.headers['X-Dominium-Controller-Id'],'90321');
    assert.equal(opts.headers['X-Dominium-Operator-Id'],'5');
    assert.equal(opts.headers.Cookie,undefined);
    assert.equal(JSON.parse(opts.body).code,'106');return Response.json({ok:true,confirmed:true});
  }});
  const good=response();await handle(req(),good);assert.equal(good.code,200);
  for(const invalid of [{dominiumUser:{...user,role:'viewer'}},{dominiumUser:{...user,imperium_identities:{}}},{dominiumUser:{...user,imperium_identities:{fortaleza:{controller_id:362032}}}},{body:{...body,code:'409'}}]){
    const res=response();await handle(req(invalid),res);assert.ok(res.code>=400);
  }
  assert.equal(called,1);assert.equal(validFortalezaOperator(user),true);
});
test('Worker routes only authenticated scoped write to relay',async()=>{
  const worker=(await import('../integrations/import_bridge/worker.mjs')).default;
  let count=0;
  const env={IMPORT_TOKEN:token,DESC_SERVICE:{fetch:async req=>{
    count++;assert.equal(req.url,'http://127.0.0.1:8793'+route);
    assert.equal(req.headers.get('authorization'),'Bearer '+token);
    assert.equal(req.headers.get('x-dominium-controller-id'),'90321');
    assert.equal((await req.json()).code,'106');return Response.json({ok:true,confirmed:true});
  }},IMPORT_SERVICE:{fetch:async()=>{throw Error('wrong service')}}};
  const headers={Authorization:'Bearer '+token,'Content-Type':'application/json','X-Dominium-Role':'controller','X-Dominium-Actor':'Operador','X-Dominium-Operator-Id':'5','X-Dominium-Controller-Id':'90321'};
  for(const [extra,payload,status] of [[{},body,200],[{'X-Dominium-Role':'viewer'},body,403],[{'X-Dominium-Controller-Id':'362032'},body,403],[{Authorization:'Bearer bad'},body,401],[{}, {...body,code:'409'},400]]){
    const res=await worker.fetch(new Request('https://bridge.test'+route,{method:'POST',headers:{...headers,...extra},body:JSON.stringify(payload)}),env);
    assert.equal(res.status,status);
  }
  assert.equal(count,1);
});

test('captured code whitelist is limited and no productive or 209 is permitted',()=>{
  for(const code of ['107','206','211','305'])assert.equal(validFortalezaImproductiveBody({...body,code},route),true);
  for(const code of ['209','409','430','302'])assert.equal(validFortalezaImproductiveBody({...body,code},route),false);
});
