const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const root = path.resolve(__dirname, "..");
const xlsx = require(path.join(root, "static/vendor/xlsx.full.min.js"));
const app = fs.readFileSync(path.join(root, "static/app.js"), "utf8");
const html = fs.readFileSync(path.join(root, "static/index.html"), "utf8");
const from = app.indexOf("function serialConsultValues(");
const to = app.indexOf("function renderOperationalContract(", from);
assert(from >= 0 && to > from);
const sample = {
  serial: "001234567890123456",
  live: { found: false, verified: false },
  history: [{contract:"000000000123",customer_name:"=FORMULA()",orders:[{os_number:"0001234567890"}]}],
  imperium: {source:"imperium_official_http",movements:[{Equipamento:"Decoder",CodigoEquipamento:"000123",Contrato:"000000000123",Movimento:"PENDENTE DE ACEITE",EstOrigem:"CLIENTE",EstDestino:"TESTE",NumOs:"0001234567890",Data:"2026-10-21T14:15:16"}]},
};
let captured, filename, clicks = 0;
const context = vm.createContext({
  state: {serialConsultResults:[sample], serialConsultError:"", profile:"natal", serialConsultLoading:false},
  localDate:()=>"2026-10-21",
  showToast:(message)=>{throw Error(message);},
  window: {XLSX:xlsx}, Blob,
  URL:{createObjectURL:(blob)=>{captured=blob;return "blob:test";},revokeObjectURL:()=>{}},
  document:{createElement:()=>({click(){filename=this.download;clicks++;},remove(){}}),body:{appendChild(){}}},
  setTimeout:(callback)=>callback(),
});
vm.runInContext(app.slice(from, to), context);
// Use the same batch for the cards and both export formats.
function testSerialGrouping() {
  const api = (serial, contract) => ({ serial, imperium: { movements: [{ Contrato: contract }] } });
  const results = [
    api("ONE1", 999),
    api("PAIR1", " 120 "),
    api("NONE1", "-"),
    api("TRIO1", "0042"),
    { serial: "PAIR2", history: [{ contract: "120" }] },
    { serial: "TIE1", datasnap: { movements: [{ Contrato: 111 }] } },
    { serial: "TRIO2", history: [{ contract: "111", contract_status: "OTHER" }],
      imperium: { movements: [
        { Data: "2026-02-01", Contrato: 0 },
        { Data: "2026-01-01", Contrato: "120" },
        { Data: "2026-01-10", Id: 1, Contrato: "111" },
        { Data: "2026-01-10", Id: 2, Contrato: "0042" },
      ] } },
    api("NONE2", "0000"),
    api("TRIO3", "0042"),
    api("TIE2", "111"),
    api("ONE2", "42"),
    api("NONE3", "-"),
    { serial: "NONE4", history_error: "Consulta parcial" },
  ];
  const original = JSON.stringify(results);
  const order = ["TRIO1", "TRIO2", "TRIO3", "PAIR1", "PAIR2", "TIE1", "TIE2",
    "ONE1", "NONE1", "NONE2", "ONE2", "NONE3", "NONE4"];
  const elements = new Proxy({}, { get(target, key) {
    return target[key] ||= { classList: { toggle() {} }, querySelectorAll: () => [] };
  } });
  const ui = vm.createContext({
    elements, state: { serialConsultResults: results, profile: "natal" }, window: {},
    escapeHtml: String, formatDateTime: String,
  });
  vm.runInContext(app.slice(from, to), ui);
  ui.renderSerialConsult();
  const cards = elements.serialsResults.innerHTML;
  assert.deepEqual([...cards.matchAll(/<h3>([^<]+)<\/h3>/g)].map(m => m[1]), order);
  assert.match(cards, /CONTRATO 0042 · SERIAL 1 DE 3/);
  assert.match(cards, /CONTRATO 120 · SERIAL 2 DE 2/);
  assert.equal((cards.match(/SERIAL CONSULTADO/g) || []).length, 6);
  assert.match(cards, /Histórico consultado — posse não confirmada/);
  assert.doesNotMatch(cards, /<strong>OTHER<\/strong>/);
  const records = ui.serialConsultExportRecords(results).slice(1);
  assert.deepEqual([...new Set(records.map(row => row[0]))], order);
  assert.equal(JSON.stringify(results), original);
  assert.equal(ui.serialConsultExportRecords([]).length, 1);
  assert.deepEqual(Array.from(ui.serialConsultValues("abc1,ABC1;abc2")), ["ABC1", "ABC2"]);
}
testSerialGrouping();

(async()=>{
  assert.match(html, /id="serialsExport"[^>]*>[^<]*<i[^>]*><\/i> Exportar<\/button>/);
  assert.match(html, /<dialog[^>]+id="serialsExportDialog"/);
  assert.match(html, /value="csv"/); assert.match(html, /value="xlsx"/);
  await context.exportSerialConsult("csv");
  assert.equal(filename, "dominium-seriais-natal-2026-10-21.csv");
  assert.equal(captured.type, "text/csv;charset=utf-8");
  const csv=await captured.text();
  assert(csv.includes('"001234567890123456"'));
  assert(csv.includes('"PENDENTE DE ACEITE"'));
  assert(csv.includes('"\'=FORMULA()"'));
  await context.exportSerialConsult("xlsx");
  assert.equal(filename, "dominium-seriais-natal-2026-10-21.xlsx");
  const wb=xlsx.read(new Uint8Array(await captured.arrayBuffer()),{type:"array"});
  const ws=wb.Sheets.Seriais;
  const rows=xlsx.utils.sheet_to_json(ws,{header:1,defval:""});
  assert.equal(rows[1][0],sample.serial);
  assert.equal(rows[2][0],sample.serial);
  assert.equal(rows[2][13],"PENDENTE DE ACEITE");
  assert.equal(ws.A2.t,"s");
  assert.equal(ws.H2.v,"=FORMULA()");
  assert.equal(ws.H2.f,undefined);
  const verified = {...sample, live:{found:true,verified:true,owner:{stock_name:"ESTOQUE TESTE",stock_id:7}}};
  const verifiedRows = context.serialConsultExportRecords([verified]);
  assert.equal(verifiedRows[1][2],"ESTOQUE TESTE");
  assert.equal(verifiedRows[2][2],"ESTOQUE TESTE");
  await context.exportSerialConsult("cancel");
  assert.equal(clicks,2);
  context.state.serialConsultResults=[];
  await context.exportSerialConsult("csv");
  assert.equal(clicks,2);
  console.log("serial export: CSV, valid XLSX, exact identifiers, formula safety and cancel passed");
})().catch(error=>{console.error(error);process.exitCode=1;});
