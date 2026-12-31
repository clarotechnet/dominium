const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const src=fs.readFileSync(path.join(__dirname,'..','static','app.js'),'utf8').replace(/\r\n/g,'\n');
function extract(name,async=false){
  const start=src.indexOf((async?'async ':'')+'function '+name+'(');
  assert.ok(start>=0);
  const end=src.indexOf('\n}\n',start);
  assert.ok(end>start);
  return src.slice(start,end+2);
}
function context(extra={}){
 const t=vm.createContext({console,AbortController,setTimeout,clearTimeout,...extra});
 vm.runInContext(extract("importBatchSummary")+"\n"+extract("importBatchDetail")+"\n"+extract("request",true)+"\n"+extract("commitImportFile",true),t);
 return t;
}
const row=(os,status,imported=false)=>({os_number:String(os),contract:"1234567",import_status:status,imported});
const partial={ok:false,partial:true,requires_human:true,count:3,imported:0,already_existing:2,not_imported:1,orders:[row(1,"PRESENTE NO IMPERIUM"),row(2,"OS J\u00c1 CADASTRADA"),row(3,"RESULTADO NAO CONFIRMADO")],retry_os_numbers:[]};
test('partial structured response is accurate and does not invent a retry',()=>{
 const ctx=context(), s=ctx.importBatchSummary(partial);
 assert.equal(s.imported,0);assert.equal(s.existing,2);assert.equal(s.pending,1);assert.equal(s.partial,true);assert.equal(s.retry.length,0);
 assert.match(ctx.importBatchDetail(s),/0 importadas; 2 j\u00e1 presentes; 1 pendentes/);
 assert.match(ctx.importBatchDetail(s),/n\u00e3o reenvie/);
});
test('legacy response derives existing count only from consistent batch data',()=>{
 const ctx=context(),p={...partial,already_existing:undefined,imported:1,not_imported:0,ok:true,partial:false,requires_human:false};
 const s=ctx.importBatchSummary(p);assert.equal(s.existing,2);assert.equal(s.partial,false);
});
test('malformed counts/duplicates rejected',()=>{
 const ctx=context();
 for(const p of [{...partial,count:4},{...partial,already_existing:1},{...partial,orders:[partial.orders[0],partial.orders[0],partial.orders[2]]},{ok:false,error:'x'}])assert.equal(ctx.importBatchSummary(p),null);
});
test('only explicit safe retry list, never present orders',()=>{
 const ctx=context(),p={...partial,retry_os_numbers:['1','2','3','3','9']};
 assert.equal(ctx.importBatchSummary(p).retry.join(','),'3');
});
function network(payload,status=200){
 const events=[];
 const ctx=context({secureRequestOptions:o=>o,fetch:async()=>({ok:status>=200&&status<300,status,json:async()=>payload}),
 operationVisualState:(phase,label,detail,token)=>{events.push({phase,label,detail});return token||'token';},state:{},showAuthGate(){},normalize:String});
 return {ctx,events};
}
test('HTTP 200 partial return preserved only for opted-in import route; not success animation',async()=>{
 const {ctx,events}=network(partial);
 assert.equal(await ctx.request('/api/imports/commit',{acceptImportResult:true,operation:{}}),partial);
 assert.equal(events.at(-1).phase,'error');assert.match(events.at(-1).detail,/2 j\u00e1 presentes/);
 await assert.rejects(()=>ctx.request('/api/orders/123/close',{acceptImportResult:true}),/Falha HTTP 200/);
});
test('HTTP non-2xx never accepted even with batch shape',async()=>{
 const {ctx}=network(partial,503);
 await assert.rejects(()=>ctx.request('/api/imports/commit',{acceptImportResult:true}),/Falha HTTP 503/);
});
test('invalid HTTP 200 import payload has safe explicit explanation',async()=>{
 const {ctx}=network({ok:false});
 await assert.rejects(()=>ctx.request('/api/imports/commit',{acceptImportResult:true}),/confira o hist\u00f3rico antes de repetir/);
});
function importContext(payload,selected=['1','2','3']){
 const record=[];
 const state={importFile:{name:'test.csv'},importPreview:{orders:partial.orders.map(x=>({os_number:x.os_number,contract:x.contract})),import_scope:{}},importTarget:'rn',selectedImportOs:new Set(selected),importLoading:false};
 const ctx=context({state,fileAsBase64:async()=> 'YQ==',renderImportPreview(){},showToast:(msg,t)=>record.push({msg,t}),semiAutoWakeAwaitingImperiumImports(){},secureRequestOptions:o=>o,fetch:async()=>({ok:true,status:200,json:async()=>payload}),operationVisualState:()=> 'token',showAuthGate(){},normalize:String});
 return {ctx,state,record};
}
test('commit keeps individual partial statuses and stops full re-send',async()=>{
 const {ctx,state,record}=importContext(partial);
 await ctx.commitImportFile();
 assert.equal(state.importResult.partial,true);assert.equal(state.importResult.not_imported,1);
 assert.equal(state.importResult.already_existing,2);assert.equal(state.importResult.retry_os_numbers.length,0);
 assert.equal(state.importPreview.orders[2].import_status,'RESULTADO NAO CONFIRMADO');
 assert.equal(record.at(-1).t,'warning');
});
test('subset counts only returned orders; never counts unselected as failed',async()=>{
 const p={...partial,count:1,already_existing:0,not_imported:1,orders:[partial.orders[2]]};
 const {ctx,state}=importContext(p,['3']);
 await ctx.commitImportFile();
 assert.equal(state.importResult.count,1);assert.equal(state.importResult.not_imported,1);assert.equal(state.importResult.scopeMismatch,false);
 assert.equal(state.importPreview.orders.length,3);
});
test('unexpected returned scope warns and suppresses explicit retry',async()=>{
 const {ctx,state}=importContext({...partial,retry_os_numbers:['3']},['3']);
 await ctx.commitImportFile();
 assert.equal(state.importResult.scopeMismatch,true);assert.equal(state.importResult.retry_os_numbers.length,0);
});
