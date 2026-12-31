(function(global){
  'use strict';
  const normalize=value=>String(value??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim().toUpperCase().replace(/\s+/g,' ');
  const categories=[
    ['retirada','Retirada fora TOA',['RETIRADA FORA TOA']],
    ['correcao','Correção de estoque',['CORRECAO ESTOQUE','CORRECAO DE ESTOQUE']],
    ['streaming','Base entrega streaming',['BASE ENTREGA STREAMING']],
    ['troca','Troca de equipamento',['TROCA DE EQUIPAMENTO','TROCA EQUIPAMENTO']],
  ];
  const validContract=value=>/^\d{7,9}$/.test(String(value||'').trim());
  const scoped=(path,profile)=>path+(path.includes('?')?'&':'?')+'profile='+encodeURIComponent(profile);
  function serviceOptions(services=[]){
    return categories.map(([key,label,aliases])=>({key,label,service:services.find(s=>aliases.includes(normalize(s)))||''}));
  }
  function validateDraft(input,context){
    const contract=String(input.contract||'').trim(),installer=String(input.installer||''),service=String(input.service||''),code=String(input.code||'');
    if(!context.nativeEnabled)throw new Error('Criação manual não homologada nesta praça.');
    if(!/^\d{7}$/.test(contract))throw new Error('O cadastro nativo desta praça ainda exige contrato de 7 dígitos; não truncar.');
    if(!context.technicians.some(t=>String(t.installer_id)===installer))throw new Error('Selecione um técnico cadastrado nesta praça.');
    if(!service||!serviceOptions(context.services).some(item=>item.service===service))throw new Error('Serviço ainda não habilitado nesta praça.');
    if(!['430','409','706'].includes(code)||!context.codes.includes(code))throw new Error('Código de baixa não homologado nesta praça.');
    return {contract,installer,service,code};
  }
  function confirmedContract(result){
    return result?.ok===true&&result.read_only===true&&/^(?:\d{7}|\d{9})$/.test(String(result.contract||''))?String(result.contract):'';
  }
  function orderPath(date,contract){
    return '/api/orders?date='+encodeURIComponent(date)+'&status=field&service_type=all&wait_for_fresh=1&adhesion_official_read=1&adhesion_contract='+encodeURIComponent(contract);
  }
  function matchCreatedOrder(payload,draft,date){
    if(payload?.source!=='imperium_v16'||payload?.scoped_contract!==draft.contract||payload?.stale!==false)throw new Error('A consulta oficial do contrato não foi confirmada.');
    const exact=selectOrders(payload,draft.contract,date).filter(o=>String(o.num_os||'').replace(/\s/g,'')===draft.contract+draft.contract&&normalize(o.service)===normalize(draft.service)&&/^\d+$/.test(String(o.id_os)));
    if(exact.length!==1)throw new Error(exact.length?'Mais de uma O.S. corresponde ao cadastro.':'O cadastro ainda não apareceu em campo no Imperium. Não reenvie.');
    return exact[0];
  }
  function isDeskService(order){
    const s=normalize(order?.service);
    return /^(DESC(?:ONEXAO)?\b|RETIRADA\b|CORRECAO (?:DE )?ESTOQUE\b|BASE ENTREGA STREAMING\b|TROCA (?:DE )?EQUIPAMENTO\b|ENVIO DE CHIP VIA TECNICO\b)/.test(s);
  }
  function selectOrders(payload,contract,date){
    if(payload?.stale||payload?.date!==date||!Array.isArray(payload?.orders))throw new Error('A leitura do Imperium não foi confirmada. Atualize antes de baixar.');
    return payload.orders.filter(o=>String(o.contract)===contract&&normalize(o.status)==='EM CAMPO'&&isDeskService(o));
  }
  function canCloseOrder(order){
    if(!order||order.read_only||order.operation_blockers?.length||!order.approved_state_hash||!/^\d+$/.test(String(order.id_os))||!isDeskService(order))return false;
    return order.operation_source==='imperium_cache'?Boolean(order.manual_scope?.state_hash):
      order.operation_source==='toa_import'&&Boolean(order.operation_identity?.activity_id&&order.import_scope?.source_hash);
  }
  function closeCodesFor(order,codes){
    if(!order)return [];
    const service=normalize(order.service);
    if(service.includes('CHIP'))return codes.filter(c=>c==='706');
    if(service.includes('STREAMING')||service.includes('TROCA'))return codes.filter(c=>c==='409');
    return codes.filter(c=>c==='430'||c==='409');
  }
  function parseSerials(value,code){
    const items=String(value||'').trim().split(/[\s,;]+/).filter(Boolean).map(x=>x.toUpperCase());
    if(items.some(x=>!(code==='706'?/^[A-Z0-9]{4,25}$/:/^[A-Z0-9]{8,25}$/).test(x)))throw new Error('Confira os seriais: use letras e números, um por linha.');
    if(new Set(items).size!==items.length)throw new Error('Serial duplicado: retire a repetição.');
    if(items.length>300||(code==='706'&&items.length!==1))throw new Error('Quantidade de seriais inválida para o código.');
    return items;
  }
  function mount({request,getContext,loadTechnicians,prepareCreate,prepareClose,verifyCreation}){
    const byId=id=>document.getElementById(id),workspace=byId('descManualDeskWorkspace');
    if(!workspace)return;
    const form=byId('descDeskCreateForm'),lookupForm=byId('descDeskLookupForm'),orderForm=byId('descDeskOrderForm');
    const tech=byId('descDeskTechnician'),service=byId('descDeskService'),code=byId('descDeskCode'),contract=byId('descDeskContract');
    const search=byId('descDeskTechnicianSearch'),serial=byId('descDeskSerial'),answer=byId('descDeskResult'),status=byId('descDeskLookupStatus'),use=byId('descDeskUseContract'),close=byId('descDeskOpenClose'),submit=byId('descDeskReview'),lookupButton=byId('descDeskLookup');
    const orderContract=byId('descDeskOrderContract'),orderSelect=byId('descDeskOrders'),orderStatus=byId('descDeskOrderStatus'),orderCode=byId('descDeskOrderCode'),orderSerials=byId('descDeskOrderSerials'),orderReview=byId('descDeskOrderReview'),orderSearch=byId('descDeskOrderSearch'),orderDetail=byId('descDeskOrderDetail');
    let epoch=0,lookupToken=0,orderToken=0,confirmed='',busy=false,orderBusy=false,openedKey='',rows=[],createResult=null,ownCreate=false,confirmedSerial='';
    const feedback=byId('descDeskCreateFeedback'),createMessage=byId('descDeskCreateResult'),verifyButton=byId('descDeskVerifyCreate'),createdClose=byId('descDeskCreatedClose');
    let techStamp='',serviceStamp='',codeStamp='',verifyBusy=false,autoVerified=null,createdContract='',createdId='',ownDraft=null,installerToken=0;
    function showCreation(message,state='neutral',verified=false,check=false){
      feedback.hidden=!message;feedback.dataset.state=state;createMessage.textContent=message;
      createdClose.hidden=!verified;verifyButton.hidden=!check;verifyButton.disabled=verifyBusy;
    }
    async function checkCreation(){
      if(!current()||verifyBusy||!ownDraft||typeof verifyCreation!=='function')return;
      const token=epoch;verifyBusy=true;showCreation('Consultando a O.S. no Imperium, sem reenviar o cadastro…','uncertain',false,true);
      try{
        await verifyCreation(ownDraft,()=>token===epoch&&current());
        if(token===epoch&&current())refresh();
      }catch(error){if(token===epoch&&current())showCreation(error.message||'Não foi possível confirmar. Não reenvie.','uncertain',false,true);}
      finally{if(token===epoch){verifyBusy=false;verifyButton.disabled=false;}}
    }
    verifyButton.addEventListener('click',()=>void checkCreation());
    createdClose.addEventListener('click',()=>{
      if(!current()||!createdContract||createdClose.hidden)return;
      if(orderContract.value!==createdContract)orderSerials.value='';
      orderContract.value=createdContract;void findOrders(createdId);orderContract.focus();
    });
    const key=c=>c.active&&c.canOperate&&!c.allCities&&!c.switching?c.profile+'|'+c.date:'';
    function current(){return Boolean(openedKey&&key(getContext())===openedKey);}
    function clearLookup(){confirmed='';confirmedSerial='';answer.textContent='';status.textContent='';use.disabled=true;close.disabled=true;}
    function clearOrders(){++orderToken;++installerToken;rows=[];orderSelect.replaceChildren(new Option('Selecione uma O.S.',''));orderDetail.textContent='';orderStatus.textContent='';orderReview.disabled=true;}
    function selected(){return rows.find(o=>String(o.id_os)===orderSelect.value);}
    function redrawOrder(){
      const c=getContext(),o=selected(),codes=closeCodesFor(o,c.codes),prior=orderCode.value;
      orderCode.replaceChildren(...codes.map(x=>new Option(x+(x==='430'?' · Retirada':x==='706'?' · Entrega de chip':' · Conclusão'),x)));
      orderCode.value=codes.includes(prior)?prior:codes[0]||'';
      orderDetail.textContent=o?['O.S. '+o.num_os,o.service,'Técnico: '+(o.technician||'a confirmar na revisão'),o.city].filter(Boolean).join('\n'):'';
      byId('descDeskSerialLabel').textContent=orderCode.value==='706'?'Serial do chip instalado':'Equipamentos removidos · seriais';
      orderReview.disabled=!current()||orderBusy||c.running||!c.canClose||!c.officialClose||!canCloseOrder(o)||!orderCode.value;
      orderSearch.disabled=!current()||orderBusy||!c.canClose;
      orderSelect.disabled=!current()||orderBusy||!rows.length;
    }
    function refresh(){
      const c=getContext(),enabled=current()&&c.canCreate&&c.nativeEnabled&&!c.creating&&!c.creationBlocked;
      const term=normalize(search.value),previous=tech.value,priorService=service.value,priorCode=code.value;
      const available=c.technicians.filter(t=>normalize(t.technician_name+' '+t.installer_id).includes(term));
      const nextTech=JSON.stringify(available.map(t=>[t.installer_id,t.technician_name]));
      if(nextTech!==techStamp){techStamp=nextTech;tech.replaceChildren(new Option('Selecione um técnico',''),...available.map(t=>new Option(t.technician_name+' · '+t.installer_id,String(t.installer_id))));if([...tech.options].some(o=>o.value===previous))tech.value=previous;}
      const options=serviceOptions(c.services),nextServices=JSON.stringify(options);
      if(nextServices!==serviceStamp){serviceStamp=nextServices;service.replaceChildren(...options.map(s=>{const o=new Option(s.label+(s.service?'':' · indisponível'),s.service||'');o.disabled=!s.service;return o;}));service.value=priorService&&[...service.options].some(o=>o.value===priorService)?priorService:[...service.options].find(o=>!o.disabled)?.value||'';}
      const codes=['430','409','706'].filter(x=>c.codes.includes(x)),nextCodes=codes.join(',');
      if(nextCodes!==codeStamp){codeStamp=nextCodes;code.replaceChildren(...codes.map(x=>new Option(x,x)));code.value=codes.includes(priorCode)?priorCode:codes[0]||'';}
      const suggested=/STREAMING|TROCA/.test(normalize(service.value)) ? '409' : '430';
      if(codes.includes(suggested))code.value=suggested;
      byId('descDeskCreateStatus').textContent=c.creating?'Cadastro enviado · aguardando confirmação do Imperium.':c.creationBlocked?'Cadastro anterior não confirmado. Verifique a O.S.; não reenvie.':!current()||!c.canCreate||!c.nativeEnabled?'Criação não disponível nesta praça/perfil.':!c.technicians.length?'Carregando técnicos…':'Data de hoje · demais campos preenchidos pelo cadastro.';
      submit.textContent=c.creating?'Aguardando confirmação…':'Revisar criação';
      for(const el of [search,tech,service,code,contract])el.disabled=!enabled;
      submit.disabled=!enabled||!service.value||!tech.value||!codes.length;
      lookupButton.disabled=busy||!current();serial.disabled=busy||!current();
      use.disabled=!confirmed||!enabled||!/^\d{7}$/.test(confirmed);close.disabled=!confirmed||!current()||!c.canClose;
      if(ownCreate&&c.creationResult&&c.creationResult!==createResult){
        createResult=c.creationResult;
        const order=createResult.orders?.find(o=>String(o.contract)===contract.value.trim()&&(o.imported||o.already_existed));
        if(createResult.uncertain){
          showCreation('Retorno incompleto do cadastro. Verificando a existência da O.S. sem repetir a operação.','uncertain',false,true);
          if(ownDraft&&autoVerified!==createResult&&!verifyBusy){autoVerified=createResult;setTimeout(()=>{if(current()&&getContext().creationResult===autoVerified)void checkCreation();},0);}
        }else if(order){
          createdContract=String(order.contract);createdId=String(order.id_os||'');
          showCreation('O.S. '+order.os_number+' · '+(createResult.read_confirmed?'localizada no Imperium':order.imported?'criada':'já existente')+'.','confirmed',true);
        }else showCreation(createResult.error||createResult.orders?.[0]?.import_status||'Confira o resultado da criação.','neutral');
      }
      redrawOrder();
    }
    function reset(){
      ++epoch;++lookupToken;busy=false;orderBusy=false;ownCreate=false;createResult=null;ownDraft=null;autoVerified=null;verifyBusy=false;createdContract='';createdId='';++installerToken;form.reset();lookupForm.reset();orderForm.reset();clearLookup();clearOrders();techStamp='';serviceStamp='';codeStamp='';showCreation('');
    }
    function sync(){
      const c=getContext(),k=key(c);
      if(k!==openedKey){
        reset();openedKey=k;
        if(k&&c.creationBlocked&&c.creationDraft&&c.creationDraft.profile===c.profile&&c.creationDraft.date===c.date){
          ownDraft=c.creationDraft;ownCreate=true;contract.value=ownDraft.contract;
        }
        if(k&&c.canCreate&&c.nativeEnabled&&!c.technicians.length)void Promise.resolve(loadTechnicians()).then(()=>{if(current())refresh();}).catch(()=>{});
      }
      if(c.active)refresh();
    }
    async function findOrders(preferredId=''){
      if(!current()||orderBusy||!getContext().canClose)return;
      const value=orderContract.value.trim();clearOrders();
      if(!validContract(value)){orderStatus.textContent='Informe um contrato de 7 a 9 dígitos.';return;}
      const c=getContext(),token=++orderToken;orderBusy=true;redrawOrder();orderStatus.textContent='Consultando o Imperium…';
      try{
        const data=await request(scoped(orderPath(c.date,value),c.profile),{timeoutMs:35000});
        if(token!==orderToken||!current())return;
        rows=selectOrders(data,value,c.date);
        orderSelect.replaceChildren(new Option('Selecione uma O.S.',''),...rows.map(o=>new Option(o.num_os+' · '+o.service+(canCloseOrder(o)?'':' · bloqueada'),String(o.id_os))));
        if(preferredId&&rows.some(o=>String(o.id_os)===preferredId))orderSelect.value=preferredId;else if(rows.length===1)orderSelect.value=String(rows[0].id_os);
        if(orderSelect.value)void loadSelectedInstaller();
        orderStatus.textContent=rows.length?rows.length+' O.S. em campo. Escolha apenas uma.':'Nenhuma O.S. de desconexão em campo para este contrato hoje.';
      }catch(error){if(token===orderToken&&current())orderStatus.textContent=error.message||'Falha na consulta.';}
      finally{if(token===orderToken){orderBusy=false;redrawOrder();}}
    }
    contract.addEventListener('input',()=>{if(!getContext().creationBlocked&&!getContext().creating){ownCreate=false;createdContract='';showCreation('');}refresh();});
    search.addEventListener('input',refresh);tech.addEventListener('change',refresh);service.addEventListener('change',refresh);
    serial.addEventListener('input',()=>{++lookupToken;busy=false;clearLookup();refresh();});
    lookupForm.addEventListener('submit',async event=>{
      event.preventDefault();if(!current()||busy)return;
      const value=serial.value.trim();if(!value)return;
      const token=++lookupToken;busy=true;clearLookup();status.textContent='Consultando Atlas…';refresh();
      try{
        const data=await request('/api/disconnection/serial-lookup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mode:'contract_only',serial:value}),timeoutMs:120000});
        if(token!==lookupToken||!current())return;
        confirmed=confirmedContract(data);if(!confirmed)throw new Error('Atlas não confirmou um contrato único.');
        confirmedSerial=String(data.serial||'');
        answer.textContent='Contrato '+confirmed+' · '+confirmedSerial+(data.type?' · '+data.type:'');
        status.textContent='Vínculo retornado pelo Atlas'+(data.state?' · '+data.state:'')+(data.date?' · '+data.date:'')+'. Confira a movimentação antes de usar.';
      }catch(error){if(token===lookupToken&&current())status.textContent=error.message||'Consulta não confirmada.';}
      finally{if(token===lookupToken){busy=false;refresh();}}
    });
    use.addEventListener('click',()=>{if(current()&&confirmed&&!use.disabled){contract.value=confirmed;contract.focus();}});
    close.addEventListener('click',()=>{if(current()&&confirmed&&!close.disabled){orderContract.value=confirmed;orderSerials.value=confirmedSerial;void findOrders();}});
    orderContract.addEventListener('input',()=>{orderBusy=false;orderSerials.value='';clearOrders();redrawOrder();});
    orderForm.addEventListener('submit',event=>{event.preventDefault();void findOrders();});
    async function loadSelectedInstaller(){
      const order=selected();if(!order||!current()||order.technician)return;
      const token=++installerToken,context=getContext(),id=String(order.id_os);
      try{
        const installer=await request(scoped('/api/orders/'+encodeURIComponent(id)+'/installer',context.profile),{timeoutMs:25000});
        if(token!==installerToken||!current()||String(selected()?.id_os)!==id||!installer.installer_name||!installer.installer_id)return;
        order.technician=String(installer.installer_name);order.installer_id=installer.installer_id;redrawOrder();
      }catch{/* The final review always verifies the installer; never guess. */}
    }
    orderSelect.addEventListener('change',()=>{++installerToken;redrawOrder();void loadSelectedInstaller();});
    orderCode.addEventListener('change',redrawOrder);
    orderReview.addEventListener('click',async()=>{
      const o=selected(),c=getContext();if(!current()||orderReview.disabled||!o)return;
      const token=++orderToken;orderBusy=true;redrawOrder();
      try{
        const code=orderCode.value,serials=parseSerials(orderSerials.value,code);
        if(!serials.length&&!normalize(o.service).includes('STREAMING'))throw new Error('Informe os seriais antes de revisar.');
        orderStatus.textContent='Conferindo técnico e situação da baixa…';
        await prepareClose({order:o,code,serials,profile:c.profile,date:c.date,isCurrent:()=>token===orderToken&&current()});
        if(token===orderToken&&current())orderStatus.textContent='Revise a baixa na janela de confirmação. Nenhum envio automático.';
      }catch(error){if(token===orderToken&&current())orderStatus.textContent=error.message||'Baixa não preparada.';}
      finally{if(token===orderToken){orderBusy=false;redrawOrder();}}
    });
    form.addEventListener('submit',event=>{
      event.preventDefault();if(!current()||submit.disabled)return;
      try{const draft=validateDraft({contract:contract.value,installer:tech.value,service:service.value,code:code.value},getContext());const prior=getContext().creationResult;prepareCreate(draft);createResult=prior;ownCreate=true;ownDraft=draft;autoVerified=null;createdContract='';showCreation('');}
      catch(error){showCreation(error.message,'neutral');}
    });
    document.addEventListener('dominium:auth-cleared',()=>{reset();openedKey='';});
    return {sync,refresh};
  }
  const api={orderPath,matchCreatedOrder,serviceOptions,validateDraft,confirmedContract,selectOrders,canCloseOrder,closeCodesFor,parseSerials,mount};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else global.DominiumDescManualDesk=api;
})(typeof window!=='undefined'?window:globalThis);
