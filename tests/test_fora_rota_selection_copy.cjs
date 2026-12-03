"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const path=require("node:path");
const {test}=require("node:test");
const source=fs.readFileSync(path.join(__dirname,"../static/backlog-fora-rota.js"),"utf8");
const row=(contract,name,bairro)=>({contract,city:"Natal",name,bairro,address:"RUA TESTE",phones:[],equipment:"ABC"});
function setup(){
  let sent=[], copied=[], rows=[row("100001","CLIENTE VALIDO","ALECRIM"),row("100002","-","ALECRIM"),row("100003","#ND","ALECRIM"),row("100004","N/D","ALECRIM"),row("100005","CLIENTE OUTRO","CENTRO")];
  const ctx={console,document:{addEventListener(){},getElementById(){return null},execCommand(){return true}},window:{__DOMINIUM_FORA_ROTA_TEST__:true,confirm(){return true}},navigator:{clipboard:{writeText:async text=>{copied.push(text)}}}};
  vm.runInNewContext(source,ctx);
  const api=ctx.DominiumForaRotaTestHooks;
  let selected="ALECRIM";
  const bairro={get value(){return selected},set value(v){selected=v},set innerHTML(v){this.html=v;selected=""},get innerHTML(){return this.html}};
  Object.assign(api.els,{cidade:{value:"natal_parnamirim"},bairro,quantidade:{value:"5"},tecnico:{value:"ALLAN"},agenda:{value:"08:00 - 22:00"},data:{value:"2026-12-03"},gerar:{disabled:false},copiar:{disabled:false},output:{value:"",focus(){},select(){},setSelectionRange(){}},status:{}});
  ctx.request=async(route)=>{
    if(route==="/api/backlog/year/sent")return {rows:sent};
    assert.equal(route,"/api/fora-rota/state");
    return {snapshots:["natal","fortaleza","mossoro","recife","unassigned"].flatMap(profile=>["claro","clean106","legacy_sent"].filter(kind=>profile!=="unassigned"||kind==="legacy_sent").map(kind=>({profile,kind,revision:1,source_name:"test",created_at:"2026-12-03",records:profile!=="natal"?[]:kind==="claro"?rows:kind==="clean106"?rows.map(r=>r.contract):[]})))};
  };
  return {api,ctx,copied,setSent(v){sent=v},setRows(v){rows=v}};
}
test("refresh preserves ALECRIM and ALLAN, invalid names omitted, copy works",async()=>{
 const {api,copied}=setup();
 await api.generateAfterRefresh();
 assert.equal(api.els.bairro.value,"ALECRIM");
 assert.equal(api.state.selectedRecords.length,1);
 assert.equal(api.state.selectedRecords[0].contract,"100001");
 assert.match(api.els.output.value,/\*Técnico:\* ALLAN/);
 assert.doesNotMatch(api.els.output.value,/A DEFINIR|CLIENTE OUTRO|#ND|N\/D/);
 await api.copyAfterValidation();
 assert.equal(copied.length,1);
 assert.equal(copied[0],api.els.output.value);
 assert.match(api.els.status.textContent,/Texto copiado/);
});
test("no availability keeps selected neighborhood, never widens",async()=>{
 const {api,setRows}=setup();
 setRows([row("100005","CLIENTE OUTRO","CENTRO")]);
 await api.generateAfterRefresh();
 assert.equal(api.els.bairro.value,"ALECRIM");
 assert.match(api.els.bairro.innerHTML,/ALECRIM \(0\)/);
 assert.equal(api.state.selectedRecords.length,0);
 assert.equal(api.els.output.value,"");
});
test("clipboard refuses previously sent contract",async()=>{
 const {api,copied,setSent}=setup();
 await api.generateAfterRefresh();
 setSent([{profile:"natal",contract:"100001"}]);
 await api.copyAfterValidation();
 assert.equal(copied.length,0);
 assert.match(api.els.status.textContent,/já registrado/);
});
test("clipboard fallback when browser rejects Clipboard API",async()=>{
 const {api,ctx}=setup();
 await api.generateAfterRefresh();
 ctx.navigator.clipboard.writeText=async()=>{throw Error("permission denied")};
 let copied=0;ctx.document.execCommand=command=>{assert.equal(command,"copy");copied++;return true;};
 await api.copyAfterValidation();
 assert.equal(copied,1);
 assert.match(api.els.status.textContent,/Texto copiado/);
});
test("names are filtered without deleting hyphenated real names",()=>{
 const {api}=setup();
 for(const name of ["-", "#ND", "#N/D","N/D","",null," #N/A "])assert.equal(api.validCustomerName(name),false);
 assert.equal(api.validCustomerName("MARIA-CLARA"),true);
});
