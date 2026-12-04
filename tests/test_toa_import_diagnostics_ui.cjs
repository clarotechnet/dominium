const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const path=require("node:path");
const source=fs.readFileSync(path.join(__dirname,"..","static","app.js"),"utf8").replace(/\r\n/g,"\n");
function extract(name) {
  const start=source.indexOf("function "+name+"(");
  assert.ok(start>=0);
  const end=source.indexOf(String.fromCharCode(10,125,10),start);
  assert.ok(end>start);
  return vm.runInNewContext("("+source.slice(start,end+2)+")");
}
const route=extract("automationRouteLabel"),history=extract("automationHistoryDetail");
test("partial route is explicit, never waiting",()=>{
  const value=route({status:"parcial",imported:14,already_existing:173,not_imported:4,issue_counts:{presence_unconfirmed:4,installer_sync_unconfirmed:7}});
  assert.match(value,/4 pendentes/);assert.match(value,/4 presenca nao confirmada/);
  assert.match(value,/7 instalador nao confirmado/);assert.match(value,/Tratativa necessaria/);
  assert.doesNotMatch(value,/Aguardando/);
});
test("historical partial import works without new diagnostic fields",()=>{
  assert.match(route({status:"parcial",not_imported:12}),/12 pendentes/);
  assert.match(history({routes:[{status:"parcial",not_imported:12},{status:"parcial",not_imported:4}]}),/16 OS nao importadas/);
});
test("installer uncertainty is not counted as nonimported OS",()=>{
  const value=history({routes:[{status:"parcial",not_imported:0,issue_counts:{installer_sync_unconfirmed:23}}]});
  assert.match(value,/23 sincronizacoes/);assert.doesNotMatch(value,/23 OS nao importadas/);
});
