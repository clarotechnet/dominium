'use strict';
const assert=require('node:assert/strict');
const {test}=require('node:test');
const fs=require('node:fs'),path=require('node:path');
const api=require('../static/backlog-manual.js');
const {rowsFromHtml,rowsFromWorkbook,packRows,unpackRows,mergeRows,selectRecords,formatMessage,ready,norm}=api;
const base={CD_NET:'123456',CHAVE:'84123456',NM_CIDADE:'Natal',NOME:'Cliente Teste',
  'ENDEREÇO':'Rua Exemplo, 10',BAIRRO:'Alecrim',EPO:'Empresa A',DDD:'84',
  'TEL SMS':'999991234 / 84988887777','TEL URA':'84988887777','TEL AGENDA CONFIRMADA':'84999991234',
  'END ALTERNATIVO':'Rua Dois, 20','NR_SERIAL':'SERIAL-A','NR_MAC':'MAC-A','Sub Tipo de Equip':'EMTA WIFI 3.1',NR_DIAS_EM_ABERTO:20};
const fixture=[base,{...base,NR_SERIAL:'SERIAL-B',NR_MAC:'MAC-B','Sub Tipo de Equip':'DECODER'},
  {...base,CD_NET:'234567',CHAVE:'84234567',EPO:'Empresa B',NR_SERIAL:'C'},
  {...base,NM_CIDADE:'Fortaleza',EPO:'Empresa C'},
  {...base,NM_CIDADE:'Salvador',EPO:'Empresa D'}, {...base,CD_NET:'345678',NOME:'',EPO:'Empresa A'}];
test('SAFRA export uses exact columns, merges equipment and all contacts, isolates cities',()=>{
  const headers=Object.keys(base), rows=fixture.map(r=>headers.map(k=>r[k]));
  const wb={SheetNames:['RESUMO POR CIDADE','SAFRA DADOS'],Sheets:{'RESUMO POR CIDADE':[['Cidade','Contratos']],'SAFRA DADOS':[headers,...rows]}};
  const parsed=mergeRows(rowsFromWorkbook(wb,{utils:{sheet_to_json:s=>s}})).records;
  assert.equal(parsed.length,5);
  const natal=parsed.find(r=>r.city==='NATAL'&&r.contract==='123456');
  assert.equal(natal.equipment.length,2);
  assert.deepEqual(natal.phones,['84999991234','84988887777']);
  assert.equal(natal.altAddress,'Rua Dois, 20');
  const matched=selectRecords(parsed,{city:'NATAL',epo:'',bairro:'',search:'alecrim'}).filter(ready);
  assert.equal(matched.length,2);assert.deepEqual(matched.map(r=>r.epo),['Empresa A','Empresa B']);
  assert.equal(selectRecords(parsed,{city:'NATAL',epo:norm('Empresa B'),bairro:'',search:''}).length,1);
  assert.equal(selectRecords(parsed,{city:'__all__',epo:'',bairro:'',search:''}).length,5);
  const message=formatMessage(natal,{technician:'Fulano',agenda:'08:00 - 18:00'});
  assert.match(message,/\*EPO:\* Empresa A/);assert.match(message,/\*CIDADE:\* NATAL/);
  assert.match(message,/SERIAL-A/);assert.match(message,/SERIAL-B/);assert.match(message,/MAC-B/);
  assert.match(message,/\*Ret em outro end:\* Rua Dois/);assert.match(message,/\*Técnico:\* Fulano/);
});
test('inert HTML dictionary/direct columns; round-trip shared payload; no execution',()=>{
  const payload=packRows(fixture);
  const html='<script src="https://invalid.example/script.js"></script><script id="dados" type="application/json">'+JSON.stringify(payload)+'</script><script>throw new Error("never execute")</script>';
  const result=mergeRows(rowsFromHtml(html));
  assert.equal(result.records.length,5);
  assert.deepEqual(mergeRows(unpackRows(payload)),result);
  assert.throws(()=>rowsFromHtml('<script>window.secret=1</script>'),/JSON/);
  assert.throws(()=>rowsFromHtml('<script id="dados" type="application/json">{"cols":[]}</script>'),/inválida/);
});
test('duplicate imports are idempotent; conflicting EPO or customer address cannot generate',()=>{
  const record=mergeRows([base,base]).records[0];assert.equal(record.equipment.length,1);
  assert.equal(ready(record),true);
  assert.ok(mergeRows([base,{...base,EPO:'Empresa X'}]).records.every(r=>!ready(r)));
  assert.ok(!ready(mergeRows([base,{...base,'ENDEREÇO':'Rua divergente'}]).records[0]));
  assert.ok(!ready(mergeRows([{...base,NOME:'-'}]).records[0]));
  assert.equal(mergeRows([{...base,CD_NET:'1234'}]).records.length,1);
});
test('adjacent manual and manual history tabs; original Fora de Rota independent',()=>{
  const html=fs.readFileSync(path.join(__dirname,'../static/index.html'),'utf8');
  for(const marker of ['data-backlog-tab="manual"','data-backlog-pane="manual"','data-backlog-tab="manual-sent"','data-backlog-pane="manual-sent"','id="manualFile"','id="manualEpo"','id="manualOutput"','src="/backlog-manual.js?'])assert.ok(html.includes(marker),marker);
  assert.match(html,/data-backlog-tab="manual">Painel Manual<\/button>\s*<button[^>]*data-backlog-tab="manual-sent">Rotas Enviadas \(Manual\)<\/button>/);
  assert.equal((html.match(/id="manualSentResults"/g)||[]).length,1);
  const src=fs.readFileSync(path.join(__dirname,'../static/backlog-manual.js'),'utf8');
  assert.ok(src.includes('/api/fora-rota/manual'));
  assert.ok(!src.includes('/api/fora-rota/state'));assert.ok(!src.includes('mark_sent'));
  assert.ok(!src.includes('localStorage'));
});
test('server accepts packed data and rejects malformed/excessive/other schema',async()=>{
  const {validateData,canAccess}=await import('../supabase/functions/dominium-manual-safra/core.mjs');
  assert.equal(validateData(packRows(fixture)),fixture.length);
  assert.throws(()=>validateData({cols:[]}));
  const bad=packRows(fixture);bad.cols[0].v=['123456'];delete bad.cols[0].d;delete bad.cols[0].i;
  assert.throws(()=>validateData(bad));
  const injection=packRows(fixture);injection.cols[0].evil='not allowed';assert.throws(()=>validateData(injection));
  assert.equal(canAccess({role:'admin',status:'active'},[],true),true);
  assert.equal(canAccess({role:'controller',status:'active'},[],true),true);
  assert.equal(canAccess({role:'viewer',status:'active'},['backlog.view'],true),false);
  assert.equal(canAccess({role:'viewer',status:'active'},['backlog.view'],false),true);
  assert.equal(canAccess({role:'viewer',status:'active'},['stock.daily.view'],false),false);
  assert.equal(canAccess({role:'admin',status:'pending'},[],false),false);
});

test('browser controller loads, imports, refreshes revisions before generating and copying',async()=>{
  const vm=require('node:vm');
  function boot(shared){
    class Element{
      constructor(){this.value='';this.textContent='';this.disabled=false;this.listeners={};this.children=[];this.classList={contains:()=>false,toggle(){}};}
      addEventListener(name,cb){(this.listeners[name]??=[]).push(cb);}
      async fire(name){for(const cb of this.listeners[name]||[])await cb({target:this});}
      replaceChildren(...args){this.children=args;this.value='';}
      append(...args){this.children.push(...args);}
      add(option){this.children.push(option);}
      focus(){} select(){} setAttribute(){}
    }
    const ids={};for(const suffix of ['File','FileName','City','Epo','Bairro','Search','Quantity','Technician','Agenda','Output','Status','Stats','Generate','Copy','Clear','Preview','GenerateTab','SentTab','GeneratePane','SentPane','SentSearch','SentResults','SentStatus','SentMore'])ids['manual'+suffix]=new Element();
    ids.manualQuantity.value='2';ids.manualAgenda.value='08:00 - 22:00';
    const scope=new Element();scope.value='all';const tab=new Element(),top=new Element(),root=new Element(),historyRoot=new Element();
    root.querySelector=id=>!id.startsWith('#manualSent')?ids[id.slice(1)]:null;
    historyRoot.querySelector=id=>id.startsWith('#manualSent')?ids[id.slice(1)]:null;
    const doc=new Element();doc.querySelector=s=>s==='[data-backlog-pane="manual"]'?root:s==='[data-backlog-pane="manual-sent"]'?historyRoot:s==='[data-backlog-tab=manual]'?tab:s==='[data-backlog-tab=manual-sent]'?ids.manualSentTab:null;
    doc.getElementById=id=>id==='backlogCityScope'?scope:id==='profileTabs'?top:id==='backlogWorkspace'?root:null;
    doc.createElement=()=>new Element();
    let copied='';
    const context={crypto:require('node:crypto').webcrypto,document:doc,window:{confirm:()=>true},Option:class {constructor(label,value){this.text=label;this.value=value;}},
      MutationObserver:class{observe(){}},setInterval:()=>0,navigator:{clipboard:{async writeText(value){copied=value;}}},
      request:async(url,options={})=>{
        if(options.method==='POST'){
          const b=JSON.parse(options.body);
          if(b.action==='claim'){
            if(b.revision!==shared.revision||b.rows.some(r=>shared.history.some(s=>s.profile===r.profile&&s.contract===r.contract))){const e=Error('duplicado');e.status=409;throw e;}
            shared.history.push(...b.rows.map(r=>({...r,registered_at:'2026-12-29T12:00:00Z'})));
            return {ok:true,count:b.rows.length};
          }
          if(b.expected_revision!==shared.revision){const e=Error('mudou');e.status=409;throw e;}
          shared.revision++;shared.data=b.data;shared.source_name=b.source_name;
          return {ok:true,revision:shared.revision,created_at:'2026-12-28T15:00:00Z'};
        }
        if(url.includes('history=1'))return {ok:true,rows:shared.history};
        if(shared.baseUnavailable)throw Error('Base indisponivel');
        const known=Number(url.split('revision=')[1]);
        return known===shared.revision?{ok:true,revision:shared.revision}:{ok:true,...shared};
      },console};
    vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../static/backlog-manual.js'),'utf8'),context);
    return {doc,tab,ids,scope,getCopied:()=>copied};
  }
  const shared={revision:0,history:[]};
  const a=boot(shared);await a.doc.fire('DOMContentLoaded');await a.tab.fire('click');await new Promise(setImmediate);
  a.ids.manualFile.files=[{name:'safra.html',size:1000,text:async()=>'<script id="dados" type="application/json">'+JSON.stringify(packRows(fixture))+'</script>'}];
  await a.ids.manualFile.fire('change');assert.equal(shared.revision,1);assert.match(a.ids.manualFileName.textContent,/versão 1/);
  const b=boot(shared);await b.doc.fire('DOMContentLoaded');await b.tab.fire('click');await new Promise(setImmediate);
  assert.match(b.ids.manualFileName.textContent,/versão 1/);
  b.ids.manualCity.value='NATAL';await b.ids.manualCity.fire('change');
  await b.ids.manualGenerate.fire('click');
  assert.match(b.ids.manualOutput.value,/Empresa A/);assert.match(b.ids.manualOutput.value,/Empresa B/);
  await b.ids.manualCopy.fire('click');assert.match(b.getCopied(),/Empresa A/);
  assert.equal(shared.history.length,2);
  a.ids.manualCity.value='NATAL';await a.ids.manualCity.fire('change');
  await a.ids.manualGenerate.fire('click');
  assert.equal(a.ids.manualOutput.value,'');
  assert.match(a.ids.manualStatus.textContent,/Nenhum contrato disponível/);
  await b.ids.manualSentTab.fire('click');assert.match(b.ids.manualSentStatus.textContent,/2 contratos/);
  shared.baseUnavailable=true;
  const c=boot(shared);await c.doc.fire('DOMContentLoaded');await c.ids.manualSentTab.fire('click');
  assert.match(c.ids.manualSentStatus.textContent,/2 contratos/,'history independent of SAFRA base');
  c.scope.value='recife';await c.scope.fire('change');assert.match(c.ids.manualSentStatus.textContent,/0 contratos/);
  c.scope.value='all';await c.scope.fire('change');assert.match(c.ids.manualSentStatus.textContent,/2 contratos/);
  assert.equal(shared.history.length,2);shared.baseUnavailable=false;
  shared.revision=2;
  await b.ids.manualGenerate.fire('click');assert.equal(b.ids.manualOutput.value,'');assert.match(b.ids.manualFileName.textContent,/versão 2/);
  await b.doc.fire('dominium:auth-cleared');assert.equal(b.ids.manualOutput.value,'');assert.equal(b.ids.manualGenerate.disabled,true);
});
