import test from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import worker from '../integrations/import_bridge/worker.mjs';
import proxy from '../deploy/hostinger-web/adhesion-proxy.js';
import policy from '../deploy/hostinger-web/operational-policy.js';
import planner from '../static/adhesion-batch.js';
if(!globalThis.crypto)globalThis.crypto=crypto.webcrypto;
const secret='x'.repeat(43),csrf='test-csrf',id='a'.repeat(32);
const target='/api/adhesion-jobs?profile=natal';
const body={profile:'natal',date:'2026-12-17',contracts:['1234567']};
const headers={authorization:'Bearer '+secret,'x-dominium-role':'controller','x-dominium-actor':'user-8','x-dominium-operator-id':'8','content-type':'application/json'};
test('exact queue scope, no direct payloads, no duplicate or arbitrary routes',()=>{
  for(const t of [target,target.replace('?','/'+id+'?')])assert.equal(policy.allowedAdhesionRoute('GET',t),true);
  for(const t of [target,target.replace('?','/'+id+'/pause?')])assert.equal(policy.allowedAdhesionRoute('POST',t),true);
  for(const t of [target+'&profile=recife',target.replace('natal','mossoro'),target.replace('?','/abc?'),target.replace('?','/'+id+'/send?'),target.replace('?','/../orders?')])assert.equal(policy.allowedAdhesionRoute('POST',t),false);
  for(const b of [{...body,mode:'live'},{...body,profile:'recife'},{...body,contracts:['1234567','1234567']},{...body,contracts:[1234567]},{...body,contracts:[]}])assert.equal(policy.validAdhesionBody(b,target),false);
  assert.equal(policy.validAdhesionBody(body,target),true);
  assert.equal(policy.validAdhesionBody({},target.replace('?','/'+id+'/pause?')),true);
});
test('Hostinger to Worker to the fixed runtime carries only server user and token',async()=>{
  let observed,calls=0;
  const env={IMPORT_TOKEN:secret,IMPORT_SERVICE:{fetch:async req=>{
    calls++;observed=req;return Response.json({ok:true,job:{id,profile:'natal'}},{status:202});
  }},DESC_SERVICE:{fetch:async()=>{throw Error('wrong service');}}};
  const middleware=proxy.createAdhesionMiddleware({connection:()=>({token:secret}),fetchImpl:(url,init)=>worker.fetch(new Request(url,init),env)});
  async function go(user,extra={}){
    let status,data;
    const req={method:'POST',originalUrl:target,body,headers:{'x-csrf-token':csrf,'content-type':'application/json','x-dominium-operator-id':'999',cookie:'not-forwarded'},
      dominiumSession:{user,csrf_hash:crypto.createHash('sha256').update(csrf).digest('hex')},dominiumUser:{...user,role:'controller'},...extra};
    const res={set(){return this;},status(s){status=s;return this;},json(d){data=d;return this;}};
    await middleware(req,res);return {status,data};
  }
  assert.equal((await go({id:8,role:'viewer'})).status,403);
  assert.equal((await go({id:8,role:'controller'},{body:{...body,mode:'live'}})).status,400);
  assert.equal(calls,0);
  assert.equal((await go({id:8,role:'controller'})).status,202);
  assert.equal(calls,1);
  assert.equal(observed.url,'http://127.0.0.1:8765'+target);
  assert.equal(observed.headers.get('x-dominium-operator-id'),'8');
  assert.equal(observed.headers.get('authorization'),'Bearer '+secret);
  assert.equal(observed.headers.get('cookie'),null);
  assert.equal(observed.headers.get('x-csrf-token'),null);
  assert.deepEqual(await observed.json(),body);
});
test('Worker rejects viewer, missing identity and mismatched city; no upstream calls',async()=>{
  let calls=0;
  const env={IMPORT_TOKEN:secret,IMPORT_SERVICE:{fetch:async()=>{calls++;throw Error('lost');}}};
  for(const [h,b,status] of [[{...headers,'x-dominium-role':'viewer'},body,403],[{...headers,'x-dominium-operator-id':''},body,403],[headers,{...body,profile:'recife'},400]]){
    const result=await worker.fetch(new Request('https://bridge.test'+target,{method:'POST',headers:h,body:JSON.stringify(b)}),env);
    assert.equal(result.status,status);
  }
  assert.equal(calls,0);
  const result=await worker.fetch(new Request('https://bridge.test'+target,{method:'POST',headers,body:JSON.stringify(body)}),env);
  assert.equal(result.status,502);assert.equal(calls,1);
});
test('front end distinguishes simulation, uncertain and confirmed rows',()=>{
  const rows=planner.serverJobRows({mode:'shadow',contracts:[{contract:'12345',state:'simulated'},{contract:'12346',state:'uncertain'},{contract:'12347',state:'done'}]});
  assert.match(rows[0].label,/sem envio/);assert.match(rows[1].label,/não reenviar/);assert.match(rows[2].label,/sem envio/);
});

test('panel uses server queue, survives reload and does not fallback or repeat lost POST',async()=>{
  const fs=await import('node:fs'),vm=await import('node:vm');
  const code=fs.readFileSync(new URL('../static/adhesion-batch.js',import.meta.url),'utf8');
  function harness({mode='live',existing=[],fail=false}={}){
    const ids=new Map(),calls=[];
    function node(){
      return {hidden:false,disabled:false,value:'',textContent:'',children:[],dataset:{},
        handlers:{},addEventListener(k,fn){this.handlers[k]=fn;},replaceChildren(...children){this.children=children;},
        append(child){this.children.push(child);},querySelector(){return null;}};
    }
    const doc={getElementById(id){if(!ids.has(id))ids.set(id,node());return ids.get(id);},createElement:node};
    const state={authUser:{id:8,role:'controller'},profile:'natal',profileEpoch:1,officialCloseEnabled:true,closeEnabled:true};
    const jobs=[...existing];
    const fakeRequest=async(path,opts={})=>{
      calls.push([path,opts.method||'GET']);
      if(opts.method==='POST'){
        if(fail)throw Error('lost');
        const j={id,profile:state.profile,day:'2026-12-17',mode,desired:'running',contracts:[{contract:'1234567',state:'queued'}],sends:[]};
        jobs.push(j);return {ok:true,job:j};
      }
      if(mode==='unknown')throw Error('no route');
      return {ok:true,mode,available:mode!=='legacy',profile:state.profile,jobs:jobs.filter(j=>j.profile===state.profile)};
    };
    let tick;
    const ctx={document:doc,state,elements:{date:{value:'2026-12-17'}},request:fakeRequest,
      apiUrlForProfile:(p,profile)=>p+'?profile='+profile,
      setInterval:fn=>{tick=fn;},Option:function(text,value){this.text=text;this.value=value;},
      localStorage:{getItem:()=>null,setItem:()=>{}},renderToaLiveStatus:()=>{},confirm:()=>true,console};
    vm.createContext(ctx);vm.runInContext(code,ctx);
    return {ids,calls,jobs,state,ctx,tick:()=>tick(),get:name=>doc.getElementById(name)};
  }
  const flush=()=>new Promise(resolve=>setImmediate(resolve));
  const h=harness();await flush();
  h.get('adhesionBatchInput').value='1234567';
  await h.get('adhesionBatchStart').handlers.click();await flush();
  assert.equal(h.calls.filter(x=>x[1]==='POST').length,1);
  assert.ok(h.calls.every(x=>x[0].startsWith('/api/adhesion-jobs')));
  const reload=harness({existing:h.jobs});await flush();
  assert.equal(reload.get('adhesionBatchJobs').value,id);
  assert.equal(reload.get('adhesionBatchResults').children.length,1);
  reload.get('adhesionBatchInput').value='1234567';
  reload.state.profile='recife';reload.state.profileEpoch++;
  reload.ctx.dominiumRenderAdhesionBatch();await flush();
  assert.equal(reload.get('adhesionBatchInput').value,'');
  assert.equal(reload.get('adhesionBatchResults').children.length,0);
  const lost=harness({fail:true});await flush();
  lost.get('adhesionBatchInput').value='1234567';
  await lost.get('adhesionBatchStart').handlers.click();await flush();
  assert.equal(lost.get('adhesionBatchStart').disabled,true);
  await lost.get('adhesionBatchStart').handlers.click();
  assert.equal(lost.calls.filter(x=>x[1]==='POST').length,1);
  const unknown=harness({mode:'unknown'});await flush();
  unknown.get('adhesionBatchInput').value='1234567';
  await unknown.get('adhesionBatchStart').handlers.click();
  assert.equal(unknown.get('adhesionBatchStart').disabled,true);
  assert.equal(unknown.calls.filter(x=>x[1]==='POST').length,0);
});
