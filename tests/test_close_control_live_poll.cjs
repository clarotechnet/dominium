const {test}=require("node:test");
const assert=require("node:assert/strict");
const {create}=require("../static/close-control-live-poll.js");
const board=require("../static/close-control-city-board.js");
const engine=require("../static/close-control-engine.js");
const flush=()=>new Promise(resolve=>setImmediate(resolve));
test("polling is visible only and resumes immediately without overlap",async()=>{
 let visible=false,calls=0,timers=new Map(),seq=0,release,accepted=[];
 const p=create({active:()=>visible,load:async current=>{
   const n=++calls;await new Promise(r=>release=r);if(current())accepted.push(n);
 },setTimer:(f,ms)=>{assert.equal(ms,5000);timers.set(++seq,f);return seq;},clearTimer:id=>timers.delete(id)});
 p.sync();await flush();assert.equal(calls,0);assert.equal(timers.size,0);
 visible=true;p.sync();await flush();assert.equal(calls,1);
 p.refresh();p.refresh();await flush();assert.equal(calls,1);
 visible=false;p.stop();release();await flush();assert.equal(timers.size,0);assert.deepEqual(accepted,[]);
 visible=true;p.sync();await flush();assert.equal(calls,2);release();await flush();
 assert.deepEqual(accepted,[2]);assert.equal(timers.size,1);
 const [id,f]=[...timers][0];timers.delete(id);f();await flush();assert.equal(calls,3);
 visible=false;p.stop();release();await flush();assert.equal(timers.size,0);
});
test("scope invalidates old response and queues a single new poll",async()=>{
 let release,calls=0,valid=[];let p=create({active:()=>true,load:async current=>{
  let n=++calls;await new Promise(r=>release=r);if(current())valid.push(n);
 },setTimer:()=>1,clearTimer:()=>{}});
 p.sync();await flush();p.stop();p.sync();p.sync();release();await flush();
 assert.equal(calls,2);assert.deepEqual(valid,[]);release();await flush();assert.deepEqual(valid,[2]);p.stop();
});
const row=(status)=>({contract:"412000001",os:"2620000001",id_os:12345,activity_id:"12345",status,window:"12:00 - 15:00",kind:"adesao",next:1797357600,at:"2026-12-15T14:48:00-03:00"});
const rec={contract:"412000001",num_os:"2620000001",id_os:12345,state:"confirmed",callback_status:"success",close_code:"306"};
function classify(status,records=[]){const rows=board.liveOrders("recife",[],records,null,[row(status)]);return board.build(engine.plan(rows,new Date("2026-12-15T14:49:00-03:00")).rows);}
test("TOA states never confirm Imperium and the actual scheduled next time is displayed",()=>{
 for(const status of ["aguardando_inicio","em_execucao","aguardando_baixa","desatrelada","conferir","finalizada"]){
  const p=classify(status);assert.equal(p.totals.confirmed,0);assert.equal(p.totals.os,1);
  assert.equal(p.cities.recife.items[0].decision.nextAt,1797357600000);
 }
 assert.equal(classify("em_execucao").totals.in_progress,1);
 assert.equal(classify("aguardando_baixa").totals.unverified,1);
});
test("confirmed receipt overrides watch only for matching identity",()=>{
 assert.equal(classify("aguardando_baixa",[rec]).totals.confirmed,1);
 assert.equal(classify("aguardando_baixa",[{...rec,id_os:999}]).totals.review,1);
 assert.equal(classify("finalizada",[{...rec,callback_status:"mixed"}]).totals.confirmed,0);
 for(const city of ["natal","fortaleza","recife"]) {
   const [v]=board.liveOrders(city,[],[],null,[{...row("em_execucao"),technician:"TEC TESTE"}]);
   assert.equal(v.technician,"TEC TESTE");
   assert.equal(v.imperiumOrderPresent,false);
   assert.equal(v.watchStatus,"em_execucao");
 }
 assert.equal(board.liveOrders("mossoro",[],[],null,[row("em_execucao")]).length,0);
});
test("visible poll calls cached reports and throttled official read only",()=>{
 const fs=require("node:fs"),path=require("node:path");
 const ui=fs.readFileSync(path.join(__dirname,"../static/close-control-ui.js"),"utf8");
 assert.match(ui,/&live=1/);assert.match(ui,/\/api\/orders\?date=.*status=all&service_type=all&wait_for_fresh=1/);
 assert.match(ui,/OFFICIAL_INTERVAL_MS=120000/);assert.match(ui,/officialInFlight\|\|!canLive\(\)/);
 assert.doesNotMatch(ui,/method:\s*["\x27]POST|\/api\/toa-live|\/api\/close-order/);
 assert.match(ui,/visibilitychange/);assert.match(ui,/pagehide/);assert.match(ui,/state\.activeModule==="close-control"/);
 assert.doesNotMatch(ui,/setInterval\(/);
});

test("live queue requires control permission, ordinary report scope stays independent",()=>{
 const {allowedManagedRoute}=require("../deploy/hostinger-web/access-policy");
 const path="/api/close-report";
 assert.equal(allowedManagedRoute("GET",path,null,["reports.closes"],path),true);
 for(const q of ["?live=1","?profile=recife&l%69ve=1","?live=0&live=1"]){
   assert.equal(allowedManagedRoute("GET",path,null,["reports.closes"],path+q),false);
   assert.equal(allowedManagedRoute("GET",path,null,["orders.control"],path+q),true);
 }
 assert.equal(allowedManagedRoute("POST",path,null,["orders.control"],path+"?live=1"),false);
});

test("worker names are projected for each scoped city without inventing a close",()=>{
 for(const city of ["natal","fortaleza","recife","mossoro"]){
   const r=row("conferir");
   const worker={profile:city,enabled:true,stale:false,issues:[{contract:r.contract,os:r.os,technician:"TEC TESTE",message:"Revisar"}]};
   const field=city==="mossoro"?[{contract:r.contract,num_os:r.os,id_os:r.id_os,city,status:"EM CAMPO"}]:[];
   const watch=city==="mossoro"?[]:[r];
   const [v]=board.liveOrders(city,field,[],worker,watch);
   assert.equal(v.technician,"TEC TESTE");
   assert.equal(v.workerIssue,true);
   assert.equal(v.imperiumAlreadyClosed===true,false);
   const [wrong]=board.liveOrders(city,field,[],{...worker,profile:"invalid"},watch);
   assert.equal(wrong.technician||"","");
 }
});
test("watch with mismatched ID cannot replace a name from official field",()=>{
 const r=row("conferir");
 const field=[{contract:r.contract,num_os:r.os,id_os:r.id_os,city:"recife",status:"EM CAMPO",technician:"CORRETO"}];
 const [v]=board.liveOrders("recife",field,[],null,[{...r,id_os:999,technician:"ERRADO"}]);
 assert.equal(v.technician,"CORRETO");
 assert.equal(v.idOs,r.id_os);
 assert.equal(v.watchStatus,"conferir");
});
