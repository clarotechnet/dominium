'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {fortalezaCandidates,fortalezaCloseBody}=require('../static/adhesion-batch.js');
const row={contract:'5507751',num_os:'2668212768',id_os:9,status:'EM CAMPO',city:'FORTALEZA',
  operation_source:'imperium_cache',operation_blockers:[],approved_state_hash:'a'.repeat(64),
  manual_scope:{profile_key:'fortaleza',state_hash:'a'.repeat(64)}};
const activity={contract:row.contract,aid:'206609914',city:'FORTALEZA',route_name:'FTZ-DMV_01',
  scheduled_date:'2026-11-28',activity_status:'complete',found:true,validation_errors:[],operation_blockers:[],
  installed_equipment:[],removed_equipment:[],materials:[],imperium_matches:[row],
  tasks:[{os_number:row.num_os,status:'N',close_code:'106'}]};
const response=a=>({ok:true,profile:'fortaleza',contract:row.contract,results:[a]});
const select=a=>fortalezaCandidates(response(a),[row],row.contract,activity.scheduled_date,code=>code==='409');
test('explicit historical code-only OS can be selected',()=>{
  const {candidates,ignored,held}=select(activity);
  assert.equal(candidates.length,1);assert.equal(ignored.length,0);assert.equal(held.length,0);
  const body=fortalezaCloseBody(candidates[0],row);
  assert.equal(body.transport,'datasnap');assert.equal(body.code,'106');assert.equal(body.scheduled_date,'2026-11-28');
  assert.deepEqual(body.materials,[]);assert.deepEqual(body.installed_equipment,[]);assert.deepEqual(body.removed_equipment,[]);
});
test('productive OS is ignored and never selected',()=>{
  const result=select({...activity,tasks:[{os_number:row.num_os,status:'E',close_code:'409'}],materials:[{}]});
  assert.equal(result.candidates.length,0);assert.equal(result.ignored.length,1);
});
test('inventory, unsupported or absent exact task, duplicates are held',()=>{
  for(const a of [{...activity,materials:[{}]},{...activity,installed_equipment:[{}]},
    {...activity,tasks:[]},{...activity,tasks:[...activity.tasks,...activity.tasks]},
    {...activity,tasks:[{os_number:row.num_os,status:'N',close_code:'302'}]}]){
    const result=select(a);assert.equal(result.candidates.length,0);assert.equal(result.held.length,1);
  }
});
test('wrong activity scope and stale approval are blocked',()=>{
  for(const a of [{...activity,city:'NATAL'},{...activity,scheduled_date:'2026-11-29'},
    {...activity,route_name:'NTL-DMV'},{...activity,validation_errors:['bad']}])assert.throws(()=>select(a));
  assert.throws(()=>fortalezaCloseBody(select(activity).candidates[0],{...row,approved_state_hash:'b'.repeat(64)}));
});

test('Fortaleza batch reuses initial snapshot and removes only confirmed OS',()=>{
  const {fortalezaBatchSnapshot}=require('../static/adhesion-batch.js');
  const snapshot=fortalezaBatchSnapshot({orders:[row,{...row,contract:'9999999',num_os:'2222222222',id_os:10}]});
  assert.equal(snapshot.forContract(row.contract).length,1);
  assert.equal(snapshot.get(row.num_os).id_os,9);
  snapshot.remove(row.num_os);
  assert.equal(snapshot.forContract(row.contract).length,0);
  assert.equal(snapshot.forContract('9999999').length,1);
  assert.throws(()=>fortalezaBatchSnapshot({orders:[row],stale:true}));
});

test('diagnostics distinguish an unsupported catalog code from absent or divergent task',()=>{
  const catalog=code=>code==="209"?{description:"NAP Lotada",productive:false}:null;
  const a={...activity,tasks:[{os_number:row.num_os,status:"N",close_code:"209"}]};
  const result=fortalezaCandidates(response(a),[row],row.contract,activity.scheduled_date,()=>false,catalog);
  assert.equal(result.candidates.length,0);
  assert.match(result.held[0],/209.*improdutivo no catalogo.*DataSnap nao homologado/);
  const absent=select({...activity,tasks:[]});
  assert.match(absent.held[0],/tarefa ausente.*nenhum codigo presumido/);
  const divergent=select({...activity,tasks:[{os_number:row.num_os,status:"E",close_code:"106"}]});
  assert.match(divergent.held[0],/106.*status TOA divergente/);
});

test('four confirmed capture codes are selected and 209 remains blocked',()=>{
  for(const code of ['107','206','211','305']){
    const r=select({...activity,tasks:[{os_number:row.num_os,status:'N',close_code:code}]});
    assert.equal(r.candidates.length,1);
    assert.equal(fortalezaCloseBody(r.candidates[0],row).code,code);
  }
  assert.equal(select({...activity,tasks:[{os_number:row.num_os,status:'N',close_code:'209'}]}).candidates.length,0);
});
