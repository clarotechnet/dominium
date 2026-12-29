const test=require("node:test"),assert=require("node:assert/strict");
const board=require("../static/close-control-city-board.js"),engine=require("../static/close-control-engine.js");
const day="2026-12-29",now=Date.parse(day+"T14:00:00-03:00");
const dto=(n,status,contract="1234567")=>({id_os:n,num_os:String(2670000000+n),contract,status,service:"ADESAO"});
const payload=orders=>({source:"imperium_v16",date:day,status_filter:"all",service_type_filter:"all",read_only:true,stale:false,count:orders.length,orders});
const snapshot=orders=>board.officialSnapshot(payload(orders),day,now,now+500);
const row=(city,n,extras={})=>({city,contract:"1234567",os:String(2670000000+n),idOs:n,reportFailure:true,manualReview:true,confirmationState:"uncertain",reportState:"error",failureMessage:"estoque invalido",code:"409",reportAt:now-100,...extras});
const plan=rows=>board.build(engine.plan(rows,new Date(now+1000)).rows);
test("four cities reconcile exact final status and retain prior error, not code or authorship",()=>{
 for(const city of board.CITIES){
  const rows=board.reconcileOfficial(city,[row(city,1),row(city,2),row(city,3),row(city,4)],snapshot([dto(1,"CONCLUIDA"),dto(2,"REAGENDADA"),dto(3,"CANCELADA"),dto(4,"EM CAMPO")]));
  const b=plan(rows).cities[city];
  assert.equal(b.counts.confirmed,3);
  assert.equal(b.counts.review,1);
  assert.equal(rows[0].historicalFailureMessage,"estoque invalido");
  assert.equal(rows[0].code,"");
  assert.equal(rows[0].reportFailure,false);
  assert.equal(rows[3].reportFailure,true);
  assert.equal(rows[1].officialFinalStatus,"REAGENDADA");
  assert.equal(rows[2].officialFinalStatus,"CANCELADA");
 }
});
test("absence, wrong contract, inconsistent ID or later report cannot resolve an error",()=>{
 const rows=[row("natal",1),row("natal",2),row("natal",3),row("natal",4,{reportAt:now+1000}),row("natal",5,{identityConflict:true})];
 const snap=snapshot([dto(2,"CONCLUIDA","7654321"),{...dto(3,"CONCLUIDA"),id_os:999},dto(4,"CONCLUIDA"),dto(5,"CONCLUIDA")]);
 assert.equal(plan(board.reconcileOfficial("natal",rows,snap)).cities.natal.counts.review,5);
});
test("official open status contradicts an old success but not a success after the snapshot",()=>{
 const make=(n,at)=>row("recife",n,{reportFailure:false,confirmationState:"confirmed",reportState:"confirmed",imperiumAlreadyClosed:true,reportAt:at});
 const r=board.reconcileOfficial("recife",[make(1,now-1),make(2,now+1)],snapshot([dto(1,"EM CAMPO"),dto(2,"EM CAMPO")]));
 assert.equal(r[0].reportFailure,true);
 assert.equal(r[1].confirmationState,"confirmed");
});
test("official field not tracked is added as observational only, unrelated closed orders are not added",()=>{
 const r=board.reconcileOfficial("mossoro",[],snapshot([dto(1,"EM CAMPO"),dto(2,"CONCLUIDA")]));
 const p=engine.plan(r,new Date(now));
 assert.equal(r.length,1);assert.equal(p.counts.ready,0);assert.equal(p.counts.due,0);assert.equal(p.counts.review,0);
 assert.equal(plan(r).cities.mossoro.counts.in_progress,1);
});
test("refuse stale, incomplete, nonofficial, wrong date/filter or duplicate list",()=>{
 const good=payload([dto(1,"CONCLUIDA")]);
 for(const bad of [{...good,stale:true},{...good,date:"2026-12-28"},{...good,count:2},{...good,source:"datasnap"},{...good,read_only:false},{...good,status_filter:"field"},{...good,orders:[dto(1,"SURPRESA")]},payload([dto(1,"CONCLUIDA"),dto(1,"EM CAMPO")])])
  assert.throws(()=>board.officialSnapshot(bad,day,now));
});
test("historical reports and watch data preserve exact ID",()=>{
 const watch=[{contract:"1234567",os:"2670000001",id_os:1,status:"conferir",reason:"old",at:new Date(now-1).toISOString()}];
 const report=[{contract:"1234567",num_os:"2670000001",id_os:2,state:"error",message:"wrong ID",created_at:new Date(now-1).toISOString()}];
 const rows=board.liveOrders("natal",[],report,null,watch);
 assert.equal(rows[0].identityConflict,true);
 assert.equal(plan(board.reconcileOfficial("natal",rows,snapshot([dto(1,"CONCLUIDA")]))).cities.natal.counts.review,1);
});
test("nonstandard order numbers are isolated, not treated as closed or allowed to invalidate valid records",()=>{
 const snap=snapshot([dto(1,"CONCLUIDA"),{...dto(2,"EM CAMPO"),num_os:"INT-123"}]);
 assert.equal(snap.excluded,1);
 assert.equal(snap.orders.size,1);
 assert.equal(plan(board.reconcileOfficial("natal",[row("natal",1)],snap)).totals.confirmed,1);
});
