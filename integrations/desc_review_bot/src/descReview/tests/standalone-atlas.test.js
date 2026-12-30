'use strict';
const test=require('node:test'), assert=require('node:assert/strict');
const {createManualSerialReview}=require('../manualSerial');
const raw=(extra={})=>({serial_consultado:'ABC123456789',serial_encontrado:true,serial_baixavel:'ABC123456789',enderecaveis_negrito:['ABC123456789'],tipo_equipamento:'EMTA',historico:[{numero_contrato:'123456789',estado:'ATIVO'}],...extra});
const entry=(extra)=>({resultado:raw(extra)});
const session={actor:'test',csrf:'test'};
function setup(rows){let calls=[];const store=new Proxy({}, {get(){throw new Error('Standalone lookup must never touch a batch');}});return {calls,svc:createManualSerialReview({store,lookupSerials:async input=>{calls.push(input);return {resultadosAtlas:rows};}})}}
test('standalone contract lookup returns exact nine-digit contract without token or batch access',async()=>{
 const {svc,calls}=setup([entry()]);const result=await svc.lookupContract({serial:'abc123456789'},session);
 assert.deepEqual(calls,[['ABC123456789']]);assert.equal(result.contract,'123456789');assert.equal(result.serial,'ABC123456789');assert.equal(result.query_token,undefined);assert.equal(result.can_apply,false);
});
test('lookup refuses absent, ambiguous, partial, mismatched and invalid serial evidence',async()=>{
 for(const rows of [[],[entry(),entry()], [entry({partial:true})], [entry({serial_encontrado:false})], [entry({serial_baixavel:'XYZ123456789',enderecaveis_negrito:['XYZ123456789'],serial_consultado:'XYZ123456789'})], [entry({numero_contrato:'987654321'})]]) {
  await assert.rejects(setup(rows).svc.lookupContract({serial:'ABC123456789'},session));
 }
 const {svc,calls}=setup([entry()]);await assert.rejects(svc.lookupContract({serial:'invalid!'},session));assert.equal(calls.length,0);
});
