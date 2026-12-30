(function(global){
  'use strict';
  const normalize=value=>String(value??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim().toUpperCase().replace(/\s+/g,' ');
  const categories=[
    ['retirada','Retirada fora TOA',['RETIRADA FORA TOA']],
    ['correcao','Correção de estoque',['CORRECAO ESTOQUE','CORRECAO DE ESTOQUE']],
    ['streaming','Base entrega streaming',['BASE ENTREGA STREAMING']],
    ['troca','Troca de equipamento',['TROCA DE EQUIPAMENTO','TROCA EQUIPAMENTO']],
  ];
  function serviceOptions(services=[]){
    return categories.map(([key,label,aliases])=>({key,label,service:services.find(s=>aliases.includes(normalize(s)))||''}));
  }
  function validateDraft(input,context){
    const contract=String(input.contract||'').trim(),installer=String(input.installer||''),service=String(input.service||''),code=String(input.code||'');
    if(!context.nativeEnabled)throw new Error('Criação manual não homologada nesta praça.');
    if(!/^\d{7}$/.test(contract))throw new Error('A criação nativa atual exige contrato de 7 dígitos; não truncar.');
    if(!context.technicians.some(t=>String(t.installer_id)===installer))throw new Error('Selecione um técnico cadastrado nesta praça.');
    if(!service||!serviceOptions(context.services).some(item=>item.service===service))throw new Error('Serviço ainda não habilitado nesta praça.');
    if(!['430','409','706'].includes(code)||!context.codes.includes(code))throw new Error('Código de baixa não homologado nesta praça.');
    return {contract,installer,service,code};
  }
  function confirmedContract(result){
    return result?.ok===true&&result.read_only===true&&/^(?:\d{7}|\d{9})$/.test(String(result.contract||''))?String(result.contract):'';
  }
  function mount({request,getContext,loadTechnicians,prepareCreate,openClose}){
    const byId=id=>document.getElementById(id),dialog=byId('descManualDeskDialog');
    if(!dialog)return;
    const form=byId('descDeskCreateForm'),lookupForm=byId('descDeskLookupForm');
    const tech=byId('descDeskTechnician'),service=byId('descDeskService'),code=byId('descDeskCode'),contract=byId('descDeskContract');
    const search=byId('descDeskTechnicianSearch'),serial=byId('descDeskSerial'),answer=byId('descDeskResult'),status=byId('descDeskLookupStatus'),use=byId('descDeskUseContract'),close=byId('descDeskOpenClose'),submit=byId('descDeskReview'),lookupButton=byId('descDeskLookup');
    let epoch=0,confirmed='',busy=false,openedProfile='';
    function clearLookup(){confirmed='';answer.textContent='';status.textContent='';use.disabled=true;close.disabled=true;}
    function current(){const c=getContext();return dialog.open&&c.canOperate&&c.profile===openedProfile;}
    function refresh(){
      const c=getContext(), previous=tech.value, priorService=service.value, priorCode=code.value;
      const term=normalize(search.value);
      tech.replaceChildren(new Option('Selecione um técnico',''),...c.technicians.filter(t=>normalize(t.technician_name+' '+t.installer_id).includes(term)).map(t=>new Option(t.technician_name+' · '+t.installer_id,String(t.installer_id))));
      if([...tech.options].some(o=>o.value===previous))tech.value=previous;
      service.replaceChildren(...serviceOptions(c.services).map(s=>{const o=new Option(s.label+(s.service?'':' · indisponível'),s.service||'');o.disabled=!s.service;return o;}));
      if(priorService&&[...service.options].some(o=>o.value===priorService))service.value=priorService;
      else service.value=[...service.options].find(o=>!o.disabled)?.value||'';
      code.replaceChildren(...['430','409','706'].filter(x=>c.codes.includes(x)).map(x=>new Option(x,x)));
      code.value=c.codes.includes(priorCode)?priorCode:c.codes.includes('430')?'430':code.options[0]?.value||'';
      const enabled=c.canCreate&&c.nativeEnabled&&c.profile===openedProfile&&c.canOperate;
      byId('descDeskCreateStatus').textContent=!enabled?'Criação indisponível nesta praça/perfil. Consulta Atlas permanece somente leitura.':serviceOptions(c.services).some(x=>!x.service)?'Tipos indisponíveis precisam de cadastro/protocolo homologado; nenhum código será inventado.':'Confira contrato, técnico e tipo. A baixa não é automática.';
      for(const el of [search,tech,service,code,contract])el.disabled=!enabled;
      submit.disabled=!enabled;
      lookupButton.disabled=busy||!c.canOperate;serial.disabled=busy;
    }
    async function open(){
      const c=getContext();if(!c.canOperate||!c.profile||c.allCities)return;
      ++epoch;busy=false;openedProfile=c.profile;form.reset();lookupForm.reset();clearLookup();
      dialog.showModal();refresh();contract.focus();
      if(c.canCreate&&c.nativeEnabled&&!c.technicians.length){await loadTechnicians();if(current())refresh();}
    }
    byId('descManualDeskOpen').addEventListener('click',()=>void open());
    byId('descManualDeskCancel').addEventListener('click',()=>dialog.close());
    dialog.addEventListener('close',()=>{++epoch;busy=false;clearLookup();});
    document.addEventListener('dominium:module-change',()=>{if(dialog.open)dialog.close();});
    search.addEventListener('input',refresh);
    serial.addEventListener('input',()=>{++epoch;busy=false;clearLookup();lookupButton.disabled=false;});
    lookupForm.addEventListener('submit',async event=>{
      event.preventDefault();if(!current()||busy)return;
      const value=serial.value.trim();if(!value)return;
      const token=++epoch;busy=true;clearLookup();status.textContent='Consultando Atlas…';lookupButton.disabled=true;serial.disabled=true;
      try{
        const data=await request('/api/disconnection/serial-lookup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mode:'contract_only',serial:value}),timeoutMs:120000});
        if(token!==epoch||!current())return;
        confirmed=confirmedContract(data);
        if(!confirmed)throw new Error('Atlas não confirmou um contrato único.');
        answer.textContent='Contrato '+confirmed+' · Serial '+String(data.serial||value)+(data.type?' · '+String(data.type):'');
        status.textContent='Consulta confirmada; nenhuma O.S. alterada.';
        use.disabled=!(getContext().canCreate&&getContext().nativeEnabled&&/^\d{7}$/.test(confirmed));close.disabled=!getContext().canClose;
      }catch(error){if(token===epoch&&current())status.textContent=error.message||'Consulta não confirmada.';}
      finally{if(token===epoch){busy=false;lookupButton.disabled=false;serial.disabled=false;}}
    });
    use.addEventListener('click',()=>{if(current()&&confirmed&&!use.disabled){contract.value=confirmed;contract.focus();}});
    close.addEventListener('click',()=>{if(current()&&confirmed&&!close.disabled){const value=confirmed;dialog.close();openClose(value);}});
    form.addEventListener('submit',event=>{
      event.preventDefault();if(!current()||!getContext().canCreate)return;
      try{const draft=validateDraft({contract:contract.value,installer:tech.value,service:service.value,code:code.value},getContext());dialog.close();prepareCreate(draft);}
      catch(error){byId('descDeskCreateStatus').textContent=error.message;}
    });
    return {open,refresh};
  }
  const api={serviceOptions,validateDraft,confirmedContract,mount};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else global.DominiumDescManualDesk=api;
})(typeof window!=='undefined'?window:globalThis);
