/* Análise Backlog > Painel Manual. Shared SAFRA independent of Base 106. */
(() => {
  'use strict';
  const MAX_BYTES = 32 * 1024 * 1024;
  const MAX_ROWS = 100000;
  const API = '/api/fora-rota/manual';
  const text = value => value == null ? '' : String(value).trim().replace(/[\r\n\t]+/g, ' ');
  const norm = value => text(value).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase().replace(/[^A-Z0-9]+/g, ' ').trim();
  const unique = values => [...new Set(values.filter(Boolean))];
  const valid = value => !!text(value) && !/^(?:[-–—]+|#?N\/?[DA]|NÃO INFORMADO|SEM INFORMAÇÃO|NULL)$/i.test(text(value));
  const required = ['CD_NET', 'NM_CIDADE', 'NOME', 'ENDEREÇO', 'BAIRRO', 'EPO'];
  const used = [...required, 'CHAVE', 'DDD', 'TEL SMS', 'TEL URA', 'TEL AGENDA CONFIRMADA', 'END ALTERNATIVO',
    'NR_SERIAL', 'NR_MAC', 'Sub Tipo de Equip', 'DS_SUBTIPO_EQPTO', 'DS_MODELO_EQPTO', 'DATA_PEND', 'NR_DIAS_EM_ABERTO'];
  const profiles = {
    NATAL: 'natal', PARNAMIRIM: 'natal', FORTALEZA: 'fortaleza', MOSSORO: 'mossoro',
    RECIFE: 'recife', OLINDA: 'recife', JABOATAO: 'recife', 'JABOATAO DOS GUARARAPES': 'recife'
  };
  const profileFor = city => profiles[norm(city)] || '';
  const contractNumber = value => {
    const s = text(value);
    return /^\d{4,15}$/.test(s) ? s : '';
  };
  const clean = value => valid(value) ? text(value) : '';
  function contacts(row) {
    const ddd = text(row['DDD']).replace(/\D/g, '');
    return unique(['TEL SMS','TEL AGENDA CONFIRMADA','TEL URA'].flatMap(key =>
      text(row[key]).split(/[\/;,|_]+/).map(value => {
        let digits = value.replace(/\D/g, '');
        if (/^55\d{10,11}$/.test(digits)) digits = digits.slice(2);
        if (/^\d{8,9}$/.test(digits) && /^\d{2}$/.test(ddd)) digits = ddd + digits;
        return /^\d{10,11}$/.test(digits) && !/^(\d)\1+$/.test(digits) ? digits : '';
      })));
  }
  function rowsFromWorkbook(workbook, xlsx) {
    const names = [...workbook.SheetNames].sort((a,b) => Number(norm(b)==='SAFRA DADOS')-Number(norm(a)==='SAFRA DADOS'));
    for (const name of names) {
      const rows = xlsx.utils.sheet_to_json(workbook.Sheets[name], {header:1, defval:'', raw:true, blankrows:false});
      const index = rows.slice(0,60).findIndex(row => required.every(k => row.some(cell => norm(cell)===norm(k))));
      if (index < 0) continue;
      if (rows.length-index-1 > MAX_ROWS) throw Error('Base maior que 100 mil linhas.');
      const header = rows[index].map(norm);
      const columns = used.map(key => [key,header.indexOf(norm(key))]);
      return rows.slice(index+1).map(row => Object.fromEntries(columns.map(([key,i]) => [key,i<0?'':row[i]])));
    }
    throw Error('Aba SAFRA DADOS inválida: não encontrei CD_NET, NM_CIDADE, NOME, ENDEREÇO, BAIRRO e EPO.');
  }
  function rowsFromHtml(html) {
    // Extract only the inert JSON payload, never evaluate markup or scripts.
    const match = /<script\b(?=[^>]*\bid\s*=\s*["']dados["'])(?=[^>]*\btype\s*=\s*["']application\/json["'])[^>]*>([\s\S]*?)<\/script\s*>/i.exec(html);
    if (!match) throw Error('HTML SAFRA inválido: bloco JSON de dados não encontrado.');
    return unpackRows(JSON.parse(match[1]));
  }
  function unpackRows(payload) {
    if (!Array.isArray(payload?.cols)) throw Error('Colunas SAFRA inválidas.');
    const cols = new Map(payload.cols.map(col => [norm(col?.n), col]));
    const length = cols.get('CD NET')?.v?.length ?? cols.get('CD NET')?.i?.length;
    if (!Number.isInteger(length) || length < 1 || length > MAX_ROWS) throw Error('Quantidade de linhas SAFRA inválida.');
    if (required.some(key => !cols.has(norm(key)))) throw Error('Colunas obrigatórias ausentes no HTML.');
    const readers = used.map(key => {
      const col = cols.get(norm(key));
      if (!col) return [key, ()=>''];
      if (Array.isArray(col.v) && col.v.length===length) return [key,i=>col.v[i]];
      if (Array.isArray(col.d) && Array.isArray(col.i) && col.i.length===length &&
          col.i.every(i=> i==null || (Number.isInteger(i) && i>=-1 && i<col.d.length))) return [key,i=>col.d[col.i[i]]??''];
      throw Error('Coluna SAFRA inválida: '+key);
    });
    return Array.from({length},(_,i)=>Object.fromEntries(readers.map(([key,read])=>[key,read(i)])));
  }
  function packRows(rows) {
    return {cols:used.map(n=>{
      const v=rows.map(row=>text(row[n]));
      const d=unique(v), lookup=new Map(d.map((value,i)=>[value,i]));
      const i=v.map(value=>lookup.get(value)??-1);
      return JSON.stringify({d,i}).length<JSON.stringify(v).length?{n,d,i}:{n,v};
    })};
  }
  function mergeRows(rows) {
    const records = new Map();
    let ignored = 0;
    for (const row of rows) {
      const contract = contractNumber(row.CD_NET), city = norm(row.NM_CIDADE), profile = profileFor(city), epo = clean(row.EPO);
      if (!contract || !city) { ignored++; continue; }
      // City + CD_NET identifies the customer, CHAVE is the base-prefixed identifier.
      // Keep different EPOs isolated; conflicting EPOs are blocked at generation.
      const key = [city,contract,norm(epo)].join('|');
      const r = records.get(key) || {key,profile,city,contract,epo,name:'',address:'',bairro:'',altAddress:'',phones:[],equipment:[],days:0,conflict:false};
      for (const [field,column] of [['name','NOME'],['address','ENDEREÇO'],['bairro','BAIRRO'],['altAddress','END ALTERNATIVO']]) {
        const next = clean(row[column]);
        if (next && r[field] && norm(next)!==norm(r[field]) && ['name','address','bairro'].includes(field)) r.conflict=true;
        if (!r[field]) r[field]=next;
      }
      r.phones=unique([...r.phones,...contacts(row)]);
      const serial=clean(row.NR_SERIAL), mac=clean(row.NR_MAC);
      const label=clean(row['Sub Tipo de Equip']) || clean(row.DS_SUBTIPO_EQPTO) || clean(row.DS_MODELO_EQPTO);
      const id=norm(serial)||norm(mac);
      const item={id,serial,mac,label};
      if (id || label) {
        const existing = r.equipment.find(e=>id && (serial && e.serial ? norm(e.serial)===norm(serial) : mac && norm(e.mac)===norm(mac)));
        if (existing) {
          if (!existing.serial) existing.serial=serial;
          if (!existing.mac) existing.mac=mac;
          if (!existing.label) existing.label=label;
        } else r.equipment.push(item);
      }
      r.days=Math.max(r.days,Number(row.NR_DIAS_EM_ABERTO)||0);
      records.set(key,r);
    }
    const epocount = new Map();
    for (const r of records.values()) {
      const k=r.city+'|'+r.contract;
      epocount.set(k,(epocount.get(k)||0)+1);
    }
    const list=[...records.values()];
    for (const r of list) if(epocount.get(r.city+'|'+r.contract)>1) r.conflict=true;
    return {records:list,ignored};
  }
  const sentKey=r=>r.profile+'|'+r.contract;
  function availableRecords(records,form,sentKeys) {
    const seen=new Set(sentKeys);
    return selectRecords(records,form).filter(ready).sort((a,b)=>b.days-a.days||a.contract.localeCompare(b.contract,'pt-BR',{numeric:true})).filter(r=>{
      if(!r.profile||seen.has(sentKey(r)))return false;seen.add(sentKey(r));return true;
    });
  }
  function ready(r) { return !!(r.epo && r.name && (r.address || r.altAddress) && !r.conflict); }
  function selectRecords(records,form) {
    const query=norm(form.search);
    return records.filter(r=>(form.city==='__all__' || r.city===form.city) && (!form.epo || norm(r.epo)===form.epo) &&
      (!form.bairro || norm(r.bairro)===form.bairro) &&
      (!query || norm([r.contract,r.name,r.address,r.bairro,r.altAddress,...r.phones].join(' ')).includes(query)));
  }
  function formatMessage(r,form) {
    const address=[r.address,r.bairro].filter(Boolean).join(' - ');
    const equipment=r.equipment.map(e=>[e.label,e.serial&&'Serial: '+e.serial,e.mac&&'MAC: '+e.mac].filter(Boolean).join(' · ')).join(' || ');
    return [
      '⭕ *FORA ROTA* ⭕',
      '*CONTRATO:* '+r.contract,
      '*EPO:* '+r.epo,
      '*CIDADE:* '+r.city,
      '*NOME:* '+r.name,
      '*END:* '+(address||'-'),
      ...(r.altAddress?['*Ret em outro end:* '+r.altAddress]:[]),
      '*AGENDA:* '+(text(form.agenda)||'08:00 - 22:00'),
      '*TEL:* '+(r.phones.join(' / ')||'-'),
      '*Técnico:* '+(text(form.technician)||'A DEFINIR'),
      '*Equipamentos:* '+(equipment||'-')
    ].join('\n');
  }

  let xlsxPromise;
  function loadXlsx() {
    if (globalThis.XLSX) return Promise.resolve(globalThis.XLSX);
    if (!xlsxPromise) xlsxPromise = new Promise((resolve,reject)=>{
      const s=document.createElement('script');
      s.src='/vendor/xlsx.full.min.js?v=20261123-2'; s.async=true;
      s.onload=()=>globalThis.XLSX?resolve(globalThis.XLSX):reject(Error('Leitor Excel indisponível.'));
      s.onerror=()=>reject(Error('Não foi possível carregar o leitor Excel.'));
      document.head.append(s);
    }).catch(error=>{xlsxPromise=null;throw error;});
    return xlsxPromise;
  }
  async function parseFile(file) {
    if (file.size>MAX_BYTES) throw Error('Arquivo maior que 32 MB.');
    if (/\.html?$/i.test(file.name)) return rowsFromHtml(await file.text());
    if (!/\.(xlsx|xls|csv)$/i.test(file.name)) throw Error('Formato não suportado. Use HTML, XLSX, XLS ou CSV SAFRA.');
    const xlsx=await loadXlsx();
    const workbook=/\.csv$/i.test(file.name)?xlsx.read(await file.text(),{type:'string',raw:true,dense:true}):xlsx.read(await file.arrayBuffer(),{type:'array',dense:true});
    return rowsFromWorkbook(workbook,xlsx);
  }

  if (typeof module!=='undefined' && module.exports) module.exports={rowsFromHtml,rowsFromWorkbook,packRows,unpackRows,mergeRows,selectRecords,formatMessage,ready,profileFor,norm,sentKey,availableRecords};
  if (typeof document==='undefined') return;
  document.addEventListener('DOMContentLoaded',()=>{
    const root=document.querySelector('[data-backlog-pane="manual"]');
    const historyRoot=document.querySelector('[data-backlog-pane="manual-sent"]');
    if (!root||!historyRoot) return;
    const $=id=>root.querySelector('#manual'+id)||historyRoot.querySelector('#manual'+id);
    const file=$('File'), city=$('City'), epo=$('Epo'), bairro=$('Bairro'), search=$('Search'), quantity=$('Quantity'),
      tech=$('Technician'), agenda=$('Agenda'), output=$('Output'), status=$('Status'), stats=$('Stats'),
      generate=$('Generate'), copy=$('Copy'), clear=$('Clear'), preview=$('Preview');
    let records=[], ignored=0, epoch=0, importEpoch=0, name='', selected=[], revision=0, sharedLoaded=false, busy=false, refreshing=null;
    let sentRows=[],sentKeys=new Set(),historyLoaded=false,historyLimit=100,batchId='',registered=false,historyRefreshing=null;
    const scopeSelect=document.getElementById('backlogCityScope');
    const scope=()=>{
      const value=scopeSelect?.value||'top';
      if (value!=='top') return value;
      const label=norm(document.querySelector('#profileTabs .profile-tab.active')?.textContent);
      if(label.includes('TODOS'))return 'all';
      if(label.includes('FORTALEZA'))return 'fortaleza';
      if(label.includes('MOSSORO'))return 'mossoro';
      if(label.includes('RECIFE'))return 'recife';
      return 'natal';
    };
    const say=(message,type='')=>{status.textContent=message;status.className=('dfr-status '+type).trim();};
    function invalidate(){epoch++;selected=[];batchId='';registered=false;output.value='';copy.disabled=true;preview.replaceChildren();}
    function renderHistory(){
      const target=$('SentResults'), searchTerm=norm($('SentSearch').value), currentScope=scope();
      target.replaceChildren();
      const matches=sentRows.filter(r=>(currentScope==='all'||r.profile===currentScope)&&(!searchTerm||norm([r.contract,r.city,r.bairro,r.epo,r.technician,r.agenda].join(' ')).includes(searchTerm))).sort((a,b)=>String(b.registered_at).localeCompare(String(a.registered_at)));
      $('SentStatus').textContent=historyLoaded?matches.length.toLocaleString('pt-BR')+' contratos registrados':'Histórico indisponível.';
      $('SentMore').hidden=matches.length<=historyLimit;
      if(!matches.length)return;
      const table=document.createElement('table'), head=document.createElement('thead'), tr=document.createElement('tr'), body=document.createElement('tbody');
      for(const label of ['Contrato','Cidade','Bairro','EPO','Técnico','Agenda','Registro']){const th=document.createElement('th');th.textContent=label;tr.append(th);}
      head.append(tr);table.append(head);
      for(const r of matches.slice(0,historyLimit)){const row=document.createElement('tr');for(const value of [r.contract,r.city,r.bairro,r.epo,r.technician,r.agenda,new Date(r.registered_at).toLocaleString('pt-BR')]){const td=document.createElement('td');td.textContent=String(value);row.append(td);}body.append(row);}
      table.append(body);target.append(table);
    }
    async function refreshHistory(){
      if(historyRefreshing)return historyRefreshing;
      const ticket=importEpoch;
      const task=(async()=>{
        const result=await request(API+'?history=1',{timeoutMs:120000});
        if(ticket!==importEpoch)throw Error('Sessão alterada');
        if(!Array.isArray(result.rows))throw Error('Histórico inválido');
        sentRows=result.rows;sentKeys=new Set(sentRows.map(sentKey));historyLoaded=true;renderHistory();
      })();
      historyRefreshing=task;
      try{return await task;}finally{if(historyRefreshing===task)historyRefreshing=null;}
    }
    async function refreshHistoryOnly(){
      if(busy)return;
      const ticket=importEpoch;
      // The dedicated history tab must work even if the SAFRA base is unavailable.
      try{await refreshHistory();}catch{if(ticket===importEpoch){historyLoaded=false;renderHistory();}}
      finally{if(ticket===importEpoch)update();}
    }
    function options(el,values,placeholder,preferred,auto=true){
      const before=preferred??el.value;
      el.replaceChildren(new Option(placeholder,''));
      for (const [value,label] of values) el.add(new Option(label,value));
      el.value=values.some(([v])=>v===before)?before:(auto&&values.length===1?values[0][0]:'');
    }
    function form(){return {city:city.value,epo:epo.value,bairro:bairro.value,search:search.value,quantity:quantity.value,technician:tech.value,agenda:agenda.value};}
    function update(){
      const matched=selectRecords(records,form()), available=availableRecords(records,form(),sentKeys), sentCount=matched.filter(r=>sentKeys.has(sentKey(r))).length;
      stats.replaceChildren();
      for (const [label,value] of [['Contratos no filtro',matched.length],['Disponíveis',available.length],['Já registrados',sentCount],['Sem dados/conflito',matched.filter(r=>!ready(r)&&!sentKeys.has(sentKey(r))).length],['Equipamentos',matched.reduce((n,r)=>n+r.equipment.length,0)]]) {
        const card=document.createElement('article'), title=document.createElement('span'), number=document.createElement('strong');
        title.textContent=label;number.textContent=value.toLocaleString('pt-BR');card.append(title,number);stats.append(card);
      }
      generate.disabled=busy||!sharedLoaded||!historyLoaded||!available.length||!city.value;
      copy.disabled=busy||!historyLoaded||!selected.length||registered;
      clear.disabled=busy;
    }
    function updateBairros(){
      const list=records.filter(r=>(city.value==='__all__'||r.city===city.value) && (!epo.value || norm(r.epo)===epo.value));
      const values=new Map();
      for(const r of list) if(r.bairro) values.set(norm(r.bairro),r.bairro);
      options(bairro,[...values.entries()].sort((a,b)=>a[1].localeCompare(b[1],'pt-BR')),'Todos os bairros',undefined,false);
      update();
    }
    function updateEpos(){
      const values=new Map();
      for(const r of records) if((city.value==='__all__'||r.city===city.value) && r.epo) values.set(norm(r.epo),r.epo);
      options(epo,[...values.entries()].sort((a,b)=>a[1].localeCompare(b[1],'pt-BR')),'Todas as EPOs',undefined,false);
      updateBairros();
    }
    function updateCities(){
      const currentScope=scope();
      const cities=unique(records.filter(r=>currentScope==='all'||r.profile===currentScope).map(r=>r.city)).sort();
      const choices=cities.map(c=>[c,c]);
      if(currentScope==='all'&&cities.length>1)choices.unshift(['__all__','Todas as cidades do painel']);
      options(city,choices,'Selecione a cidade');
      updateEpos();
    }
    function setBase(parsed,source,rev,created){
      invalidate();records=parsed.records;ignored=parsed.ignored;name=source||'';revision=rev;sharedLoaded=true;
      $('FileName').textContent=revision?'Base compartilhada: '+name+' • versão '+revision+(created?' • '+new Date(created).toLocaleString('pt-BR'):''):'Nenhuma base compartilhada importada';
      updateCities();
    }
    async function refresh({force=false,quiet=false}={}){
      if(refreshing)return refreshing;
      const ticket=importEpoch;
      const task=(async()=>{
        try{
          if(typeof request!=='function')throw Error('Sessão Dominium indisponível.');
          await refreshHistory();
          if(ticket!==importEpoch)return false;
          const result=await request(API+'?revision='+(force||!sharedLoaded?0:revision),{timeoutMs:120000});
          if(ticket!==importEpoch)return false;
          if(!Number.isInteger(result.revision)||result.revision<0)throw Error('Versão inválida da base.');
          if(!result.revision){setBase({records:[],ignored:0},'',0,null);if(!quiet)say('Importe o painel SAFRA para disponibilizá-lo a todos.');return true;}
          if(result.revision===revision&&sharedLoaded&&!result.data){update();return true;}
          const parsed=mergeRows(unpackRows(result.data));
          setBase(parsed,result.source_name,result.revision,result.created_at);
          say(parsed.records.length.toLocaleString('pt-BR')+' contratos na base compartilhada.','success');return true;
        }catch(error){
          if(ticket===importEpoch){sharedLoaded=false;historyLoaded=false;invalidate();update();say('Base ou histórico indisponível: '+error.message,'error');}
          return false;
        }
      })();
      refreshing=task;
      try{return await task;}finally{if(refreshing===task)refreshing=null;}
    }
    file.addEventListener('change',async()=>{
      if(!file.files?.length||busy)return;
      const files=[...file.files];file.value='';
      busy=true;invalidate();file.disabled=true;update();say('Lendo arquivo SAFRA…');
      try{
        if(!await refresh({quiet:true}))return;
        const ticket=importEpoch, expected=revision;
        let rows=[];
        for(const f of files) {
          const part=await parseFile(f);
          if(rows.length+part.length>MAX_ROWS)throw Error('Selecione até 100 mil linhas por importação.');
          rows=rows.concat(part);
        }
        if(ticket!==importEpoch)return;
        const parsed=mergeRows(rows);
        if(!parsed.records.length)throw Error('Nenhum contrato válido encontrado.');
        if(!window.confirm('Substituir a base SAFRA compartilhada por '+parsed.records.length.toLocaleString('pt-BR')+' contratos? A alteração vale para todos os controladores.')){say('Importação cancelada. Base anterior mantida.');return;}
        const source=files.map(f=>f.name).join(', ').slice(0,200);
        const data=packRows(rows);
        const result=await request(API,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({expected_revision:expected,source_name:source,data}),timeoutMs:120000});
        if(ticket!==importEpoch)return;
        if(!Number.isInteger(result.revision)||result.revision!==expected+1)throw Error('Gravação não confirmada.');
        city.value='';epo.value='';bairro.value='';search.value='';
        setBase(parsed,source,result.revision,result.created_at);
        say(parsed.records.length.toLocaleString('pt-BR')+' contratos salvos para todos; '+parsed.ignored+' linhas inválidas ignoradas.','success');
      }catch(error){say('Importação não aplicada: '+error.message,'error');if(error.status===409)await refresh({force:true});}
      finally{busy=false;file.disabled=false;update();}
    });
    const change=(fn)=>()=>{invalidate();fn();};
    city.addEventListener('change',change(()=>{epo.value='';bairro.value='';updateEpos();}));
    epo.addEventListener('change',change(()=>{bairro.value='';updateBairros();}));
    bairro.addEventListener('change',change(update));
    [search,quantity,tech,agenda].forEach(el=>el.addEventListener('input',change(update)));
    let lastScope=scope();
    function scopeChanged(){const next=scope();if(next===lastScope)return;lastScope=next;invalidate();updateCities();renderHistory();}
    scopeSelect?.addEventListener('change',scopeChanged);
    const top=document.getElementById('profileTabs');
    if(top) new MutationObserver(scopeChanged).observe(top,{childList:true,attributes:true,subtree:true,attributeFilter:['class']});
    generate.addEventListener('click',async()=>{
      if(busy)return;
      const ticket=epoch, current=form();
      busy=true;update();const ok=await refresh({quiet:true});busy=false;update();
      if(!ok||ticket!==epoch){say('Base ou filtros alterados. Gere novamente.','error');return;}
      if(!current.city)return say('Escolha a cidade.','error');
      const n=Math.min(100,Math.max(1,Math.floor(Number(current.quantity)||1)));
      invalidate();
      selected=availableRecords(records,current,sentKeys).slice(0,n);
      batchId=crypto.randomUUID();
      if(!selected.length)return say('Nenhum contrato disponível.','error');
      output.value=selected.map(r=>formatMessage(r,current)).join('\n\n');
      const table=document.createElement('table'), head=document.createElement('thead'), tr=document.createElement('tr'), body=document.createElement('tbody');
      for(const label of ['Contrato','Bairro','EPO','Equipamentos','Dias em aberto']){const th=document.createElement('th');th.textContent=label;tr.append(th);}
      head.append(tr);table.append(head);
      for(const r of selected){const row=document.createElement('tr');for(const value of [r.contract,r.bairro||'-',r.epo,r.equipment.length,r.days]){const td=document.createElement('td');td.textContent=String(value);row.append(td);}body.append(row);}
      table.append(body);preview.append(table);
      copy.disabled=false;say(selected.length+' mensagens geradas. Confira no TOA antes de enviar.','success');
    });
    copy.addEventListener('click',async()=>{
      if(busy||registered||!selected.length||!output.value)return;
      if(!window.confirm('Conferiu estes contratos no TOA e deseja registrar a rota no histórico manual antes de copiar?'))return;
      const value=output.value,ticket=epoch,current=form(),claimRevision=revision;
      const rows=selected.map(r=>({profile:r.profile,contract:r.contract,city:r.city,bairro:r.bairro||'',epo:r.epo,technician:text(current.technician)||'A DEFINIR',agenda:text(current.agenda)||'08:00 - 22:00'}));
      busy=true;update();
      try{
        const result=await request(API,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'claim',revision:claimRevision,batch_id:batchId,rows}),timeoutMs:120000});
        if(result.count!==rows.length)throw Error('Registro não confirmado');
        registered=true;
        for(const r of rows)sentKeys.add(sentKey(r));
        if(ticket!==epoch){say('Rotas registradas no histórico.','success');return;}
        try{await navigator.clipboard.writeText(value);say('Rotas registradas e texto copiado. Nenhuma mensagem foi enviada automaticamente.','success');}
        catch{output.focus();output.select();say('Rotas registradas. Use Ctrl+C para copiar o texto selecionado.','success');}
        try{await refreshHistory();}catch{historyLoaded=false;renderHistory();}
      }catch(error){say('Registro não confirmado: '+error.message,'error');if(error.status===409){invalidate();await refresh({force:true,quiet:true});say('Base alterada ou contrato já registrado. Gere novamente.','error');}}
      finally{busy=false;update();}
    });
    $('SentSearch').addEventListener('input',()=>{historyLimit=100;renderHistory();});
    $('SentMore').addEventListener('click',()=>{historyLimit+=100;renderHistory();});
    function reset(){importEpoch++;historyRefreshing=null;invalidate();records=[];ignored=0;name='';revision=0;sharedLoaded=false;historyLoaded=false;sentRows=[];sentKeys=new Set();renderHistory();file.value='';search.value='';$('FileName').textContent='Nenhuma base carregada';city.value='';epo.value='';bairro.value='';updateCities();say('Importe um arquivo SAFRA.');}
    clear.addEventListener('click',()=>{if(!busy)refresh({force:true});});
    const workspaceOpened=()=>!document.getElementById('backlogWorkspace')?.classList.contains('hidden');
    const opened=()=>workspaceOpened()&&!root.classList.contains('hidden');
    const historyOpened=()=>workspaceOpened()&&!historyRoot.classList.contains('hidden');
    document.querySelector('[data-backlog-tab=manual]')?.addEventListener('click',()=>{if(!busy)refresh();});
    document.querySelector('[data-backlog-tab=manual-sent]')?.addEventListener('click',()=>{historyLimit=100;renderHistory();return refreshHistoryOnly();});
    function refreshVisible(){if(busy)return;if(historyOpened())refreshHistoryOnly();else if(opened())refresh({quiet:true});}
    document.addEventListener('dominium:module-change',refreshVisible);
    setInterval(()=>{if(!document.hidden)refreshVisible();},30000);
    document.addEventListener('dominium:auth-cleared',reset);
    updateCities();
  });
})();
