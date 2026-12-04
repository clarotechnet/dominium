const test=require("node:test"),assert=require("node:assert/strict");
const {atlasEvidenceConflict,consolidarResultadosAtlasEquipamentos,formatarRespostaAtlasContratoEmta,formatarBlocoComprovanteAtlas}=require("./atlasMultiResult");
const A="ABCDEF000001",B="ABCDEF000002",C="ABCDEF000003",N="SERIAL0000001",M="SERIAL0000002";
function fixture({requested=A,serial=B,number=N,ids=[A,B],contract="1234567"}={}){
 return {ok:true,identity_evidence_version:1,identity_verified:true,serial_encontrado:true,
 serial_baixavel_confirmado:true,serial_consultado:requested,serial_consulta_atlas:requested,
 numero_serie:number,enderecaveis:ids,enderecaveis_negrito:[serial],
 identificadores_confirmados:[number,...ids],serial_baixavel:serial,
 numero_contrato:contract,historico_ordem_confirmada:true,tipo_equipamento:"EMTA",modelo_equipamento:"TESTE",
 current_owner_verified:false,current_contract_verified:false,partial:false};
}
test("same proven asset deduplicated",()=>{const entries=[{resultado:fixture()},{resultado:fixture({requested:B})}];assert.equal(atlasEvidenceConflict(entries),false);assert.equal(consolidarResultadosAtlasEquipamentos(entries).length,1);});
test("shared identifier across different physical assets is not merged or recommended",()=>{const r=fixture(),s=fixture({requested:A,serial:C,number:M,ids:[A,C]});const entries=[{resultado:r},{resultado:s}];assert.equal(atlasEvidenceConflict(entries),true);assert.equal(consolidarResultadosAtlasEquipamentos(entries).length,0);assert.match(formatarRespostaAtlasContratoEmta(r,entries),/divergentes/);assert.match(formatarBlocoComprovanteAtlas(r,entries),/nao confirmado/);});
test("new evidence cannot be mixed with legacy data",()=>{assert.equal(atlasEvidenceConflict([{resultado:fixture()},{resultado:{serial_consultado:A,serial_baixavel:C}}]),true);});
test("historical contract alone cannot produce receipt",()=>{const r=fixture({contract:""});r.contrato_historico="1234567";assert.match(formatarBlocoComprovanteAtlas(r,[{resultado:r}]),/contrato na ultima movimentacao nao confirmado/);});
test("different equipment contracts cannot share a primary receipt",()=>{const r=fixture(),s=fixture({requested:C,serial:C,number:M,ids:[C],contract:"7654321"});assert.equal(atlasEvidenceConflict([{resultado:r},{resultado:s}]),true);});
