(function(global){
  'use strict';
  const normalize=value=>String(value??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim().toUpperCase().replace(/\s+/g,' ');
  const categories=[
    ['retirada','Retirada fora TOA',['RETIRADA FORA TOA']],
    ['correcao','Correção de estoque',['CORRECAO ESTOQUE','CORRECAO DE ESTOQUE']],
    ['streaming','Base entrega streaming',['BASE ENTREGA STREAMING']],
    ['troca','Troca de equipamento',['TROCA DE EQUIPAMENTO','TROCA EQUIPAMENTO']],
    ['chip','Envio de chip via técnico',['ENVIO DE CHIP VIA TECNICO']],
  ];
  const validContract=value=>/^\d{7,9}$/.test(String(value||'').trim());
  const scoped=(path,profile)=>path+(path.includes('?')?'&':'?')+'profile='+encodeURIComponent(profile);
  function serviceOptions(services=[]){
    return categories.map(([key,label,aliases])=>({key,label,service:services.find(s=>aliases.includes(normalize(s)))||''}));
  }
  function disconnectionTechnicians(technicians,term=''){
    const query=normalize(term);
    return technicians.filter(t=>/\bDESC\b/.test(normalize(t.technician_name))&&normalize(t.technician_name+' '+t.installer_id).includes(query));
  }
  function validateDraft(input,context){
    const contract=String(input.contract||'').trim(),installer=String(input.installer||''),service=String(input.service||''),code=String(input.code||'');
    if(!context.nativeEnabled)throw new Error('Criação manual não homologada nesta praça.');
    if(!/^\d{7}$/.test(contract))throw new Error('O cadastro nativo desta praça ainda exige contrato de 7 dígitos; não truncar.');
    if(!disconnectionTechnicians(context.technicians).some(t=>String(t.installer_id)===installer))throw new Error('Selecione um técnico DESC cadastrado nesta praça.');
    if(!service||!serviceOptions(context.services).some(item=>item.service===service))throw new Error('Serviço ainda não habilitado nesta praça.');
    if(!creationCodesFor({service},context.codes).includes(code))throw new Error('Código de baixa não homologado nesta praça.');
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
  function selectOrders(payload,contract,date){
    if(payload?.source!=='imperium_v16'||payload?.scoped_contract!==contract||payload?.stale!==false||payload?.date!==date||!Array.isArray(payload?.orders))throw new Error('A consulta oficial do contrato não foi confirmada. Atualize antes de baixar.');
    return payload.orders.filter(o=>String(o.contract)===contract&&normalize(o.status)==='EM CAMPO');
  }
  function creationPrefillContract(payload,contract,date,context,targetUnchanged){
    // Only a confirmed empty official response can hand the contract to native creation.
    const rows=selectOrders(payload,contract,date);
    if(rows.length||payload.orders.length||!validContract(contract)||!targetUnchanged||
      !context.canCreate||!context.nativeEnabled||context.creating||context.creationBlocked)return '';
    return contract;
  }
  function canCloseOrder(order){
    if(!order||normalize(order.status)!=='EM CAMPO'||order.read_only||order.operation_blockers?.length||!order.approved_state_hash||!/^\d+$/.test(String(order.id_os)))return false;
    return order.operation_source==='imperium_cache'?Boolean(order.manual_scope?.state_hash):
      order.operation_source==='toa_import'&&Boolean(order.operation_identity?.activity_id&&order.import_scope?.source_hash);
  }
  // Refreshes change the cache generation, not the approved service identity.
  // The fresh scope/hash must still be sent intact for server-side validation.
  function sameCloseOrder(previous,current,profile,date){
    if(!canCloseOrder(previous)||!canCloseOrder(current)||previous.operation_source!==current.operation_source)return false;
    const fields=['id_os','num_os','contract','id_service','service','status'];
    if(!fields.every(k=>String(previous[k])===String(current[k])))return false;
    if(previous.operation_source!=='imperium_cache')return previous.approved_state_hash===current.approved_state_hash;
    const valid=o=>{
      const s=o.manual_scope;
      return s.source==='imperium_cache_v1'&&Boolean(s.project_id&&s.city_scope)&&s.profile_key===profile&&s.cache_date===date&&
        s.state_hash===o.approved_state_hash&&Number.isSafeInteger(s.cache_generation)&&s.cache_generation>0&&
        fields.every(k=>s[k]!==undefined&&String(s[k])===String(o[k]));
    };
    if(!valid(previous)||!valid(current))return false;
    const a=previous.manual_scope,b=current.manual_scope;
    return ['project_id','source','profile_key','city_scope','cache_date',...fields].every(k=>String(a[k])===String(b[k]))&&b.cache_generation>=a.cache_generation;
  }
  function closeCodesFor(order,codes){
    if(!order)return [];
    // Manual lookup and code selection are independent of the service description.
    return codes.filter(c=>['430','409','706','512'].includes(c));
  }
  function suggestedCloseCode(order,codes){
    const service=normalize(order?.service);
    const suggested=/^(SUBSTITUICAO|TROCA) (?:DE )?CONTROLE\b/.test(service)?'512':
      service.includes('CHIP')?'706':
      /^(BASE ENTREGA|TROCA (?:DE )?EQUIPAMENTO)\b/.test(service)?'409':
      /^(RETIRADA|RETIRAR)\b/.test(service)||(/^(DESC(?:ONEXAO)?\b)/.test(service)&&service.includes('RETIRADA')&&!service.includes('SEM RETIRADA'))?'430':'';
    return codes.includes(suggested)?suggested:'';
  }
  function creationCodesFor(order,codes){
    // Keep the existing restricted native-creation catalog separate from closing a real order.
    const service=normalize(order?.service);
    if(service.includes('CHIP'))return codes.filter(c=>c==='706');
    if(service.includes('STREAMING')||service.includes('TROCA'))return codes.filter(c=>c==='409');
    return codes.filter(c=>c==='430'||c==='409');
  }
  function closeCodeLabel(order,code){
    const service=normalize(order?.service);
    return code==='512'?'512 · Substituição de controle':code==='430'?'430 · Retirada':code==='706'?'706 · Envio de chip':service.includes('TROCA')?'409 · Troca de equipamento':service.includes('STREAMING')?'409 · Entrega de streaming':'409 · Conclusão';
  }
  function parseSerials(value,code,kind='removed'){
    const items=String(value||'').trim().split(/[\s,;]+/).filter(Boolean).map(x=>x.toUpperCase());
    if(items.some(x=>!((code==='706'||kind==='installed')?/^[A-Z0-9]{4,25}$/:/^[A-Z0-9]{8,25}$/).test(x)))throw new Error('Confira os seriais: use letras e números, um por linha.');
    if(new Set(items).size!==items.length)throw new Error('Serial duplicado: retire a repetição.');
    if(items.length>300||(code==='706'&&items.length!==1))throw new Error('Quantidade de seriais inválida para o código.');
    return items;
  }
  function movementPermissions(order,code){
    const service=normalize(order?.service);
    if(!closeCodesFor(order,[code]).length)return {installed:false,removed:false};
    if(code==='430')return {installed:false,removed:true};
    if(code==='706'||(code==='409'&&service.includes('BASE ENTREGA')))return {installed:true,removed:false};
    return {installed:code==='409',removed:code==='409'};
  }
  function directEquipment(order,code,installedSerials,removedSerials,installedTypes,removedTypes){
    const permissions=movementPermissions(order,code),service=normalize(order?.service);
    if(!closeCodesFor(order,[code]).length)throw new Error('Código incompatível com o serviço.');
    if(code==='512'){
      if(installedSerials.length||removedSerials.length||installedTypes.length||removedTypes.length)throw new Error('O código 512 não movimenta equipamentos.');
      return {movement:'none',installed_equipment:[],removed_equipment:[],materials:[]};
    }
    if(!permissions.installed&&!permissions.removed)throw new Error('Código incompatível com o serviço.');
    if((!permissions.installed&&installedSerials.length)||(!permissions.removed&&removedSerials.length))throw new Error('Movimentação incompatível com o código de baixa.');
    const installed=permissions.installed?parseSerials(installedSerials.join(' '),code,'installed'):[];
    const removed=permissions.removed?parseSerials(removedSerials.join(' '),code,'removed'):[];
    if(new Set([...installed,...removed]).size!==installed.length+removed.length)throw new Error('O mesmo serial não pode entrar e sair na mesma O.S.');
    if(code==='430'&&!removed.length)throw new Error('Informe os seriais retirados.');
    if(code==='706'&&installed.length!==1)throw new Error('Informe o serial do chip instalado.');
    if(code==='409'&&service.includes('TROCA')&&(!installed.length||!removed.length))throw new Error('Informe os equipamentos instalados e removidos da troca.');
    if(!installed.length&&!removed.length&&!(code==='409'&&service.includes('STREAMING')))throw new Error('Informe os seriais da movimentação.');
    function equipment(serials,types,allowed){
      if(!Array.isArray(types)||types.length!==serials.length)throw new Error('Confira os tipos de equipamento.');
      return serials.map((serial,i)=>{
        if(!allowed.includes(types[i]))throw new Error('Tipo de equipamento inválido.');
        return {serial,type:types[i]};
      });
    }
    return {movement:installed.length&&removed.length?'swap':installed.length?'install':removed.length?'remove':'none',
      installed_equipment:equipment(installed,installedTypes,code==='706'?['chip']:['auto','decoder','emta','smart','chip']),
      removed_equipment:equipment(removed,removedTypes,['decoder','emta','smart']),materials:[]};
  }
  function mount({request,getContext,loadTechnicians,prepareCreate,prepareClose,verifyCreation}){
    const byId=id=>document.getElementById(id),workspace=byId('descManualDeskWorkspace');
    if(!workspace)return;
    const form=byId('descDeskCreateForm'),lookupForm=byId('descDeskLookupForm'),orderForm=byId('descDeskOrderForm');
    const tech=byId('descDeskTechnician'),service=byId('descDeskService'),code=byId('descDeskCode'),contract=byId('descDeskContract');
    const search=byId('descDeskTechnicianSearch'),serial=byId('descDeskSerial'),answer=byId('descDeskResult'),status=byId('descDeskLookupStatus'),use=byId('descDeskUseContract'),close=byId('descDeskOpenClose'),submit=byId('descDeskReview'),lookupButton=byId('descDeskLookup');
    const orderContract=byId('descDeskOrderContract'),orderSelect=byId('descDeskOrders'),orderStatus=byId('descDeskOrderStatus'),orderCode=byId('descDeskOrderCode'),orderSerials=byId('descDeskOrderSerials'),orderReview=byId('descDeskOrderReview'),orderSearch=byId('descDeskOrderSearch'),orderDetail=byId('descDeskOrderDetail');
    let epoch=0,lookupToken=0,orderToken=0,confirmed='',busy=false,orderBusy=false,openedKey='',rows=[],createResult=null,ownCreate=false,confirmedSerial='';
    const orderInstalled=byId('descDeskInstalledSerials'),installedRows=byId('descDeskInstalledTypes'),removedRows=byId('descDeskEquipmentTypes'),typeChoices=new Map();
    const attempted=new Set();
    const attemptKey=(o,c=getContext())=>c.profile+'|'+c.date+'|'+String(o?.id_os);
    const typeStamps={installed:'',removed:''};
    let codeOrderId='';
    function renderEquipmentTypes(o,locked){
      const permissions=movementPermissions(o,orderCode.value);
      for(const [kind,input,container] of [['installed',orderInstalled,installedRows],['removed',orderSerials,removedRows]]){
        const enabled=permissions[kind],chip=orderCode.value==='706';
        input.disabled=locked||!enabled;
        input.closest('.desc-desk-inventory').dataset.enabled=String(enabled);
        let serials=[];
        try{if(enabled)serials=parseSerials(input.value,orderCode.value,kind);}catch{}
        const stamp=JSON.stringify([enabled,chip,serials]);
        if(stamp!==typeStamps[kind]){
          typeStamps[kind]=stamp;container.replaceChildren();
          for(const serial of serials){
            const label=document.createElement('label'),name=document.createElement('span'),select=document.createElement('select');
            label.className='desc-desk-equipment-type';name.textContent=serial;name.title=serial;
            select.setAttribute('aria-label','Tipo do equipamento '+(kind==='installed'?'instalado ':'removido ')+serial);
            const options=chip?[['chip','Chip']]:kind==='installed'?[['auto','Automático'],['emta','EMTA'],['decoder','Decoder'],['smart','Smart'],['chip','Chip']]:[['emta','EMTA'],['decoder','Decoder'],['smart','Smart']];
            select.replaceChildren(...options.map(([value,text])=>new Option(text,value)));
            const mapKey=kind+'|'+(chip?'chip':'normal')+'|'+serial;
            select.value=typeChoices.get(mapKey)||(chip?'chip':/[A-Z]/.test(serial)?'emta':'decoder');
            typeChoices.set(mapKey,select.value);
            select.addEventListener('change',()=>typeChoices.set(mapKey,select.value));
            label.append(name,select);container.append(label);
          }
        }
        container.hidden=!container.childElementCount;
        for(const select of container.querySelectorAll('select'))select.disabled=locked||!enabled;
      }
      return permissions;
    }
    function clearEquipment(){orderInstalled.value='';orderSerials.value='';clearEquipmentTypes();}
    function clearEquipmentTypes(){typeChoices.clear();typeStamps.installed='';typeStamps.removed='';for(const el of [installedRows,removedRows]){el.replaceChildren();el.hidden=true;}}
    const feedback=byId('descDeskCreateFeedback'),createMessage=byId('descDeskCreateResult'),verifyButton=byId('descDeskVerifyCreate'),createdClose=byId('descDeskCreatedClose');
    let techStamp='',serviceStamp='',codeStamp='',verifyBusy=false,autoVerified=null,createdContract='',createdId='',ownDraft=null,installerToken=0,creationContractToken=0;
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
      if(!current()||!createdContract||createdClose.hidden||orderBusy||getContext().running)return;
      if(orderContract.value!==createdContract)clearEquipment();
      orderContract.value=createdContract;void findOrders(createdId);orderContract.focus();
    });
    const key=c=>c.active&&c.canOperate&&!c.allCities&&!c.switching?c.profile+'|'+c.date:'';
    function current(){return Boolean(openedKey&&key(getContext())===openedKey);}
    function clearLookup(){confirmed='';confirmedSerial='';answer.textContent='';status.textContent='';use.disabled=true;close.disabled=true;}
    function setOrderStatus(message,tone=''){orderStatus.textContent=message;orderStatus.dataset.state=tone;}
    function clearOrders(){setOrderStatus('');++orderToken;++installerToken;rows=[];codeOrderId='';orderCode.replaceChildren();orderSelect.replaceChildren(new Option('Selecione uma O.S.',''));orderDetail.textContent='';orderStatus.textContent='';orderReview.disabled=true;clearEquipmentTypes();}
    function selected(){return rows.find(o=>String(o.id_os)===orderSelect.value);}
    function redrawOrder(){
      const c=getContext(),o=selected(),codes=closeCodesFor(o,c.codes),id=o?String(o.id_os):'',sameOrder=id&&id===codeOrderId,prior=sameOrder?orderCode.value:'';
      codeOrderId=id;
      orderCode.replaceChildren(new Option('Selecione o código de baixa',''),...codes.map(x=>new Option(closeCodeLabel(o,x),x)));
      orderCode.value=sameOrder?(codes.includes(prior)?prior:''):suggestedCloseCode(o,codes);
      orderDetail.textContent=o?['O.S. '+o.num_os,o.service,'Técnico: '+(o.technician||'a confirmar na revisão'),o.city].filter(Boolean).join('\n'):'';
      byId('descDeskInstalledLabel').textContent=orderCode.value==='706'?'Serial do chip instalado':'Entrada · equipamentos instalados';
      const locked=orderBusy||c.running||!current()||!c.canClose;
      renderEquipmentTypes(o,locked);
      orderReview.textContent=orderBusy?'Conferindo…':'Baixar O.S.';
      orderReview.disabled=locked||!c.officialClose||!canCloseOrder(o)||!orderCode.value||attempted.has(attemptKey(o,c));
      orderSearch.disabled=locked;
      orderContract.disabled=locked;
      orderSelect.disabled=locked||!rows.length;
      orderCode.disabled=locked||!o;
      close.disabled=!confirmed||locked;
    }
    function refresh(){
      const c=getContext(),enabled=current()&&c.canCreate&&c.nativeEnabled&&!c.creating&&!c.creationBlocked;
      const previous=tech.value,priorService=service.value,priorCode=code.value;
      const available=disconnectionTechnicians(c.technicians,search.value);
      const nextTech=JSON.stringify(available.map(t=>[t.installer_id,t.technician_name]));
      if(nextTech!==techStamp){techStamp=nextTech;tech.replaceChildren(new Option('Selecione um técnico',''),...available.map(t=>new Option(t.technician_name+' · '+t.installer_id,String(t.installer_id))));if([...tech.options].some(o=>o.value===previous))tech.value=previous;}
      const options=serviceOptions(c.services),nextServices=JSON.stringify(options);
      if(nextServices!==serviceStamp){serviceStamp=nextServices;service.replaceChildren(...options.map(s=>{const o=new Option(s.label+(s.service?'':' · indisponível'),s.service||'');o.disabled=!s.service;return o;}));service.value=priorService&&[...service.options].some(o=>o.value===priorService)?priorService:[...service.options].find(o=>!o.disabled)?.value||'';}
      const codes=creationCodesFor({service:service.value},c.codes),nextCodes=codes.join(',');
      if(nextCodes!==codeStamp){codeStamp=nextCodes;code.replaceChildren(...codes.map(x=>new Option(x,x)));code.value=codes.includes(priorCode)?priorCode:codes[0]||'';}
      const suggested=/STREAMING|TROCA/.test(normalize(service.value)) ? '409' : '430';
      if(codes.includes(suggested))code.value=suggested;
      byId('descDeskCreateStatus').textContent=c.creating?'Cadastro enviado · aguardando confirmação do Imperium.':c.creationBlocked?'Cadastro anterior não confirmado. Verifique a O.S.; não reenvie.':!current()||!c.canCreate||!c.nativeEnabled?'Criação não disponível nesta praça/perfil.':!c.technicians.length?'Carregando técnicos…':'Data de hoje · demais campos preenchidos pelo cadastro.';
      submit.textContent=c.creating?'Aguardando confirmação…':'Revisar criação';
      for(const el of [search,tech,service,code,contract])el.disabled=!enabled;
      submit.disabled=!enabled||!service.value||!tech.value||!codes.length;
      lookupButton.disabled=busy||!current();serial.disabled=busy||!current();
      use.disabled=!confirmed||!enabled||!/^\d{7}$/.test(confirmed);close.disabled=!confirmed||!current()||!c.canClose||orderBusy||c.running;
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
      ++epoch;++lookupToken;busy=false;orderBusy=false;ownCreate=false;createResult=null;ownDraft=null;autoVerified=null;verifyBusy=false;createdContract='';createdId='';++installerToken;form.reset();lookupForm.reset();orderForm.reset();clearEquipment();clearLookup();clearOrders();techStamp='';serviceStamp='';codeStamp='';showCreation('');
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
      if(!current()||orderBusy||getContext().running||!getContext().canClose)return;
      const value=orderContract.value.trim();clearOrders();
      if(!validContract(value)){orderStatus.textContent='Informe um contrato de 7 a 9 dígitos.';return;}
      const c=getContext(),token=++orderToken,previousContract=contract.value,previousCreationToken=creationContractToken;orderBusy=true;redrawOrder();orderStatus.textContent='Consultando o Imperium…';
      try{
        const data=await request(scoped(orderPath(c.date,value),c.profile),{timeoutMs:35000});
        if(token!==orderToken||!current())return;
        rows=selectOrders(data,value,c.date);
        // A fresh lookup is required after an inconclusive attempt; the server history guard still applies.
        for(const row of rows)attempted.delete(attemptKey(row,c));
        orderSelect.replaceChildren(new Option('Selecione uma O.S.',''),...rows.map(o=>new Option(o.num_os+' · '+o.service+(canCloseOrder(o)?'':' · bloqueada'),String(o.id_os))));
        if(preferredId&&rows.some(o=>String(o.id_os)===preferredId))orderSelect.value=preferredId;else if(rows.length===1)orderSelect.value=String(rows[0].id_os);
        if(orderSelect.value)void loadSelectedInstaller();
        orderStatus.textContent=rows.length?rows.length+' O.S. em campo. Escolha apenas uma.':'Nenhuma O.S. em campo para este contrato hoje.';
        if(!rows.length){
          const prefill=creationPrefillContract(data,value,c.date,getContext(),!contract.disabled&&contract.value===previousContract&&creationContractToken===previousCreationToken);
          if(prefill){
            contract.value=prefill;
            contract.dispatchEvent(new Event('input',{bubbles:true}));
            orderStatus.textContent='Nenhuma O.S. em campo. Contrato preenchido na criação manual.';
            if(!search.disabled&&(document.activeElement===document.body||orderForm.contains(document.activeElement)))search.focus();
          }
        }
      }catch(error){if(token===orderToken&&current())orderStatus.textContent=error.message||'Falha na consulta.';}
      finally{if(token===orderToken){orderBusy=false;redrawOrder();}}
    }
    contract.addEventListener('input',()=>{++creationContractToken;if(!getContext().creationBlocked&&!getContext().creating){ownCreate=false;createdContract='';showCreation('');}refresh();});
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
    close.addEventListener('click',()=>{if(current()&&confirmed&&!close.disabled&&!orderBusy&&!getContext().running){orderContract.value=confirmed;clearEquipment();orderSerials.value=confirmedSerial;void findOrders();}});
    orderContract.addEventListener('input',()=>{if(orderBusy||getContext().running)return;clearEquipment();clearOrders();redrawOrder();});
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
    orderSerials.addEventListener('input',redrawOrder);
    orderInstalled.addEventListener('input',redrawOrder);
    orderReview.addEventListener('click',async()=>{
      const o=selected(),c=getContext();if(!current()||orderReview.disabled||!o)return;
      const token=++orderToken;orderBusy=true;redrawOrder();
      try{
        const code=orderCode.value,permissions=movementPermissions(o,code),chip=code==='706';
        const installedSerials=permissions.installed?parseSerials(orderInstalled.value,code,'installed'):[];
        const removedSerials=permissions.removed?parseSerials(orderSerials.value,code,'removed'):[];
        const types=(kind,serials)=>serials.map(serial=>typeChoices.get(kind+'|'+(chip?'chip':'normal')+'|'+serial));
        const installedTypes=types('installed',installedSerials),removedTypes=types('removed',removedSerials);
        directEquipment(o,code,installedSerials,removedSerials,installedTypes,removedTypes);
        setOrderStatus('Conferindo técnico e situação da baixa…','working');
        const result=await prepareClose({order:o,code,installedSerials,removedSerials,installedTypes,removedTypes,profile:c.profile,date:c.date,isCurrent:()=>token===orderToken&&current(),
          onSend:()=>{attempted.add(attemptKey(o,c));if(token===orderToken&&current())setOrderStatus('Enviando baixa — aguardando confirmação do Imperium…','working');}});
        if(token!==orderToken||!current())return;
        if(result?.direct){
          if(result.successful===1){
            rows=rows.filter(row=>String(row.id_os)!==String(o.id_os));
            orderSelect.querySelector('option[value="'+String(o.id_os)+'"]')?.remove();
            orderSelect.value='';clearEquipment();
            setOrderStatus('O.S. '+o.num_os+' baixada e confirmada no Imperium.','success');
          }else setOrderStatus(result.pending?(result.pendingMessage||'Aguardando confirmação do Imperium.')+' Não reenvie.':(result.lastError||'Baixa não confirmada.')+' Confira o relatório antes de tentar novamente.',result.pending?'working':'error');
        }else setOrderStatus('Não foi possível confirmar o resultado. Confira o relatório.','error');
      }catch(error){if(token===orderToken&&current())setOrderStatus(error.message||'Baixa não preparada.','error');}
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
  const api={orderPath,matchCreatedOrder,serviceOptions,disconnectionTechnicians,validateDraft,confirmedContract,selectOrders,creationPrefillContract,canCloseOrder,sameCloseOrder,closeCodesFor,suggestedCloseCode,closeCodeLabel,parseSerials,movementPermissions,directEquipment,mount};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else global.DominiumDescManualDesk=api;
})(typeof window!=='undefined'?window:globalThis);
