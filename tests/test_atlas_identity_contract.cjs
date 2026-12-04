const test=require("node:test"),assert=require("node:assert/strict");
const {validatedAtlasIdentity,matchesAtlasPayload}=require("../integrations/serial_consult/atlas_identity_contract");
const A="ABCDEF000001",B="ABCDEF000002",N="SERIAL0000001";
function fixture(){return {ok:true,identity_evidence_version:1,identity_verified:true,serial_encontrado:true,
 serial_baixavel_confirmado:true,serial_consultado:A,serial_consulta_atlas:A,numero_serie:N,
 enderecaveis:[A,B],enderecaveis_negrito:[B],identificadores_confirmados:[N,A,B],
 serial_baixavel:B,numero_contrato:"1234567",historico_ordem_confirmada:true,
 current_owner_verified:false,current_contract_verified:false,partial:false};}
test("verified same-row result accepted",()=>assert.equal(matchesAtlasPayload({ok:true,serial:A,resultado:fixture()},[A]),true));
test("legacy echoed serial rejected",()=>assert.equal(matchesAtlasPayload({ok:true,serial:A,resultado:{serial_consultado:A,serial_baixavel:B}},[A]),false));
test("new marker alone cannot invent identity",()=>{const r=fixture();r.enderecaveis=[B];assert.equal(validatedAtlasIdentity(r,A),null);});
test("multiple bold codes rejected",()=>{const r=fixture();r.enderecaveis_negrito=[A,B];assert.equal(validatedAtlasIdentity(r,A),null);});
test("explicit alias has same-row evidence",()=>{const r=fixture();r.serial_consulta_atlas=B;assert.equal(validatedAtlasIdentity(r,A).serial,B);});
test("outer request mismatch rejected",()=>assert.equal(matchesAtlasPayload({ok:true,serial:B,resultado:fixture()},[A]),false));
test("partial history cannot be used",()=>{const r=fixture();r.partial=true;assert.equal(validatedAtlasIdentity(r,A),null);});
test("historical contract cannot claim current possession",()=>{const r=fixture();r.current_contract_verified=true;assert.equal(validatedAtlasIdentity(r,A),null);});
test("nonconfirmed history cannot carry contract",()=>{const r=fixture();r.historico_ordem_confirmada=false;assert.equal(validatedAtlasIdentity(r,A),null);});
