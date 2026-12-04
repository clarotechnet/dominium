const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");
const sourcePath = process.env.ATLAS_TEST_SOURCE || path.join(__dirname,"..","integrations","toa_cloud_bridge","extension-central-2.6.3","content-atlas-main.js");
const source = fs.readFileSync(sourcePath,"utf8");
const cut = source.lastIndexOf("  startAtlasLeaderElection();");
assert.ok(cut > 0);
const exposed = source.slice(0,cut) + [
  "globalThis.api={atlasFieldCodes,atlasPaginationTruncated,atlasEquipmentIdentifiers,atlasEquipmentEvidence,pickBaixavel,summarizeHistoryRows,parseAtlasEquipment,queryAtlasDirectAttempt,queryAtlasDirect,hasUsefulResult,",
  "mock(fn){fetchAtlasDocument=fn.fetch;parseAtlasEquipment=fn.equipment;parseAtlasHistory=fn.history;atlasPageUrls=fn.pages||(()=>[]);},",
  "mockAttempt(fn){queryAtlasDirectAttempt=fn;}};})();"
].join("");
const A="ABCDEF000001", B="ABCDEF000002", C="ABCDEF000003", N="ABCDEF000010";
function init(){
 const context={window:{},location:{origin:"https://example.invalid"},URL,URLSearchParams,console,Set,Map,Date,BigInt,JSON,Array,String,Number,Boolean};
 vm.createContext(context);vm.runInContext(exposed,context);return context.api;
}
function eqAsset(ids=[A,B],bold=[B]){return {tipo_equipamento:"EMTA",modelo_equipamento:"MODELO TESTE",numero_serie:"SERIAL0000001",empresa_material:"TESTE",enderecaveis:ids,enderecaveis_negrito:bold,serial_encontrado:true};}
function row(date,contract,loc){return {data_alteracao:date,numero_contrato:contract,localizacao:loc,tipo_localizacao:"TESTE",estado:"ATIVO",operacao:"TESTE"};}
function setup(api,asset,rows=[]){
 api.mock({fetch:async()=>({doc:{body:{textContent:""},querySelectorAll:()=>[]}}),equipment:()=>asset,history:()=>rows});
}
test("exact identifier, one bold code",()=>{const a=init(),e=a.atlasEquipmentEvidence(eqAsset(),A,A);assert.equal(e.baixavel,B);assert.ok(e.identifiers.includes(A));});
test("query echo cannot prove identity",()=>{const a=init();assert.equal(a.atlasEquipmentEvidence(eqAsset([B],[B]),A,A).error,"atlas_identidade_nao_confirmada");});
test("neighbor must share requested identifier on same row",()=>{const a=init();assert.equal(a.atlasEquipmentEvidence(eqAsset([B],[B]),A,B).error,"atlas_alias_nao_confirmado");assert.equal(a.atlasEquipmentEvidence(eqAsset(),A,B).baixavel,B);});
test("multiple bold codes are ambiguous",()=>{const a=init();assert.equal(a.atlasEquipmentEvidence(eqAsset([A,B,C],[B,C]),A,A).error,"atlas_serial_baixavel_ambiguo");});
test("no bold code does not invent one",()=>{const a=init();assert.equal(a.atlasEquipmentEvidence(eqAsset([A,B],[]),A,A).error,"atlas_serial_baixavel_nao_confirmado");});
test("bold code outside equipment rejected",()=>{const a=init();assert.equal(a.atlasEquipmentEvidence(eqAsset([A,B],[C]),A,A).error,"atlas_identidade_nao_confirmada");});
test("formatted MAC and token boundaries",()=>{const a=init();const ids=a.atlasFieldCodes("AB:CD:EF:00:00:01");assert.ok(ids.includes(A));assert.equal(a.atlasFieldCodes("X".repeat(40)+"12345678").length,0);});
test("latest stock wins over historical customer contract even when out of order",()=>{const a=init(),s=a.summarizeHistoryRows([row("01/12/2026 10:00:00","1234567","CLIENTE"),row("04/12/2026 10:00:00","","ESTOQUE")]);assert.equal(s.selectedRow.localizacao,"ESTOQUE");assert.equal(s.selectedRow.numero_contrato,"");assert.equal(s.historicalContractRow.numero_contrato,"1234567");assert.equal(s.historyOrderVerified,true);});
test("same timestamp conflicting histories are not confirmed",()=>{const a=init(),s=a.summarizeHistoryRows([row("04/12/2026 10:00:00","1234567","CLIENTE"),row("04/12/2026 10:00:00","","ESTOQUE")]);assert.equal(s.historyOrderVerified,false);assert.equal(s.selectedRow,null);});
test("invalid calendar date does not become a verified movement",()=>{const a=init(),s=a.summarizeHistoryRows([row("31/11/2026 10:00:00","1234567","CLIENTE")]);assert.equal(s.historyOrderVerified,false);});
test("direct lookup emits verified evidence and separate historical contract",async()=>{const a=init();setup(a,eqAsset(),[row("01/12/2026 10:00:00","1234567","CLIENTE"),row("04/12/2026 10:00:00","","ESTOQUE")]);const r=await a.queryAtlasDirectAttempt(A,A);assert.equal(r.ok,true);assert.equal(r.identity_verified,true);assert.equal(r.serial_baixavel,B);assert.equal(r.numero_contrato,"");assert.equal(r.contrato_historico,"1234567");assert.equal(r.localizacao,"ESTOQUE");assert.equal(r.current_owner_verified,false);assert.equal(a.hasUsefulResult(r),true);});
test("direct result cannot accept unrelated equipment",async()=>{const a=init();setup(a,eqAsset([B],[B]),[row("04/12/2026 10:00:00","1234567","CLIENTE")]);const r=await a.queryAtlasDirectAttempt(A,A);assert.equal(r.ok,false);assert.equal(r.error,"atlas_identidade_nao_confirmada");});
test("history alone cannot prove the serial",async()=>{const a=init();setup(a,null,[row("04/12/2026 10:00:00","1234567","CLIENTE")]);const r=await a.queryAtlasDirectAttempt(A,A);assert.equal(r.ok,false);});
test("alias rejection stays distinguishable from no records",async()=>{const a=init();let calls=0;a.mockAttempt(async(req,q,f,offset)=>{calls++;return {ok:false,error:offset===-3?"atlas_alias_nao_confirmado":"nenhum_registro_encontrado"};});const r=await a.queryAtlasDirect(N);assert.equal(r.error,"atlas_alias_nao_confirmado");assert.ok(calls>3);});
test("legacy payload with echoed serial is not useful",()=>{const a=init();assert.equal(a.hasUsefulResult({ok:true,serial_encontrado:true,serial_baixavel:B}),false);});

function cell(text,bold=[],tag="TD"){
 return {textContent:text,tagName:tag,style:{},getAttribute:()=>"",querySelectorAll:()=>bold.map(code=>cell(code,[],"B"))};
}
function tableDoc(assets){
 const header=["Tipo de equipamento","Modelo do equipamento","Numero de serie","Enderecavel","Empresa material"];
 const rows=[{tagName:"TR",children:header.map(x=>cell(x,[],"TH"))},
   ...assets.map(x=>({tagName:"TR",children:[cell(x.tipo_equipamento),cell(x.modelo_equipamento),cell(x.numero_serie),cell(x.enderecaveis.join(" "),x.enderecaveis_negrito),cell(x.empresa_material)]}))];
 return {querySelectorAll:selector=>selector==="table"?[{children:rows}]:[]};
}
test("real table parser rejects unrelated row",()=>{const a=init();assert.throws(()=>a.parseAtlasEquipment(tableDoc([eqAsset([B],[B])]),A),/atlas_identidade_nao_confirmada/);});
test("real table parser rejects distinct matching equipment rows",()=>{const a=init();assert.throws(()=>a.parseAtlasEquipment(tableDoc([eqAsset(),{...eqAsset(),numero_serie:"SERIAL0000002"}]),A),/atlas_identidade_ambigua/);});
test("real table parser preserves one proven equipment row",()=>{const a=init();const result=a.parseAtlasEquipment(tableDoc([eqAsset([C],[C]),eqAsset()]),A);assert.equal(result.serial_encontrado,true);assert.equal(result.numero_serie,"SERIAL0000001");assert.equal(a.atlasEquipmentEvidence(result,A,A).baixavel,B);});
test("pagination beyond configured limit is explicitly incomplete",()=>{const a=init(),doc={querySelectorAll:()=>[{getAttribute:()=>"/fixture?pageNumber=21"}]};assert.equal(a.atlasPaginationTruncated(doc,"https://example.invalid/fixture"),true);});

test("missing latest location must not reuse older location",async()=>{
 const a=init();setup(a,eqAsset(),[row("01/12/2026 10:00:00","1234567","CLIENTE"),row("04/12/2026 10:00:00","","")]);
 const r=await a.queryAtlasDirectAttempt(A,A);
 assert.equal(r.ok,true);assert.equal(r.localizacao,"");assert.equal(r.localizacao_final,"");
 assert.equal(r.localizacoes_anteriores[0],"CLIENTE");
 assert.match(r.texto_formatado,/Ultima localizacao registrada: -/);
 assert.match(r.texto_formatado,/Localizacoes anteriores: CLIENTE/);
});
test("direct output separates older locations from latest event",async()=>{
 const a=init();setup(a,eqAsset(),[row("01/12/2026 10:00:00","1234567","CLIENTE"),row("04/12/2026 10:00:00","","ESTOQUE")]);
 const r=await a.queryAtlasDirectAttempt(A,A);
 assert.equal(r.localizacao_final,"ESTOQUE");assert.match(r.texto_formatado,/Ultima localizacao registrada: ESTOQUE\n/);
 assert.match(r.texto_formatado,/Localizacoes anteriores: CLIENTE/);
});
