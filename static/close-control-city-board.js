/* DOMINIUM Controle de baixas — painel por cidade.
 * Consome SOMENTE o resultado do motor de decisões do Controle de baixas.
 * Não usa dados de Backlog Claro e não executa rede, consulta ou POST.
 */
(function(root,factory){
  const api=factory();
  if(typeof module==="object"&&module.exports) module.exports=api;
  if(root) root.DominiumCloseCityBoard=api;
})(typeof window!=="undefined"?window:null,function(){
  "use strict";
  const CITIES=Object.freeze(["natal","fortaleza","recife","mossoro"]);
  const LABELS=Object.freeze({
    natal:"NATAL / PARNAMIRIM",fortaleza:"FORTALEZA",
    recife:"RECIFE",mossoro:"MOSSORÓ",
  });
  const norm=value=>String(value??"").normalize("NFD").replace(/[\u0300-\u036f]/g,"")
    .trim().toLowerCase().replace(/[\s/-]+/g,"_");
  const cityOf=value=>{
    const s=norm(value);
    if(["natal","parnamirim","ntl","pwm","natal_parnamirim"].includes(s))return "natal";
    if(["fortaleza","ftz"].includes(s))return "fortaleza";
    if(["recife","jcr","jaboatao","recife_jcr"].includes(s))return "recife";
    if(["mossoro","mro"].includes(s))return "mossoro";
    return null;
  };
  function classification(item){
    const d=item.decision||{},order=item.order||{};
    // Estado visual da fila: somente muda por evento de execução validado.
    // Não confundir pendente/em rota no TOA com execução ativa da automação.
    if(order.reportFailure===true)return {key:"review",label:"Erro na baixa · não reenviar"};
    if(order.workerIssue===true)return {key:"review",label:"Tratativa da automação"};
    if(order.reportState==="pending" || order.reportState==="sending")
      return {key:"in_progress",label:"Aguardando confirmação da API"};
    if(d.key==="confirmed" && (order.confirmationState==="confirmed"
      || order.imperiumAlreadyClosed===true))
      return {key:"confirmed",label:"Baixada no Imperium"};
    if(d.key==="confirmed") return {key:"review",label:"Conferir confirmação Imperium"};
    // The stored watch is observational. A final TOA state is never a
    // confirmed Imperium close without a matching receipt.
    if(order.watchStatus&&!order.reportState){
      const v=order.watchStatus;
      if(v==="desatrelada")return {key:"review",label:"Desatrelada do TOA"};
      if(v==="conferir")return {key:"review",label:"Conferir"};
      if(v==="finalizada")return {key:"review",label:"Conferir registro da baixa"};
      if(v==="aguardando_baixa")return {key:"unverified",label:"TOA concluído · aguardar baixa"};
      if(v==="em_execucao")return {key:"in_progress",label:"Em execução"};
      if(v==="aguardando_inicio")return {key:"in_progress",label:"Aguardando início"};
    }
    if (order.processingState === "error")
      return {key:"review",label:"Falha na tratativa"};
    if (order.processingState === "processing" && !d.review)
      return {key:"active",label:"Em tratamento agora"};
    if(order.liveSnapshot===true&&!order.reportState&&!order.manualReview){
      const status=norm(order.toaStatus);
      if(d.key==="future_window")return {key:"window",label:"Aguardar janela"};
      if(["concluido","concluida","complete","completed"].includes(status))return {key:"unverified",label:"Concluída no TOA · validar"};
      if(["pendente","pending","em_rota","in_route","iniciado","iniciada","started"].includes(status))
        return {key:"in_progress",label:({pendente:"Pendente",pending:"Pendente",em_rota:"Em rota",in_route:"Em rota",iniciado:"Iniciada",iniciada:"Iniciada",started:"Iniciada"})[status]};
    }
    if(d.review)return {key:"review",label:"Tratativa humana"};
    if(d.ready)return {key:"ready",label:"Aguardando baixa"};
    if(d.key==="future_window")return {key:"window",label:"Aguardar janela"};
    if(d.key==="cooldown" || d.key==="due"){
      const status=norm(order.toaStatus);
      if(["pendente","pending"].includes(status))return {key:"in_progress",label:"Pendente"};
      if(["em_rota","in_route","emrota"].includes(status))return {key:"in_progress",label:"Em rota"};
      if(["iniciada","iniciado","started","in_progress"].includes(status))
        return {key:"in_progress",label:"Iniciada"};
      return {key:"unverified",label:"Consulta elegível · sem confirmação"};
    }
    return {key:"unverified",label:"Dados pendentes de validação"};
  }
  function build(rows){
    const cities=Object.fromEntries(CITIES.map(id=>[id,{
      key:id,label:LABELS[id],items:[],
      counts:{active:0,confirmed:0,ready:0,in_progress:0,window:0,review:0,unverified:0},
    }]));
    const grouped=new Map(); let unknown=0,duplicates=0;
    for(const entry of Array.isArray(rows)?rows:[]){
      const order=entry?.order||{},city=cityOf(order.city);
      if(!city){unknown++;continue;}
      const id=[city,String(order.os||"").trim(),String(order.contract||"").trim()].join("|");
      const item={order,decision:entry.decision||{},classification:classification(entry)};
      if(!order.os || !order.contract){
        item.classification={key:"review",label:"Identificação incompleta"};
        cities[city].items.push(item);
        continue;
      }
      if(grouped.has(id)){
        duplicates++;
        const prior=grouped.get(id);
        if(prior.classification.key!==item.classification.key ||
          String(prior.decision.key)!==String(item.decision.key)){
          prior.classification={key:"review",label:"O.S. duplicada divergente"};
        }
        continue;
      }
      grouped.set(id,item);
      cities[city].items.push(item);
    }
    // Ativa no topo; falhas mais recentes logo abaixo; concluídas no rodapé.
    const priority={active:0,review:1,ready:2,in_progress:3,unverified:4,window:5,confirmed:6};
    for(const city of Object.values(cities)){
      city.items.sort((a,b)=>Number(b.order.reportFailure===true)-Number(a.order.reportFailure===true)
        ||Number(b.order.workerIssue===true)-Number(a.order.workerIssue===true)
        ||priority[a.classification.key]-priority[b.classification.key]
        || (a.classification.key==="review" ?
            (Number(b.order.queueSequence)||0)-(Number(a.order.queueSequence)||0) : 0)
        || (a.classification.key==="confirmed" ?
            (Number(b.order.queueSequence)||0)-(Number(a.order.queueSequence)||0) : 0)
        || (Number(a.order.queueSequence)||0)-(Number(b.order.queueSequence)||0)
        || String(a.order.os||"").localeCompare(String(b.order.os||""),"pt-BR",{numeric:true}));
      for(const item of city.items)city.counts[item.classification.key]++;
    }
    const totals=Object.values(cities).reduce((acc,city)=>{
      for(const [key,value] of Object.entries(city.counts)) acc[key]+=value;
      acc.os+=city.items.length;
      return acc;
    },{os:0,active:0,confirmed:0,ready:0,in_progress:0,window:0,review:0,unverified:0});
    return {cities,totals,unknown,duplicates};
  }
  // Read-only projection of actual field orders and recorded close receipts.
  // A successful HTTP response or callback is not itself confirmation.
  function liveOrders(city, fieldOrders, reportRecords, automation=null, watch=[]) {
    if(!CITIES.includes(city))return [];
    const rows=new Map();
    const keyOf=r=>[String(r.contract||""),String(r.num_os||r.os_number||"")].join("|");
    const valid=r=>/^\d{5,18}$/.test(String(r.contract||"")) && /^\d{5,18}$/.test(String(r.num_os||r.os_number||""));
    const windowOf=r=>{
      const hits=String(r.time_window||r.service_window||"").match(/\b(?:[01]\d|2[0-3]):[0-5]\d\b/g)||[];
      return [hits[0]||"",hits[1]||""];
    };
    for(const r of Array.isArray(fieldOrders)?fieldOrders:[]){
      if(!r||!valid(r)||cityOf(r.city||r.profile_key)!==city||norm(r.status)!=="em_campo")continue;
      const [windowStart,windowEnd]=windowOf(r),scope=r.import_scope||{},identity=r.operation_identity||{};
      const imported=r.operation_source==="toa_import" && scope.expected_profile_key===city &&
        /^[a-f0-9]{64}$/i.test(String(scope.source_hash||"")) &&
        identity.profile_key===city && String(identity.contract)===String(r.contract) &&
        /^\d+$/.test(String(identity.activity_id||"")) && !(r.operation_blockers||[]).length;
      rows.set(keyOf(r),{
        city,contract:String(r.contract),os:String(r.num_os||r.os_number),
        technician:String(r.technician||""),service:String(r.service||""),
        windowStart,windowEnd,toaStatus:String(r.toa_status||"nao_consultada"),
        imperiumStatus:String(r.status),imperiumOrderPresent:true,routeImported:imported,orderImported:imported,
        liveSnapshot:true,cachedField:r.cached_field===true,idOs:Number(r.id_os)||null,
        toaDetailConfirmed:false,codeConfirmed:false,materialsValidated:false,
        identityValidated:false,bucketValidated:false,imperiumAlreadyClosed:false,
        manualReview:Boolean((r.operation_blockers||[]).length),queueSequence:0
      });
    }
    // The persisted worker queues contain exact identities but are not
    // current Imperium field readback and grants no write authority.
    if(["natal","fortaleza","recife"].includes(city))for(const r of Array.isArray(watch)?watch:[]){
      if(!r||!valid({...r,num_os:r.os})||!["aguardando_inicio","em_execucao","aguardando_baixa","desatrelada","conferir","finalizada"].includes(r.status))continue;
      const key=keyOf({...r,num_os:r.os}),prior=rows.get(key)||{};
      const watchId=Number(r.id_os)||null;
      if(prior.idOs&&watchId&&prior.idOs!==watchId){
        rows.set(key,{...prior,watchStatus:"conferir",watchReason:"identidade_divergente_na_fila",manualReview:true});
        continue;
      }
      const [windowStart,windowEnd]=windowOf({time_window:r.window});
      rows.set(key,{...prior,city,contract:String(r.contract),os:String(r.os),idOs:watchId,
        technician:String(prior.technician||r.technician||""),
        service:String(r.service||prior.service||""),windowStart,windowEnd,
        watchStatus:r.status,watchKind:r.kind,watchReason:String(r.reason||""),
        watchNext:Number.isFinite(r.next)&&r.next>0?r.next*1000:null,
        toaStatus:({aguardando_inicio:"pending",em_execucao:"started",aguardando_baixa:"completed"})[r.status]||"nao_consultada",toaObservedAt:r.at,
        liveSnapshot:true,imperiumOrderPresent:false,
        manualReview:["desatrelada","conferir","finalizada"].includes(r.status),
        queueSequence:Date.parse(r.at||"")||0});
    }
    const newest=new Map(),stamp=r=>Date.parse(r.created_at||r.accepted_at||r.updated_at||"")||0;
    for(const r of Array.isArray(reportRecords)?reportRecords:[]){
      if(!r||!valid(r)||(r.city&&cityOf(r.city)!==city))continue;
      const key=keyOf(r),old=newest.get(key);
      if(!old||stamp(r)>stamp(old))newest.set(key,r);
    }
    for(const [key,r] of newest){
      const prior=rows.get(key)||{},state=String(r.state||"").toLowerCase();
      const callback=String(r.callback_status||"").toLowerCase();
      const mismatched=prior.idOs&&Number(r.id_os)&&prior.idOs!==Number(r.id_os);
      const confirmed=state==="confirmed"&&callback!=="error"&&callback!=="mixed"&&!mismatched&&(!prior.imperiumOrderPresent||prior.cachedField===true);
      const conflict=state==="confirmed"&&!confirmed&&callback!=="error";
      const failure=callback==="error"||callback==="mixed"||Boolean(mismatched)||(!["confirmed","pending","sending"].includes(state))||conflict;
      const message=String(conflict?"Relatório confirmado, mas O.S. ainda consta em campo nesta leitura. Conferir divergência.":r.callback_message||r.message||r.detail||"Retorno sem confirmação").slice(0,900);
      rows.set(key,{...prior,city,contract:String(r.contract),os:String(r.num_os||r.os_number),
        technician:String(prior.technician||r.technician||""),service:String(prior.service||r.service||""),
        windowStart:prior.windowStart||"",windowEnd:prior.windowEnd||"",
        toaStatus:prior.toaStatus||"nao_consultada",liveSnapshot:true,reportState:state,
        confirmationState:confirmed?"confirmed":failure?"uncertain":"sent",
        reportFailure:failure,manualReview:failure,
        processingState:failure?"error":"",imperiumAlreadyClosed:confirmed,
        watchStatus:confirmed?"":prior.watchStatus,
        code:String(r.close_code||""),failureMessage:failure?message:"",
        reportMessage:message,callbackStatus:callback,queueSequence:stamp(r)
      });
    }
    // Only the scoped server-side worker can supply these read-only diagnostics.
    if(automation?.profile===city && !automation.stale){
      for(const issue of Array.isArray(automation.issues)?automation.issues:[]){
        const key=String(issue.contract||"")+"|"+String(issue.os||"");
        const r=rows.get(key);
        if(!r||r.reportState||(!r.imperiumOrderPresent&&!r.watchStatus))continue;
        if(automation.running && String(automation.current_contract)===r.contract)continue;
        Object.assign(r,{workerIssue:true,manualReview:true,processingState:"error",
          technician:String(r.technician||issue.technician||""),
          workerMessage:String(issue.message||"Revisão necessária").slice(0,450),
          code:String(issue.code||r.code||"")});
      }
      if(automation.running && automation.enabled && /^\d{5,18}$/.test(String(automation.current_contract||""))){
        for(const row of rows.values()){
          if(row.contract===String(automation.current_contract)&&!row.reportState&&!row.workerIssue)
            row.processingState="processing";
        }
      }
    }
    return [...rows.values()];
  }
  return Object.freeze({CITIES,LABELS,cityOf,classification,build,liveOrders});
});