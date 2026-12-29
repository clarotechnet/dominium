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
  let liveInfo={}, liveLoading=false, liveUpdated="", liveDay="", liveScope="", liveSignature="";
  // Local queue: 5s. Official status: one city at a time, throttled.
  const OFFICIAL_INTERVAL_MS=120000, OFFICIAL_MAX_AGE_MS=180000, OFFICIAL_RETRY_MS=45000;
  let officialReadings={}, officialNext={}, officialInFlight=null;
  function refreshOfficial(cities,day,scope){
    if(officialInFlight||!canLive())return;
    const time=Date.now(),city=cities.filter(c=>(officialNext[c]||0)<=time)
      .sort((a,b)=>(officialNext[a]||0)-(officialNext[b]||0))[0];
    if(!city)return;
    const token={scope,day,city};officialInFlight=token;
    const current=()=>scopeKey()===scope&&liveScope===scope&&liveDay===day&&canLive();
    officialNext[city]=time+OFFICIAL_INTERVAL_MS;
    const path=apiUrlForProfile("/api/orders?date="+encodeURIComponent(day)+"&status=all&service_type=all&wait_for_fresh=1",city);
    Promise.resolve().then(()=>request(path,{timeoutMs:75000,cache:"no-store"}))
      .then(data=>{
        if(!current())return;
        officialReadings[city]=cityApi.officialSnapshot(data,day,time);
      }).catch(()=>{
        if(!current())return;
        delete officialReadings[city];officialNext[city]=Date.now()+OFFICIAL_RETRY_MS;
      }).finally(()=>{if(officialInFlight===token)officialInFlight=null;});
  }
  const scopeKey=()=>String(state.authUser?.id||"")+"|"+String(state.profile)+"|"+String(state.profileEpoch)+"|"+String(state.allCities);
  let queueSequence = 10;
  const queueCity = get("ccDemoQueueCity");
  const demoControls = get("ccQueueDemoActions");
  const stableKey = order => order.officialManual?String(order.city)+"|manual|"+String(order.idOs):String(order.city || "") + "|" +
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
      hour:"2-digit",minute:"2-digit",timeZone:"America/Fortaleza"}) : "—";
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
    const scrolls=new Map(Array.from(cityGrid.querySelectorAll(".cc-city"),c=>[c.dataset.city,c.querySelector(".cc-city-rows")?.scrollTop||0]));
    cityGrid.replaceChildren();
    const statusTag = get("ccCitySource");
    paintLiveStatus();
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
        ["confirmed","Finalizadas"],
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
        const item=add("article",null,"cc-city-item "+classification.key+(!order.reportState&&order.watchStatus?" watch-"+order.watchStatus:""));
        item.dataset.queueId = stableKey(order);
        item.append(add("h4","Contrato "+(order.contract||"não informado")),
          add("span",classification.label,"cc-city-state"),
          add("p","O.S. "+(order.os||"—")+" · "+(order.technician||"Técnico não informado")),
          add("p","Janela "+(order.windowStart||"—")+"–"+(order.windowEnd||"—")),
          add("p",(order.code?"Código "+order.code+" · ":"")+decision.label+(decision.nextAt!=null
            ?" · próxima verificação "+formatDate(decision.nextAt):"")));
        if(order.historicalFailureMessage)
          item.append(add("p","Erro anterior (hist\u00f3rico): "+order.historicalFailureMessage));
        list.append(item);
      }
      if(city.items.length>35)
        list.append(add("p","+"+(city.items.length-35)+" O.S. na tabela detalhada.","cc-city-empty"));
      column.append(list);cityGrid.append(column);list.scrollTop=scrolls.get(key)||0;
    }
    animateReorderedCards(previous);
    get("ccCitySummary").textContent =
      model.totals.os+" O.S. distintas com cidade identificada · "+
      model.totals.confirmed+" finalizadas no Imperium · "+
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
      paintCard("Finalizadas no Imperium",plan.rows.filter(x=>x.decision.key==="confirmed").length,"Confirmadas no Imperium"),
      paintCard("Aguardando API",plan.rows.filter(x=>x.order.reportState==="pending"&&!x.order.reportFailure).length,"Sem reenvio automático"),
      paintCard("Erros de baixa",plan.rows.filter(x=>x.order.reportFailure===true).length,"Prioridade na fila"),
      paintCard("Tratativas do executor",plan.rows.filter(x=>x.order.workerIssue===true).length,"Validações bloqueadas"),
      paintCard("Tratar / revisar",plan.counts.review,"Falhas ou dados insuficientes"),
    );
    current.textContent=demo
      ?"Demonstração · 06/11/2026 às 09:37"
      :liveUpdated?"Última leitura · "+liveUpdated:"Nenhuma leitura confirmada";
    paintLiveStatus();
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
        if (index===5) {
          cell.append(add("span",v,"cc-badge "+badgeClass(decision)));
          if(order.historicalFailureMessage)cell.append(add("small","Erro anterior (hist\u00f3rico): "+order.historicalFailureMessage));
        }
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
  let pageVisible=true;
  const canLive=()=>pageVisible&&!demo&&!document.hidden&&!root.classList.contains("hidden")&&
    state.activeModule==="close-control"&&state.authReady&&state.authUser&&
    DominiumAccess.has(state.authUser,"orders.control");
  function paintLiveStatus(){
    const tag=get("ccCitySource");
    const stale=Object.values(liveInfo).some(v=>v.stale);
    if(tag)tag.textContent=demo?"DEMONSTRA\u00c7\u00c3O \u00b7 DADOS FICT\u00cdCIOS":
      !canLive()?"PAUSADO":stale?"DADOS DESATUALIZADOS":liveUpdated?"\u25cf AO VIVO \u00b7 5s":"AGUARDANDO LEITURA";
    source.textContent=demo?"10 O.S. fict\u00edcias \u00b7 nenhuma requisi\u00e7\u00e3o externa":
      !canLive()?"Acompanhamento pausado.":liveLoading?"Atualizando registros locais...":
      "Ao vivo: filas locais (5s) e situa\u00e7\u00e3o oficial (ciclo de 2 min por cidade). Nenhuma consulta TOA/DataSnap nem baixa.";
    current.textContent=demo?"Demonstra\u00e7\u00e3o \u00b7 06/11/2026 \u00e0s 09:37":
      liveUpdated?"\u00daltima leitura \u00b7 "+liveUpdated:"Nenhuma leitura confirmada";
    refresh.disabled=liveLoading;
  }
  async function loadLive(isCurrent){
    if(!isCurrent())return;
    const scope=scopeKey();
    const parts=Object.fromEntries(new Intl.DateTimeFormat("en-CA",{timeZone:"America/Fortaleza",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date()).map(p=>[p.type,p.value]));
    const day=parts.year+"-"+parts.month+"-"+parts.day;
    if(liveScope!==scope||liveDay!==day){
      records=[];liveInfo={};officialReadings={};officialNext={};liveUpdated="";liveSignature="";liveScope=scope;liveDay=day;draw();
    }
    const allowed=new Set((state.profiles||[]).map(p=>p.key));
    const wide=state.authUser.role==="admin"||state.allCities===true;
    const cities=cityApi.CITIES.filter(c=>allowed.has(c)&&(wide||c===state.profile));
    refreshOfficial(cities,day,scope);
    const results=await Promise.all(cities.map(async city=>{
      try{
        const path=apiUrlForProfile("/api/close-report?date="+encodeURIComponent(day)+"&live=1",city);
        const data=await request(path,{timeoutMs:8000,cache:"no-store"});
        if(data?.live_version!==1||data.read_only!==true||data.profile!==city||data.date!==day||
           !Array.isArray(data.records)||!Array.isArray(data.field_orders)||!Array.isArray(data.watch))throw new Error("snapshot invalido");
        let label="Relat\u00f3rio local";
        const automation=data.automation;
        if(city==="recife")label+=(data.watch_sources||[]).length?" + fila "+data.watch_sources.join(" / "):" \u00b7 fila indispon\u00edvel";
        if(city==="mossoro")label+=data.field_available?" + campo em cache":" \u00b7 campo ainda sem cache";
        if(automation){
          label+=" \u00b7 "+(automation.stale?"Executor sem leitura recente":!automation.enabled?"Pausado":automation.running?"Em tratamento":"Habilitado");
        }
        const reading=officialReadings[city];
        const fresh=reading&&Date.now()-reading.requestedAt<=OFFICIAL_MAX_AGE_MS;
        label+=fresh?" \u00b7 API oficial conciliada":" \u00b7 API ainda n\u00e3o conciliada";
        if(fresh&&reading.excluded)label+=" ("+reading.excluded+" cadastros manuais em leitura)";
        const local=cityApi.liveOrders(city,data.field_orders,data.records,automation,data.watch);
        return {city,ok:true,label,rows:fresh?cityApi.reconcileOfficial(city,local,reading):local,officialFresh:Boolean(fresh)};
      }catch{return {city,ok:false};}
    }));
    if(!isCurrent()||scopeKey()!==scope)return;
    const info={},next=[];
    for(const r of results){
      if(r.ok){info[r.city]={available:true,label:r.label,stale:!r.officialFresh};next.push(...r.rows);}
      else{
        const old=liveInfo[r.city];
        info[r.city]={available:old?.available===true,stale:true,label:"Desatualizado \u00b7 leitura indispon\u00edvel"};
        next.push(...records.filter(row=>row.city===r.city));
      }
    }
    liveInfo=info;records=next;
    if(results.some(r=>r.ok))liveUpdated=new Date().toLocaleTimeString("pt-BR",{hour:"2-digit",minute:"2-digit",second:"2-digit",timeZone:"America/Fortaleza"});
    clock=new Date();
    // Avoid rebuilding or animating unchanged rows every five seconds.
    const signature=JSON.stringify([records,liveInfo,Math.floor(clock.getTime()/60000)]);
    if(signature!==liveSignature){liveSignature=signature;draw();}
    else paintLiveStatus();
    publishNote("Acompanhamento somente leitura. A fila n\u00e3o autoriza baixas. "+
      (results.some(r=>!r.ok)?"Dados anteriores mantidos nas cidades indispon\u00edveis.":"Atualiza\u00e7\u00e3o autom\u00e1tica enquanto esta tela estiver vis\u00edvel."));
  }
  const poller=window.DominiumCloseLivePoll.create({active:canLive,load:loadLive,delay:5000,
    notify:()=>{liveLoading=poller.busy();paintLiveStatus();}});
  get("ccDemo").addEventListener("click",()=>{
    demo=true;poller.stop();startDemo();clock=demoClock;
    filter.value="all";search.value="";draw();
    publishNote("Cenário fictício de 10 O.S. às 09:37: duas janelas 08–11, quatro 11–14, três 12–14 e uma 08–22. Somente janelas ativas podem gerar sugestões de consulta.");
  });
  get("ccReal").addEventListener("click",()=>{
    demo=false;records=[];liveInfo={};liveUpdated="";clock=new Date();
    filter.value="all";search.value="";liveSignature="";draw();poller.sync();
  });
  refresh.addEventListener("click",()=>{if(demo){draw();return;}poller.refresh();});
  get("ccDemoNext")?.addEventListener("click",()=>runDemoStep("next"));
  get("ccDemoError")?.addEventListener("click",()=>runDemoStep("error"));
  get("ccDemoSuccess")?.addEventListener("click",()=>runDemoStep("success"));
  get("ccPreviewProductive").addEventListener("click",()=>simulate("productive"));
  get("ccPreviewImproductive").addEventListener("click",()=>simulate("improductive"));
  filter.addEventListener("change",draw);
  search.addEventListener("input",draw);
  document.addEventListener("dominium:module-change",ev=>{
    poller.stop();
    if(ev.detail?.module==="close-control")queueMicrotask(()=>{if(!demo)poller.sync();else draw();});
  });
  document.addEventListener("dominium:auth-cleared",()=>{
    poller.stop();demo=false;records=[];liveInfo={};liveUpdated="";liveScope="";liveSignature="";draw();
  });
  document.addEventListener("dominium:scope-change",()=>{
    poller.stop();if(!demo){records=[];liveInfo={};liveUpdated="";liveSignature="";draw();queueMicrotask(()=>poller.sync());}
  });
  document.addEventListener("visibilitychange",()=>{poller.stop();if(!document.hidden)poller.sync();});
  window.addEventListener("pagehide",()=>{pageVisible=false;poller.stop();});
  window.addEventListener("pageshow",()=>{pageVisible=true;poller.sync();});
  draw();
  publishNote("Modo real. Abra a demonstração apenas para simular o painel.");
  if(!root.classList.contains("hidden"))queueMicrotask(()=>poller.sync());
})();
