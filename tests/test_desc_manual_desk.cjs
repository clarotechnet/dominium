const test=require('node:test'),assert=require('node:assert/strict');
const desk=require('../static/desc-manual-desk.js');
const day='2026-12-31';
const order={id_os:42,num_os:'1234567890',contract:'123456789',status:'EM CAMPO',service:'DESCONEXAO OPCAO C/ RETIRADA',approved_state_hash:'abc',operation_source:'imperium_cache',manual_scope:{state_hash:'abc'}};
test('service creation choices only use actual catalog; no guessed IDs',()=>{
 assert.deepEqual(desk.serviceOptions(['RETIRADA FORA TOA','CORRECAO ESTOQUE','ENVIO DE CHIP VIA TECNICO','TROCA DE EQUIPAMENTO']).map(s=>[s.key,s.service]),[['retirada','RETIRADA FORA TOA'],['correcao','CORRECAO ESTOQUE'],['streaming',''],['troca','TROCA DE EQUIPAMENTO'],['chip','ENVIO DE CHIP VIA TECNICO']]);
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
 assert.deepEqual(desk.closeCodesFor(order,codes),['430','409','706']);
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

test('movement permissions follow code and actual service',()=>{
 const swap={...order,service:'TROCA DE EQUIPAMENTO'},base={...order,service:'BASE ENTREGA STREAMING'},chip={...order,service:'ENVIO DE CHIP VIA TECNICO'};
 assert.deepEqual(desk.movementPermissions(order,'430'),{installed:false,removed:true});
 assert.deepEqual(desk.movementPermissions(order,'706'),{installed:true,removed:false});
 assert.deepEqual(desk.movementPermissions(order,'409'),{installed:true,removed:true});
 assert.deepEqual(desk.movementPermissions(swap,'409'),{installed:true,removed:true});
 assert.deepEqual(desk.movementPermissions(base,'409'),{installed:true,removed:false});
 assert.deepEqual(desk.movementPermissions(chip,'706'),{installed:true,removed:false});
 assert.equal(desk.closeCodeLabel(chip,'706'),'706 · Envio de chip');
 assert.equal(desk.closeCodeLabel(swap,'409'),'409 · Troca de equipamento');
 assert.equal(desk.validateDraft({contract:'1234567',installer:'42',service:chip.service,code:'706'},{nativeEnabled:true,services:[chip.service],technicians:[{installer_id:42}],codes:['430','409','706']}).code,'706');
});
test('direct closure maintains both inventories, rejects forbidden sides and duplicate serials',()=>{
 const swap={...order,service:'TROCA DE EQUIPAMENTO'},base={...order,service:'BASE ENTREGA STREAMING'};
 const added=['AABBCCDD'],removed=['12345678'];
 assert.deepEqual(desk.directEquipment(order,'430',[],removed,[],['smart']),{movement:'remove',installed_equipment:[],removed_equipment:[{serial:removed[0],type:'smart'}],materials:[]});
 assert.deepEqual(desk.directEquipment(swap,'409',added,removed,['emta'],['decoder']),{movement:'swap',installed_equipment:[{serial:added[0],type:'emta'}],removed_equipment:[{serial:removed[0],type:'decoder'}],materials:[]});
 assert.equal(desk.directEquipment(base,'409',added,[],['emta'],[]).movement,'install');
 assert.equal(desk.directEquipment(base,'409',[],[],[],[]).movement,'none');
 assert.equal(desk.directEquipment(order,'706',['123456'],[],['chip'],[]).movement,'install');
 for(const args of [[order,'430',added,removed,['emta'],['decoder']],[order,'706',added,removed,['chip'],['decoder']],[base,'409',[],removed,[],['decoder']],[swap,'409',added,[],['emta'],[]],[swap,'409',added,added,['emta'],['emta']],[order,'430',[],[],[],[]],[order,'706',added,[],['emta'],[]]])assert.throws(()=>desk.directEquipment(...args));
});

test('512 only sends the closure code with no stock movements',()=>{
 assert.deepEqual(desk.closeCodesFor(order,['409','430','706','512']),['409','430','706','512']);
 assert.equal(desk.closeCodeLabel(order,'512'),'512 · Substituição de controle');
 assert.deepEqual(desk.movementPermissions(order,'512'),{installed:false,removed:false});
 assert.deepEqual(desk.directEquipment(order,'512',[],[],[],[]),{movement:'none',installed_equipment:[],removed_equipment:[],materials:[]});
 assert.throws(()=>desk.directEquipment(order,'512',['AABBCCDD'],[],['emta'],[]));
 const remote={...order,service:'SUBSTITUICAO DE CONTROLE REMOTO'};
 assert.deepEqual(desk.closeCodesFor(remote,['409','430','706','512']),['512']);
});
