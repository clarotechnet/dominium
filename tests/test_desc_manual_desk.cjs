const test=require('node:test'),assert=require('node:assert/strict');
const desk=require('../static/desc-manual-desk.js');
test('only the four requested service categories are offered, with actual catalog names and missing types disabled',()=>{
 const result=desk.serviceOptions(['RETIRADA FORA TOA','CORRECAO ESTOQUE','ENVIO DE CHIP VIA TECNICO','TROCA DE EQUIPAMENTO']);
 assert.deepEqual(result.map(s=>[s.key,s.service]),[['retirada','RETIRADA FORA TOA'],['correcao','CORRECAO ESTOQUE'],['streaming',''],['troca','TROCA DE EQUIPAMENTO']]);
});
test('draft rejects unsupported service, unknown technician, or incompatible manual creation code',()=>{
 const context={nativeEnabled:true,services:['RETIRADA FORA TOA'],technicians:[{installer_id:42}],codes:['430','409','706','400']};
 const input={contract:'1234567',installer:'42',service:'RETIRADA FORA TOA',code:'430'};
 assert.deepEqual(desk.validateDraft(input,context),{contract:'1234567',installer:'42',service:'RETIRADA FORA TOA',code:'430'});
 for(const patch of [{contract:'123456789'},{installer:'41'},{service:'BASE ENTREGA STREAMING'},{code:'400'}])assert.throws(()=>desk.validateDraft({...input,...patch},context));
});
test('contract lookup result only enables operator handoff for a confirmed exact 7/9-digit contract',()=>{
 assert.equal(desk.confirmedContract({ok:true,read_only:true,contract:'123456789'}),'123456789');
 for(const result of [{ok:false,read_only:true,contract:'123456789'},{ok:true,contract:'1234567'},{ok:true,read_only:true,contract:'12345678'}])assert.equal(desk.confirmedContract(result),'');
});
