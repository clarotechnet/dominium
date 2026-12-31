"use strict";
const test=require("node:test"),assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path");
const source=fs.readFileSync(path.join(__dirname,"../static/app.js"),"utf8");
const extract=(start,end)=>source.slice(source.indexOf(start),source.indexOf(end,source.indexOf(start)));
function harness(profile, overrides={}, scopeOverrides={}, captureOverrides={}) {
  const state={profile,profileEpoch:4,adhesionBatchRunning:true,officialCloseEnabled:true,closeEnabled:true,orders:[],closeCodes:[{code:"106",productive:false}],authUser:{},...overrides};
  const date="2026-11-24";
  const order={id_os:1,num_os:"2612345678",contract:"12345678",service:"ADESAO",status:"EM CAMPO",approved_state_hash:"hash",operation_source:"toa_import",operation_identity:{profile_key:profile,contract:"12345678",activity_id:"123"},import_scope:{expected_profile_key:profile,source_hash:"source"}};
  const capture={contract:order.contract,aid:"123",scheduled_date:date,city:"FORTALEZA",current_toa_provider_confirmed:true,...captureOverrides};
  const calls=[];
  const execute=new Function("state","elements","request",[
    'const normalize=x=>String(x||"").toUpperCase(); const defaultMovement=()=>"none"; const apiUrl=x=>x;',
    extract("function validToaCloseSnapshot(","function syncToaLiveOrderSnapshots("),
    extract("async function executeDirectAutoClose(","async function processAutoCloseCandidate("),
    'return executeDirectAutoClose;'
  ].join("\n"))(state,{date:{value:date}},async (url,options)=>{calls.push({url,body:JSON.parse(options.body)});return {confirmed:true};});
  const candidate={order,capture,task:{close_code:"106"},code:"106",batchAdhesion:true,batchCodeOnly:true,batchScope:{profile,date,epoch:4,...scopeOverrides}};
  return {execute,candidate,calls};
}
test("Fortaleza validated batch reaches the official close transport",async()=>{
  const {execute,candidate,calls}=harness("fortaleza");
  assert.equal(await execute(candidate),true);
  assert.equal(calls.length,1);
  assert.equal(calls[0].body.profile,"fortaleza");
  assert.equal(calls[0].body.adhesion_batch,true);
  assert.equal(calls[0].body.transport,"official_http");
});
test("unapproved city, changed scope, invalid snapshot or disabled authorization never sends",async()=>{
  for(const [profile,overrides,scopeOverrides,captureOverrides] of [
    ["mossoro",{}, {},{}],
    ["fortaleza",{officialCloseEnabled:false},{},{}],
    ["fortaleza",{closeEnabled:false},{},{}],
    ["fortaleza",{adhesionBatchRunning:false},{},{}],
    ["fortaleza",{}, {profile:"recife"},{}],
    ["fortaleza",{}, {epoch:3},{}],
    ["fortaleza",{}, {date:"2026-11-23"},{}],
    ["fortaleza",{}, {},{aid:"wrong"}]
  ]){
    const {execute,candidate,calls}=harness(profile,overrides,scopeOverrides,captureOverrides);
    assert.equal((await execute(candidate)).humanReview,true);
    assert.equal(calls.length,0);
  }
});