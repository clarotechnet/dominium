/* Controle de baixas — módulo visual read-only. Zero chamadas ao TOA e zero POST. */
(() => {
  "use strict";
  const root = document.getElementById("closeControlWorkspace");
  const engine = window.DominiumCloseControlEngine;
  if (!root || !engine) return;
  const get = id => root.querySelector("#" + id);
  const tableBody = get("ccRows"), counts = get("ccMetrics"), report = get("ccReport");
  const cityApi = window.DominiumCloseCityBoard, cityGrid = get("ccCityBoard");
  const filter = get("ccFilter"), search = get("ccSearch");
  const source = get("ccSource"), current = get("ccCurrentTime"), refresh = get("ccRefresh");
  const demoClock = new Date("2026-11-06T09:37:00-03:00");
  let demo=false, records=[], clock=new Date(), latest=null;
  let liveInfo={}, liveLoading=false, liveUpdated="", liveDay="", liveScope="";
  const scopeKey=()=>String(state.authUser?.id||"")+"|"+String(state.profile)+"|"+String(state.profileEpoch)+"|"+String(state.allCities);
  let queueSequence = 10;
  const queueCity = get("ccDemoQueueCity");
  const demoControls = get("ccQueueDemoActions");
  const stableKey = order => String(order.city || "") + "|" +
    String(order.contract || "") + "|" + String(order.os || "");
  function startDemo() {
    records = engine.demoOrders().map((item, index) => ({
      ...item,
      queueSequence: index + 1,
      processingState: index === 0 || index === 9 ? "processing" : "queued",
    }));
    queueSequence = 10;
  }
  const add = (tag, text, cls="") => {
    const el = document.createElement(tag);
    if (cls) el.className=cls;
    if (text != null) el.textContent=String(text);
    return el;
  };
  const selectText = (value, otherwise="—") => value == null || value === ""
    ? otherwise : String(value);
  const formatDate = value => {
    if (value == null) return "—";
    const d = new Date(value);
    return Number.isFinite(d.getTime()) ? d.toLocaleTimeString("pt-BR",{
      hour:"2-digit",minute:"2-digit"}) : "—";
  };
  const paintCard = (label,count,hint) => {
    const card=add("div",null,"cc-metric");
    card.append(add("span",label),add("strong",count),add("small",hint));
    return card;
  };
  const badgeClass = d => d.ready && !d.review?"cc-ready"
    : d.review?"cc-review"
    : d.key==="route_not_imported"||d.key==="order_not_imported"?"cc-blocked":"cc-wait";

  function rowsFromLoadedImperium() {
    const snapshot = window.DominiumCloseControlBridge?.getSnapshot?.();
    if (!snapshot || !Array.isArray(snapshot.orders)) return [];
    return snapshot.orders.map(order => ({
      ...order,
      // Valores explícitos para evitar converter estado Imperium em conclusão TOA.
      toaStatus:"nao_consultada", toaObservedAt:null,
      routeImported:null, orderImported:null, imperiumOrderPresent: true,
      identityValidated:false, bucketValidated:false,
      codeConfirmed:false, toaDetailConfirmed:false, materialsValidated:false,
      imperiumAlreadyClosed:null,
    }));
  }
  function publishNote(message) {
    report.textContent=message;
  }
  // FLIP: cartões se deslocam da posição anterior para a nova posição.
  // Somente apresentação: não reordena operações ou envia comandos.
  function animateReorderedCards(previous) {
    if (!previous.size ||
        window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    requestAnimationFrame(() => {
      for (const card of cityGrid.querySelectorAll(".cc-city-item[data-queue-id]")) {
        const old = previous.get(card.dataset.queueId);
        if (!old || !card.isConnected) continue;
        const next = card.getBoundingClientRect();
        const dx = old.left - next.left, dy = old.top - next.top;
        if (Math.abs(dx) < 1 && Math.abs(dy) < 1) continue;
        card.animate([
          { transform: "translate(" + dx + "px," + dy + "px)", opacity: .72 },
          { transform: "translate(0,0)", opacity: 1 },
        ], {duration: 460, easing:"cubic-bezier(.23,.9,.25,1)"});
      }
    });
  }
  function renderCityBoard(rows) {
    if(!cityGrid || !cityApi) return;
    const model = cityApi.build(rows);
    const previous = new Map(Array.from(cityGrid.querySelectorAll(".cc-city-item[data-queue-id]"),
      card => [card.dataset.queueId, card.getBoundingClientRect()]));
    cityGrid.replaceChildren();
    const statusTag = get("ccCitySource");
    statusTag.textContent = demo ? "DEMONSTRAÇÃO · DADOS FICTÍCIOS"
      : liveUpdated ? "IMPERIUM · DADOS REAIS" : "AGUARDANDO LEITURA REAL";
    for(const key of cityApi.CITIES) {
      const city = model.cities[key];
      const column = add("section", null, "cc-city");
      column.dataset.city = key;
      const heading = add("header",null,"cc-city-head");
      const info=liveInfo[key];
      heading.append(add("strong",city.label),add("span",demo||info?.available?city.items.length+" O.S.":"Sem dados"));
      if(!demo)heading.append(add("small",info?.label||"Aguardando leitura","cc-city-source"));
      column.append(heading);
      const counters = add("div",null,"cc-city-counts");
      const badges = [
        ["active","Em tratamento"],
        ["confirmed","Baixadas"],
        ["ready","Para baixa"],
        ["in_progress","Em acompanhamento"],
        ["review","Revisar"],
        ["window","Fora da janela"],
        ["unverified","A validar"],
      ];
      for(const [type,label] of (demo||info?.available?badges:[])) {
        if(city.counts[type] || type==="confirmed" || type==="review"){
          counters.append(add("span",city.counts[type]+" "+label,"cc-city-count "+type));
        }
      }
      column.append(counters);
      const list=add("div",null,"cc-city-rows");
      if(!city.items.length) {
        list.append(add("p",demo?"Nenhuma O.S. fictícia nesta cidade."
          :info?.available?"Nenhuma O.S. nesta leitura.":info?.label||"Aguardando leitura.","cc-city-empty"));
      }
      for(const {order,decision,classification} of city.items.slice(0,35)) {
        const item=add("article",null,"cc-city-item "+classification.key);
        item.dataset.queueId = stableKey(order);
        item.append(add("h4","Contrato "+(order.contract||"não informado")),
          add("span",classification.label,"cc-city-state"),
          add("p","O.S. "+(order.os||"—")+" · "+(order.technician||"Técnico não informado")),
          add("p","Janela "+(order.windowStart||"—")+"–"+(order.windowEnd||"—")),
          add("p",(order.code?"Código "+order.code+" · ":"")+decision.label+(decision.nextAt!=null
            ?" · próxima verificação "+formatDate(decision.nextAt):"")));
        list.append(item);
      }
      if(city.items.length>35)
        list.append(add("p","+"+(city.items.length-35)+" O.S. na tabela detalhada.","cc-city-empty"));
      column.append(list);cityGrid.append(column);
    }
    animateReorderedCards(previous);
    get("ccCitySummary").textContent =
      model.totals.os+" O.S. distintas com cidade identificada · "+
      model.totals.confirmed+" baixadas confirmadas · "+
      model.totals.ready+" aguardando baixa · "+
      model.totals.review+" para tratativa humana"+
      (model.unknown?" · "+model.unknown+" sem cidade identificada":"")+
      (model.duplicates?" · "+model.duplicates+" duplicações conciliadas":"")+
      (demo?" · simulação, sem consultas ou baixas.":" · leitura de relatórios; nenhuma baixa iniciada por esta tela.");
  }
  function draw() {
    const plan=engine.plan(records,clock);
    latest=plan;
    if (demoControls) demoControls.hidden = !demo;
    renderCityBoard(plan.rows);
    counts.replaceChildren(
      paintCard("O.S. listadas",plan.counts.total,demo?"Dados fictícios":"O.S. disponíveis na leitura"),
      paintCard("Baixas confirmadas",plan.rows.filter(x=>x.decision.key==="confirmed").length,"Confirmadas no Imperium"),
      paintCard("Aguardando API",plan.rows.filter(x=>x.order.reportState==="pending"&&!x.order.reportFailure).length,"Sem reenvio automático"),
      paintCard("Erros de baixa",plan.rows.filter(x=>x.order.reportFailure===true).length,"Prioridade na fila"),
      paintCard("Tratativas do executor",plan.rows.filter(x=>x.order.workerIssue===true).length,"Validações bloqueadas"),
      paintCard("Tratar / revisar",plan.counts.review,"Falhas ou dados insuficientes"),
    );
    current.textContent=demo
      ?"Demonstração · 06/11/2026 às 09:37"
      :liveUpdated?"Última leitura · "+liveUpdated:"Nenhuma leitura confirmada";
    source.textContent=demo
      ?"10 O.S. fictícias · nenhuma requisição externa"
      :liveLoading?"Atualizando relatórios...":"Mossoró: O.S. em campo e relatório do dia. Demais praças: relatório do dia. Estado TOA detalhado exige validação.";
    const term=search.value.trim().toLowerCase(),mode=filter.value;
    const selected=plan.rows.filter(({order,decision})=>{
      if (term && ![order.contract,order.os,order.technician].some(v=>String(v??"").toLowerCase().includes(term)))return false;
      if (mode==="all")return true;
      if (mode==="review")return decision.review;
      if (mode==="due")return decision.due;
      if (mode==="ready")return decision.ready && !decision.review;
      if (mode==="waiting")return !decision.due&&!decision.ready&&!decision.review;
      return true;
    });
    tableBody.replaceChildren();
    selected.sort((a,b)=>Number(b.order.reportFailure===true)-Number(a.order.reportFailure===true)||
      Number(b.order.workerIssue===true)-Number(a.order.workerIssue===true)||
      (Number(b.order.queueSequence)||0)-(Number(a.order.queueSequence)||0));
    for(const {order,decision} of selected.slice(0,300)){
      const row=add("tr");
      const fields=[
        order.os,order.contract,order.technician,
        selectText(order.windowStart)+"–"+selectText(order.windowEnd),
        engine.statusOf(order.toaStatus).replaceAll("_"," "),
        decision.label,
        decision.nextAt != null? formatDate(decision.nextAt):"—",
      ];
      fields.forEach((v,index)=>{
        const cell=add("td");
        if (index===5) cell.append(add("span",v,"cc-badge "+badgeClass(decision)));
        else cell.textContent=String(v??"—");
        row.append(cell);
      });
      tableBody.append(row);
    }
    get("ccTableSummary").textContent=selected.length+" O.S. exibidas"
      +(selected.length>300?" (limitado a 300)":"")
      +" · "+(demo?"cenário demonstrativo":"leitura real, sem comandos de baixa");
    if(!selected.length){
      const row=add("tr"),cell=add("td","Nenhuma O.S. corresponde aos filtros.","cc-empty");
      cell.colSpan=7;row.append(cell);tableBody.append(row);
    }
  }
  function demoActive(city) {
    return records.find(order => order.city === city && order.processingState === "processing");
  }
  function promoteDemo(city) {
    if (demoActive(city)) return null;
    let next = records.find(order => order.city === city &&
      !["error","processing","confirmed"].includes(order.processingState) &&
      engine.windowDecision(order, clock) === null &&
      order.routeImported === true && order.orderImported === true &&
      order.imperiumOrderPresent === true);
    if (!next) {
      // Nova O.S. inventada APENAS para mostrar o movimento da fila.
      const seq = ++queueSequence;
      next = {
        os: "DEMO-FILA-" + seq,
        contract: "DEMO-C" + seq,
        technician: "Técnico fictício " + seq,
        city, windowStart: "08:00", windowEnd: "22:00",
        routeImported: true, orderImported: true, imperiumOrderPresent: true,
        toaStatus: "nao_consultada", confirmationState: "",
        processingState: "queued", imperiumAlreadyClosed: false,
        identityValidated: false, bucketValidated: false,
        codeConfirmed: false, toaDetailConfirmed: false, materialsValidated: false,
      };
      records.push(next);
    }
    next.processingState = "processing";
    next.queueSequence = ++queueSequence;
    return next;
  }
  function runDemoStep(step) {
    if (!demo) return;
    const city = queueCity.value;
    const currentOrder = demoActive(city);
    if (step === "next") {
      const newOrder = currentOrder || promoteDemo(city);
      draw();
      publishNote(currentOrder
        ? "Já existe uma O.S. em tratamento nessa cidade: " + currentOrder.os +
          ". Finalize ou registre a falha antes de iniciar outra."
        : "Simulação: " + (newOrder?.os || "nenhuma O.S.") +
          " entrou no topo da fila. Nenhuma operação real foi realizada.");
      return;
    }
    if (!currentOrder) {
      publishNote("Nenhuma O.S. ativa nesta cidade. Use Simular próxima O.S.");
      return;
    }
    if (step === "error") {
      currentOrder.processingState = "error";
      currentOrder.manualReview = true;
      currentOrder.queueSequence = ++queueSequence;
    } else {
      // Na demonstração, representa uma confirmação já ocorrida no Imperium.
      currentOrder.processingState = "confirmed";
      currentOrder.confirmationState = "confirmed";
      currentOrder.imperiumAlreadyClosed = true;
      currentOrder.toaStatus = "concluida";
      currentOrder.queueSequence = ++queueSequence;
    }
    const next = promoteDemo(city);
    draw();
    publishNote("SIMULAÇÃO: " + currentOrder.os +
      (step === "error" ? " deu erro e desceu para a fila de tratativa."
        : " teve baixa fictícia confirmada e desceu para o histórico.") +
      "\n" + (next ? next.os + " assumiu a 1ª posição." : "Sem próxima O.S. elegível.") +
      "\n0 consultas TOA · 0 POSTs · 0 baixas reais.");
  }
  function simulate(type) {
    const eligible=latest?.rows.filter(({decision})=>decision.ready
      && !decision.review&&decision.readyFor===type) || [];
    const candidates=eligible.map(({order})=>order.os);
    publishNote((type==="productive"?"PRÉVIA PRODUTIVAS":"PRÉVIA IMPRODUTIVAS")+
      "\n"+(candidates.length
        ? candidates.join(", ")+" · "+candidates.length+" O.S. com pré-requisitos simulados."
        : "Nenhuma O.S. possui confirmação completa para preparar essa fila.")+
      "\n0 POSTs enviados · 0 consultas TOA · nenhuma baixa realizada."+
      "\nPara uso real, faltam autorização do backend, prova de importação, orçamento TOA global e confirmação de baixa no Imperium.");
  }
  async function loadLive(){
    if(demo||liveLoading||root.classList.contains("hidden")||!state.authReady||!state.authUser||
      !DominiumAccess.has(state.authUser,"orders.control"))return;
    const scope=scopeKey();
    const parts=Object.fromEntries(new Intl.DateTimeFormat("en-CA",{timeZone:"America/Fortaleza",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date()).map(p=>[p.type,p.value]));
    const day=parts.year+"-"+parts.month+"-"+parts.day;
    if(liveScope!==scope||liveDay!==day){records=[];liveInfo={};liveUpdated="";liveScope=scope;liveDay=day;}
    liveLoading=true;refresh.disabled=true;draw();
    const allowed=new Set((state.profiles||[]).map(p=>p.key));
    const wide=state.authUser.role==="admin"||state.allCities===true;
    const cities=cityApi.CITIES.filter(c=>allowed.has(c)&&(wide||c===state.profile));
    const tasks=cities.map(async city=>{
      const reportPath=apiUrlForProfile("/api/close-report?date="+encodeURIComponent(day),city);
      const jobs=[request(reportPath,{timeoutMs:15000})];
      if(city==="mossoro")jobs.push(request(apiUrlForProfile("/api/orders?date="+encodeURIComponent(day)+"&status=field&service_type=all",city),{timeoutMs:20000}));
      const [reportResult,fieldResult]=await Promise.allSettled(jobs);
      const reportOk=reportResult?.status==="fulfilled"&&Array.isArray(reportResult.value?.records);
      const fieldOk=fieldResult?.status==="fulfilled"&&fieldResult.value?.date===day&&Array.isArray(fieldResult.value?.orders);
      const automation=reportOk&&city==="mossoro"?reportResult.value.automation:null;
      let label=city==="mossoro"?(reportOk&&fieldOk?"Em campo + relatório":reportOk?"Só relatório · campo indisponível":fieldOk?"Só campo · relatório indisponível":"Leitura indisponível"):reportOk?"Relatório do dia":"Relatório indisponível";
      if(city==="mossoro"){
        const autoLabel=!automation||automation.stale?"Executor sem leitura recente":!automation.enabled?"Executor pausado":automation.running?"Automático · em tratamento":"Automático · habilitado";
        label+=" · "+autoLabel;
        if(automation?.last_result&&!automation.stale)label+=" · "+String(automation.last_result).slice(0,120);
      }
      return {city,available:reportOk||fieldOk,label,rows:cityApi.liveOrders(city,fieldOk?fieldResult.value.orders:[],reportOk?reportResult.value.records:[],automation)};
    });
    try{
      const results=await Promise.all(tasks);
      if(demo||scopeKey()!==scope||!state.authUser||!DominiumAccess.has(state.authUser,"orders.control"))return;
      liveInfo=Object.fromEntries(cityApi.CITIES.map(c=>[c,{available:false,label:"Fora do escopo selecionado"}]));
      records=results.flatMap(r=>r.rows);
      for(const r of results)liveInfo[r.city]={available:r.available,label:r.label};
      liveUpdated=results.some(r=>r.available)?new Date().toLocaleTimeString("pt-BR",{hour:"2-digit",minute:"2-digit",second:"2-digit",timeZone:"America/Fortaleza"}):"";
      clock=new Date();
      publishNote("Erros e retornos incertos permanecem no topo da cidade. O relatório e o estado de campo são somente leitura; HTTP 200 não confirma baixa. "+(results.some(r=>!r.available)?"Uma ou mais leituras estão indisponíveis.":""));
    }catch(err){
      if(!demo&&scopeKey()===scope){records=[];liveInfo={};liveUpdated="";publishNote("Leitura indisponível. Nenhum comando de baixa foi enviado.");}
    }finally{
      liveLoading=false;refresh.disabled=false;if(!demo)draw();
    }
  }
  get("ccDemo").addEventListener("click",()=>{
    demo=true;startDemo();clock=demoClock;
    filter.value="all";search.value="";draw();
    publishNote("Cenário fictício de 10 O.S. às 09:37: duas janelas 08–11, quatro 11–14, três 12–14 e uma 08–22. Somente janelas ativas podem gerar sugestões de consulta.");
  });
  get("ccReal").addEventListener("click",()=>{
    demo=false;records=[];liveInfo={};liveUpdated="";clock=new Date();
    filter.value="all";search.value="";draw();void loadLive();
  });
  refresh.addEventListener("click",()=>{if(demo){draw();return;}void loadLive();});
  get("ccDemoNext")?.addEventListener("click",()=>runDemoStep("next"));
  get("ccDemoError")?.addEventListener("click",()=>runDemoStep("error"));
  get("ccDemoSuccess")?.addEventListener("click",()=>runDemoStep("success"));
  get("ccPreviewProductive").addEventListener("click",()=>simulate("productive"));
  get("ccPreviewImproductive").addEventListener("click",()=>simulate("improductive"));
  filter.addEventListener("change",draw);
  search.addEventListener("input",draw);
  document.addEventListener("dominium:module-change",ev=>{
    if(ev.detail?.module==="close-control")queueMicrotask(()=>{if(!demo)void loadLive();else draw();});
  });
  document.addEventListener("dominium:auth-cleared",()=>{demo=false;records=[];liveInfo={};liveUpdated="";liveScope="";draw();});
  document.addEventListener("dominium:scope-change",()=>{if(!demo){records=[];liveInfo={};liveUpdated="";draw();queueMicrotask(loadLive);}});
  window.setInterval(()=>{if(!document.hidden&&!demo)void loadLive();},60000);
  draw();
  publishNote("Modo real. Abra a demonstração apenas para simular o painel.");
  if(!root.classList.contains("hidden"))queueMicrotask(loadLive);
})();
