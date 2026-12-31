const test=require('node:test'),assert=require('node:assert/strict');
const desk=require('../static/desc-manual-desk.js');
const day='2026-12-31';
const order={id_os:42,num_os:'1234567890',contract:'123456789',status:'EM CAMPO',service:'DESCONEXAO OPCAO C/ RETIRADA',approved_state_hash:'abc',operation_source:'imperium_cache',manual_scope:{state_hash:'abc'}};
test('service creation choices only use actual catalog; no guessed IDs',()=>{
 assert.deepEqual(desk.serviceOptions(['RETIRADA FORA TOA','CORRECAO ESTOQUE','ENVIO DE CHIP VIA TECNICO','TROCA DE EQUIPAMENTO']).map(s=>[s.key,s.service]),[['retirada','RETIRADA FORA TOA'],['correcao','CORRECAO ESTOQUE'],['streaming',''],['troca','TROCA DE EQUIPAMENTO']]);
});
test('native create still rejects unsupported contract sizes, unknown installer, service and code',()=>{
 const context={nativeEnabled:true,services:['RETIRADA FORA TOA'],technicians:[{installer_id:42}],codes:['430','409','706','400']};
 const input={contract:'1234567',installer:'42',service:'RETIRADA FORA TOA',code:'430'};
 assert.deepEqual(desk.validateDraft(input,context),input);
 for(const patch of [{contract:'123456789'},{installer:'41'},{service:'BASE ENTREGA STREAMING'},{code:'400'}])assert.throws(()=>desk.validateDraft({...input,...patch},context));
});
test('read-only Atlas exact confirmed contract; never accepts a write result or unclear identity',()=>{
 assert.equal(desk.confirmedContract({ok:true,read_only:true,contract:'123456789'}),'123456789');
 for(const result of [{ok:false,read_only:true,contract:'123456789'},{ok:true,contract:'1234567'},{ok:true,read_only:true,contract:'12345678'}])assert.equal(desk.confirmedContract(result),'');
});
test('only exact contract, in-field DESC/service; no partial and no wrong sector',()=>{
 const others=[{...order,id_os:43,contract:'1234567'},{...order,id_os:44,status:'CONCLUIDA'},{...order,id_os:45,service:'ADS PTO VIRTUA'}];
 assert.deepEqual(desk.selectOrders({date:day,orders:[order,...others]},order.contract,day),[order]);
 assert.throws(()=>desk.selectOrders({date:day,stale:true,orders:[order]},order.contract,day));
 assert.throws(()=>desk.selectOrders({date:'2026-12-30',orders:[order]},order.contract,day));
});
test('only signed operational scope without blockers is eligible for review',()=>{
 assert.equal(desk.canCloseOrder(order),true);
 for(const patch of [{read_only:true},{approved_state_hash:''},{operation_blockers:['x']},{manual_scope:{}},{operation_source:'unknown'}])assert.equal(desk.canCloseOrder({...order,...patch}),false);
 assert.equal(desk.canCloseOrder({...order,operation_source:'toa_import',operation_identity:{activity_id:'123'},import_scope:{source_hash:'x'}}),true);
});
test('close code follows actual service: 706 never removes equipment, 409 for streaming and exchange',()=>{
 const codes=['430','409','706'];
 assert.deepEqual(desk.closeCodesFor(order,codes),['430','409']);
 assert.deepEqual(desk.closeCodesFor({...order,service:'ENVIO DE CHIP VIA TECNICO'},codes),['706']);
 for(const service of ['BASE ENTREGA STREAMING','TROCA DE EQUIPAMENTO'])assert.deepEqual(desk.closeCodesFor({...order,service},codes),['409']);
});
test('scanner paste preserves all serials, rejects duplicates and wrong chip quantity',()=>{
 assert.deepEqual(desk.parseSerials('aabbccee\n123456789012','430'),['AABBCCEE','123456789012']);
 assert.throws(()=>desk.parseSerials('AABBCCEE\naabbccee','430'));
 assert.throws(()=>desk.parseSerials('BAD','430'));
 assert.throws(()=>desk.parseSerials('AABBCCEE\n123456789012','706'));
 assert.deepEqual(desk.parseSerials('123456','706'),['123456']);
});
