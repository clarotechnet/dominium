const test=require('node:test'),assert=require('node:assert/strict');
const desk=require('../static/desc-manual-desk.js');
const date='2026-12-31',draft={contract:'1234567',service:'RETIRADA FORA TOA',installer:'42'};
const order={id_os:123,num_os:'1234567 1234567',contract:'1234567',service:draft.service,status:'EM CAMPO'};
const response={source:'imperium_v16',scoped_contract:draft.contract,date,stale:false,orders:[order]};
test('manual contract queries the exact scoped official list',()=>{const u=new URL('https://example.invalid'+desk.orderPath(date,draft.contract)); assert.equal(u.searchParams.get('adhesion_official_read'),'1');assert.equal(u.searchParams.get('adhesion_contract'),draft.contract);assert.equal(u.searchParams.get('date'),date);});
test('readback accepts only unique exact contract + manual number + service + date',()=>{assert.deepEqual(desk.matchCreatedOrder(response,draft,date),order);for(const p of [{source:'datasnap'},{stale:true},{scoped_contract:'7654321'},{date:'2026-12-30'},{orders:[order,order]},{orders:[{...order,num_os:'1234567'}]},{orders:[{...order,service:'CORRECAO ESTOQUE'}]},{orders:[{...order,status:'CONCLUIDA'}]},{orders:[{...order,contract:'7654321'}]}])assert.throws(()=>desk.matchCreatedOrder({...response,...p},draft,date));});
