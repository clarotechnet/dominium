"use strict";
const test=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const {plan,prepareSend}=require("../integrations/adhesion_batch/planner.cjs");
const date="2026-12-17", contract="1234567", aid="12345";
function fixture(profile="natal", services=["ADESAO - INSTALACAO DE ASSINATURA"]) {
  const routes={natal:"NTL-DMV",recife:"JCR-DMV",fortaleza:"FTZ-DMV_01"};
  const city={natal:"NATAL",recife:"RECIFE",fortaleza:"FORTALEZA"}[profile];
  const route=routes[profile];
  const orders=services.map((service,i)=>({
    id_os:i+1,num_os:String(2600000001+i),contract,service,status:"EM CAMPO",city,
    operation_source:"toa_import",approved_state_hash:"a".repeat(64),
    operation_identity:{profile_key:profile,contract,activity_id:aid,city,project_id:"technet"},
    import_scope:{source_file:"Atividades-"+route+"_17_12_26.csv",source_hash:"b".repeat(64),expected_profile_key:profile},
    operation_blockers:[],
  }));
  const capture={aid,contract,route,city,current_toa_provider_confirmed:true,scheduled_date:date,
    activity_status:"completed",decision:"candidate_after_validation",materials_complete:true,
    assigned_technician:{name:"Teste",external_id:"Z000001",id:"10"},
    installed_equipment:[],removed_equipment:[],customer_equipment:[],materials:[],
    tasks:orders.map(o=>({os_number:o.num_os,status:"E",close_code:"409"})),
    imperium_matches:orders,validation_errors:[],operation_blockers:[]};
  const payload={profile,resolved_contract:contract,query_type:"contract",results:[capture],
    imperium_refresh:{refreshed:true},imperium_all_orders:orders};
  const closeCodes=[{code:"409",productive:true},{code:"706",productive:true},
    {code:"106",productive:false},{code:"400",productive:false},{code:"533",productive:false},
    {code:"102",productive:false}];
  return {profile,date,contract,orders,payload,capture,closeCodes,records:[]};
}
test("backend rules are verbatim browser helpers (fail if rules drift)",()=>{
  const read=p=>fs.readFileSync(path.resolve(__dirname,p),"utf8").replace(/\r\n/g,"\n");
  const browser=read("../static/app.js"), worker=read("../integrations/adhesion_batch/planner.cjs");
  const rules=worker.split("// BEGIN BROWSER RULES (parity-tested)\n")[1].split("\n// END BROWSER RULES")[0];
  const blocks=rules.match(/^(?:function \w+\(.*?^}|const \w+ = .*?^[}\]];)/gms);
  assert.equal(blocks.length,33);
  for (const block of blocks) assert.ok(browser.includes(block),"Rule drift: "+block.split("\n")[0]);
});
test("signature code-only in all three homologated cities, with exact scope",()=>{
  for (const profile of ["natal","recife","fortaleza"]) {
    const f=fixture(profile), result=plan(f);
    assert.equal(result.candidates.length,1);
    const prepared=prepareSend({...f,candidate:result.candidates[0]});
    assert.equal(prepared.body.profile,profile);
    assert.equal(prepared.body.transport,"official_http");
    assert.equal(prepared.body.adhesion_batch,true);
    assert.deepEqual(prepared.body.installed_equipment,[]);
    assert.deepEqual(prepared.body.materials,[]);
    assert.equal(prepared.body.code,"409");
    assert.throws(()=>prepareSend({...f,orders:[{...f.orders[0],approved_state_hash:"",status:"CONCLUIDA"}],candidate:result.candidates[0]}));
  }
});
test("Virtua owns one physical EMTA and materials; VoIP companion does not duplicate them",()=>{
  const f=fixture("natal",["ADESAO - INSTALAR PONTO VIRTUA","ADESAO - INSTALAR PONTO VOIP","ADESAO - INSTALACAO DE ASSINATURA"]);
  f.capture.installed_equipment=[{type:"EMTA",serial:"AABBCC112233"}];
  f.capture.materials=[{code:"22026219",quantity:10,description:"CABO COAXIAL"},
    {code:"22026219",quantity:2,description:"CABO COAXIAL"},{code:"22057705",quantity:1,description:"FONTE"}];
  const result=plan(f);
  assert.equal(result.candidates.length,3);
  const sends=result.candidates.map(candidate=>prepareSend({...f,candidate}).body);
  assert.deepEqual(sends[0].installed_equipment,[{serial:"AABBCC112233",type:"emta"}]);
  assert.deepEqual(sends[0].materials.map(x=>[x.code,x.quantity]),[["22026219",12]]);
  for (const companion of sends.slice(1)) {
    assert.deepEqual(companion.installed_equipment,[]);
    assert.deepEqual(companion.materials,[]);
  }
});
test("standalone VOIP does not reinstall the same customer EMTA",()=>{
  const f=fixture("recife",["ADESAO - INSTALAR PONTO VOIP"]);
  f.capture.installed_equipment=[{type:"EMTA",serial:"AABBCC112233"}];
  f.capture.customer_equipment=[{type:"EMTA",serial:"AABBCC112233"}];
  f.capture.materials=[{code:"22026219",quantity:5,description:"CABO"}];
  const [candidate]=plan(f).candidates;
  const body=prepareSend({...f,candidate}).body;
  assert.deepEqual(body.installed_equipment,[]);
  assert.equal(body.materials[0].quantity,5);
});
test("missing serialized equipment, ADM, wrong date or unverified regional executor block",()=>{
  const missing=fixture("natal",["ADESAO - INSTALAR PONTO VIRTUA"]);
  assert.throws(()=>plan(missing),/EMTA|Serial/);
  for (const change of [
    f=>f.capture.route="FTZ-DMV_ADM",
    f=>f.capture.scheduled_date="2026-12-16",
    f=>f.capture.current_toa_provider_confirmed=false,
    f=>f.orders[0].import_scope.source_hash="",
  ]) {
    const f=fixture("fortaleza");change(f);assert.throws(()=>plan(f));
  }
});
test("400 and 533 retain their codes while known mappings use Imperium code",()=>{
  for (const [reported,expected] of [["400","400"],["533","533"],["126","102"]]) {
    const f=fixture();
    f.capture.tasks[0].close_code=reported;
    const [candidate]=plan(f).candidates;
    assert.equal(prepareSend({...f,candidate}).body.code,expected);
  }
});
