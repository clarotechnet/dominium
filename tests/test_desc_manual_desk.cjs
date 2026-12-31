const test=require('node:test'),assert=require('node:assert/strict');
const desk=require('../static/desc-manual-desk.js');
const day='2026-12-31';
const order={id_os:42,num_os:'1234567890',contract:'123456789',status:'EM CAMPO',service:'DESCONEXAO OPCAO C/ RETIRADA',approved_state_hash:'abc',operation_source:'imperium_cache',manual_scope:{state_hash:'abc'}};
test('service creation choices only use actual catalog; no guessed IDs',()=>{
 assert.deepEqual(desk.serviceOptions(['RETIRADA FORA TOA','CORRECAO ESTOQUE','ENVIO DE CHIP VIA TECNICO','TROCA DE EQUIPAMENTO']).map(s=>[s.key,s.service]),[['retirada','RETIRADA FORA TOA'],['correcao','CORRECAO ESTOQUE'],['streaming',''],['troca','TROCA DE EQUIPAMENTO'],['chip','ENVIO DE CHIP VIA TECNICO']]);
});
test('native create still rejects unsupported contract sizes, unknown installer, service and code',()=>{
 const context={nativeEnabled:true,services:['RETIRADA FORA TOA'],technicians:[{installer_id:42,technician_name:'TECNICO DESC'}],codes:['430','409','706','400']};
 const input={contract:'1234567',installer:'42',service:'RETIRADA FORA TOA',code:'430'};
 assert.deepEqual(desk.validateDraft(input,context),input);
 for(const patch of [{contract:'123456789'},{installer:'41'},{service:'BASE ENTREGA STREAMING'},{code:'400'}])assert.throws(()=>desk.validateDraft({...input,...patch},context));
});
test('read-only Atlas exact confirmed contract; never accepts a write result or unclear identity',()=>{
 assert.equal(desk.confirmedContract({ok:true,read_only:true,contract:'123456789'}),'123456789');
 for(const result of [{ok:false,read_only:true,contract:'123456789'},{ok:true,contract:'1234567'},{ok:true,read_only:true,contract:'12345678'}])assert.equal(desk.confirmedContract(result),'');
});
test('official exact contract and date: includes every in-field service; never wrong contract or closed',()=>{
 const services=['RETIRAR EQUIPAMENTO','ADS PTO VIRTUA','SERVICO SEM NOME ANTERIOR','BASE ENTREGA STREAMING','TROCA DE EQUIPAMENTO',''];
 const eligible=services.map((service,i)=>({...order,id_os:100+i,service}));
 const others=[{...order,id_os:43,contract:'1234567'},{...order,id_os:44,status:'CONCLUIDA'}];
 const payload={source:'imperium_v16',stale:false,scoped_contract:order.contract,date:day,orders:[order,...eligible,...others]};
 assert.deepEqual(desk.selectOrders(payload,order.contract,day),[order,...eligible]);
 for(const bad of [{stale:true},{stale:undefined},{date:'2026-12-30'},{source:'native_fallback'},{scoped_contract:'1234567'},{source:undefined}])assert.throws(()=>desk.selectOrders({...payload,...bad},order.contract,day));
});
test('only signed operational scope and in-field status without blockers are eligible',()=>{
 assert.equal(desk.canCloseOrder(order),true);
 for(const patch of [{read_only:true},{approved_state_hash:''},{operation_blockers:['x']},{manual_scope:{}},{operation_source:'unknown'},{status:'CONCLUIDA'}])assert.equal(desk.canCloseOrder({...order,...patch}),false);
 for(const service of ['RETIRAR EQUIPAMENTO','ADS PTO VIRTUA','SERVICO NOVO',''])assert.equal(desk.canCloseOrder({...order,service}),true);
 assert.equal(desk.canCloseOrder({...order,operation_source:'toa_import',operation_identity:{activity_id:'123'},import_scope:{source_hash:'x'}}),true);
});
test('the four available manual close codes are independent of any service name',()=>{
 const codes=['430','409','706','512','400'];
 for(const service of ['RETIRAR EQUIPAMENTO','ENVIO DE CHIP VIA TECNICO','BASE ENTREGA STREAMING','TROCA DE EQUIPAMENTO','SERVICO NOVO'])assert.deepEqual(desk.closeCodesFor({...order,service},codes),codes.slice(0,4));
 assert.deepEqual(desk.closeCodesFor(order,['409','400']),['409']);
 assert.equal(desk.suggestedCloseCode({...order,service:'RETIRAR EQUIPAMENTO'},codes),'430');
 assert.equal(desk.suggestedCloseCode({...order,service:'SERVICO NOVO'},codes),'');
 assert.equal(desk.suggestedCloseCode({...order,service:'DESCONEXAO SEM RETIRADA'},codes),'');
 assert.equal(desk.suggestedCloseCode({...order,service:'BASE ENTREGA STREAMING'},codes),'409');
 assert.equal(desk.suggestedCloseCode({...order,service:'ENVIO DE CHIP VIA TECNICO'},codes),'706');
 assert.equal(desk.suggestedCloseCode({...order,service:'SUBSTITUICAO DE CONTROLE REMOTO'},codes),'512');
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
 assert.equal(desk.validateDraft({contract:'1234567',installer:'42',service:chip.service,code:'706'},{nativeEnabled:true,services:[chip.service],technicians:[{installer_id:42,technician_name:'TECNICO DESC'}],codes:['430','409','706']}).code,'706');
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
 assert.deepEqual(desk.closeCodesFor(remote,['409','430','706','512']),['409','430','706','512']);
});


test('confirmed empty lookup prefills native creation only when safe and unchanged',()=>{
 const contract='1234567',ctx={canCreate:true,nativeEnabled:true,creating:false,creationBlocked:false};
 const empty={source:'imperium_v16',stale:false,scoped_contract:contract,date:day,orders:[]};
 const prefill=(payload=empty,context=ctx,unchanged=true)=>desk.creationPrefillContract(payload,contract,day,context,unchanged);
 assert.equal(prefill(),contract);
 assert.equal(prefill({...empty,orders:[{...order,contract}]}),'');
 assert.equal(prefill({...empty,orders:[{...order,contract:'9876543'}]}),'');
 assert.equal(prefill({...empty,orders:[{...order,contract,status:'CONCLUIDA'}]}),'');
 for(const patch of [{canCreate:false},{nativeEnabled:false},{creating:true},{creationBlocked:true}])assert.equal(prefill(empty,{...ctx,...patch}),'');
 assert.equal(prefill(empty,ctx,false),'');
 for(const patch of [{stale:true},{source:'native_fallback'},{scoped_contract:'9876543'},{date:'2026-12-30'},{orders:null}])assert.throws(()=>prefill({...empty,...patch}));
});


test('manual creation lists only separate DESC markers, then filters by name or id',()=>{
 const staff=[{installer_id:11,technician_name:'NOME ALFA DESC'},{installer_id:12,technician_name:'NOME BETA desc FTZ'},{installer_id:13,technician_name:'NOME ALFA'},{installer_id:14,technician_name:'DESCARTES'}];
 assert.deepEqual(desk.disconnectionTechnicians(staff),staff.slice(0,2));
 assert.deepEqual(desk.disconnectionTechnicians(staff,'alfa'),[staff[0]]);
 assert.deepEqual(desk.disconnectionTechnicians(staff,'12'),[staff[1]]);
 assert.deepEqual(desk.disconnectionTechnicians(staff,'13'),[]);
 const ctx={nativeEnabled:true,technicians:staff,services:['RETIRADA FORA TOA'],codes:['430']};
 const draft={contract:'1234567',service:'RETIRADA FORA TOA',code:'430',installer:'11'};
 assert.equal(desk.validateDraft(draft,ctx).installer,'11');
 assert.throws(()=>desk.validateDraft({...draft,installer:'13'},ctx));
});
