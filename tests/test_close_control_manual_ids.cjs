const test=require("node:test"),assert=require("node:assert/strict");
const board=require("../static/close-control-city-board.js"),engine=require("../static/close-control-engine.js");
test("manual composite and WO references are shown with authoritative ID, never planned",()=>{
 const day="2026-12-29",now=Date.now();
 const orders=[
 {id_os:1,num_os:"1234567 1234567",contract:"1234567",status:"CONCLUIDA",service:"RETIRADA FORA TOA"},
 {id_os:2,num_os:"8900200001",contract:"01695|742000001",status:"EM CAMPO",service:"CORRECAO DE ESTOQUE"},
 {id_os:3,num_os:"",contract:"",status:"EM CAMPO",service:"MANUAL"}];
 const snapshot=board.officialSnapshot({source:"imperium_v16",date:day,status_filter:"all",service_type_filter:"all",read_only:true,stale:false,count:orders.length,orders},day,now,now+1);
 for(const city of board.CITIES){
  const r=board.reconcileOfficial(city,[],snapshot), p=engine.plan(r,new Date(now));
  assert.equal(r.length,3);assert.equal(p.counts.review,0);assert.equal(p.counts.due,0);assert.equal(p.counts.ready,0);
  const b=board.build(p.rows);assert.equal(b.totals.confirmed,1);assert.equal(b.totals.in_progress,2);assert.equal(b.duplicates,0);
  assert.equal(r[0].officialReceipt,false);assert.equal(r[1].contract,"01695|742000001");
 }
});