"use strict";
const test=require("node:test"), assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path");
const {selectCandidates,runBatch}=require("../static/adhesion-batch.js");
const source=fs.readFileSync(path.join(__dirname,"../static/app.js"),"utf8");
const day="2026-12-09",contract="400001",aid="300001";
const build=(profile)=>{
 const route=profile==="natal"?"NTL-DMV":profile==="recife"?"JCR-DMV":profile==="mossoro"?"MRO-DMV":"FTZ-DMV";
 const prefix=route.split("-")[0];
 const row=(id,service)=>({id_os:id,num_os:String(200000+id),contract,service,status:"EM CAMPO",operation_source:"toa_import",technician_login:"Z123456",operation_identity:{profile_key:profile,contract,activity_id:aid,city:profile},approved_state_hash:"a".repeat(64),import_scope:{source_file:"Atividades-"+prefix+"-DMV_09_12_26.csv",source_hash:"b".repeat(64),expected_profile_key:profile}});
 const primary=row(1,"MUDANCA DE PACOTE"),other=row(2,"MUDANCA DE PACOTE"),companion=row(3,"INSTALACAO DE CABO GPON");
 const capture={aid,contract,route,scheduled_date:day,activity_status:"completed",decision:"candidate_after_validation",materials_complete:true,installed_equipment:[],removed_equipment:[],materials:[],tasks:[{os_number:primary.num_os,status:"N",close_code:"110"},{os_number:other.num_os,status:"N",close_code:"110"},{os_number:companion.num_os,imperium_only:true}],imperium_matches:[primary,other],inherited_close_candidates:[{inherited:true,num_os:companion.num_os,close_code:"110",source_os_numbers:[primary.num_os,other.num_os],order:companion}]};
 const payload={ok:true,profile,resolved_contract:contract,results:[capture],imperium_refresh:{refreshed:true}};
 const rows=[primary,other,companion],scope={profile,contract,date:day,epoch:1};
 const deps={complete:s=>s==="completed",executed:s=>s==="N",route:()=>route,valid:()=>true,knownCode:c=>c==="110",productive:()=>false,assign:()=>{},equipment:()=>assert.fail("No inventory"),materials:a=>a||[]};
 return {rows,capture,payload,scope,deps,primary,other,companion};
};
test("Natal batch uses server proof for a missing GPON with two explicit improductive tasks",async()=>{
 const f=build("natal"),c=selectCandidates(f.payload,f.rows,f.scope,f.deps);
 assert.deepEqual(c.map(v=>v.numOs),f.rows.map(v=>v.num_os));
 assert.ok(c.every(v=>v.batchCodeOnly&&v.code==="110"));
 assert.equal(c[2].inherited,true);
 assert.deepEqual(c[2].inheritedSourceOs,[f.primary.num_os,f.other.num_os]);
 const sends=[];
 await runBatch([contract],{active:()=>true,update:()=>{},prepare:async()=>c,send:async v=>{sends.push(v.numOs);return {pending:true,requestId:"pending"}},confirm:async()=>"pending"});
 assert.deepEqual(sends,[f.primary.num_os]);
});
test("batch rejects an unproven or productive missing task",()=>{
 const f=build("natal");f.payload.imperium_refresh.refreshed=false;
 assert.throws(()=>selectCandidates(f.payload,f.rows,f.scope,f.deps));
 f.payload.imperium_refresh.refreshed=true;f.capture.inherited_close_candidates[0].close_code="409";
 assert.throws(()=>selectCandidates(f.payload,f.rows,f.scope,f.deps));
});
const extract=(a,b)=>source.slice(source.indexOf(a),source.indexOf(b));
const factory=new Function("state","request","elements","sleep","localDate","apiUrlForProfile",
 "function semiAutoRouteMatchesJob(){return true;} function disconnectActivityComplete(){return true;} function disconnectTaskExecuted(s){return s==='N';} function toaLiveImperiumMatch(c,t){return c.imperium_matches.find(o=>o.num_os===t.os_number);} function semiAutoAssignMaterialOwners(){} function validToaCloseSnapshot(o,c){return o.operation_identity.profile_key===state.profile&&o.operation_identity.activity_id===c.aid;}"+
 extract("function adhesionImperiumCode(","function adhesionRole(")+extract("function semiAutoCandidates(","function semiAutoMaterialGroupKey(")+extract("async function semiAutoResolveInheritedSource(","async function executeDirectAutoClose(")+"return {semiAutoCandidates,semiAutoResolveInheritedSource};");
test("official automatic queue handles server-approved companions across all four profiles",async()=>{
 for(const profile of ["natal","recife","fortaleza","mossoro"]){
  const f=build(profile);
  const state={profile,profileEpoch:1,autoCloseMode:true,closeEnabled:true,officialCloseEnabled:true,closeCodes:[{code:"110",productive:false},{code:"409",productive:true}]};
  const sourceRecord={num_os:f.primary.num_os,contract,state:"confirmed",close_code:"110"};
  let records=[sourceRecord];
  const api=factory(state,async()=>({records,date:day}),{date:{value:day}},async()=>{},()=>day,p=>p);
  const job={contract,profile,osNumbers:f.rows.map(r=>r.num_os),isDisconnect:false};
  const candidates=api.semiAutoCandidates(f.payload,job);
  assert.equal(candidates.length,3);assert.equal(candidates[2].inherited,true);
  assert.equal((await api.semiAutoResolveInheritedSource(candidates[2])).source,f.primary.num_os);
  records=[{...sourceRecord,state:"pending"}];await assert.rejects(api.semiAutoResolveInheritedSource(candidates[2]),/nao confirmada/);
  records=[sourceRecord,{num_os:f.companion.num_os,state:"pending"}];await assert.rejects(api.semiAutoResolveInheritedSource(candidates[2]),/nao reenviar/);
  assert.equal(api.semiAutoCandidates(f.payload,{...job,isDisconnect:true}).length,2);
  assert.equal(api.semiAutoCandidates({...f.payload,imperium_refresh:{refreshed:false}},job).length,2);
  f.capture.inherited_close_candidates[0].close_code="409";assert.equal(api.semiAutoCandidates(f.payload,job).length,2);
 }
});
