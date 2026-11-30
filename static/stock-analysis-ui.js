/* Stock analysis reports: three read-only jobs reusing last verified Atlas QUERY. */
(() => {
  "use strict";
  const byId = (id) => document.getElementById(id);
  const tab = byId("stockReportsTab");
  const pane = byId("stockReportsPane");
  if (!tab || !pane) return;
  let pending = false;
  let current = null;
  let pollTimer = null;
  let lastProfile = null;
  const latestDone = {query:null,suspeitos:null};
  const names = {
    query:"QUERY tratada",
    equipamentos:"Analise de equipamentos",
    suspeitos:"Analise de suspeitos"
  };
  const isActive = () => state.activeModule === "stock"
    && tab.getAttribute("aria-selected") === "true";
  const allowed = () => (typeof DominiumAccess === "undefined" ? ["admin","controller"].includes(state.authUser?.role) : DominiumAccess.canWrite(state.authUser,"stock.analyses.run")) && !state.allCities;
  function message(txt, error=false) {
    const n=byId("stockReportsNotice");
    n.textContent=txt||"";
    n.classList.toggle("quality-error", Boolean(error));
  }
  function setBusy(value) {
    pending=value;
    pane.querySelectorAll("[data-stock-report]").forEach(button=>button.disabled=value||!allowed());
    byId("stockReportsRefresh").disabled=value;
  }
  function select() {
    const views=[
      ["stockInventoryTab","stockInventoryPane"],
      ["stockQualityTab","stockQualityPane"],
      ["stockDailyTab","stockDailyPane"],
      ["stockReportsTab","stockReportsPane"]
    ];
    for(const [t,p] of views) {
      const active=t==="stockReportsTab";
      byId(t)?.classList.toggle("active",active);
      byId(t)?.setAttribute("aria-selected",String(active));
      byId(p)?.classList.toggle("hidden",!active);
    }
    if(state.activeModule==="stock") {
      const url=new URL(window.location.href);
      url.hash="analises-estoque";
      window.history.replaceState(null,"",url.pathname+url.search+url.hash);
    }
    document.dispatchEvent(new Event("dominium:stock-tab-change"));
    void refresh();
  }
  function stopPoll() {
    if(pollTimer!==null){clearTimeout(pollTimer);pollTimer=null;}
  }
  function renderJob(job) {
    current=job;
    const detail=byId("stockReportsProgress");
    const label=names[job.kind]||job.kind;
    const states={queued:"Na fila",processing:"Processando",ready:"Pronto para baixar",failed:"Falhou"};
    let extra="";
    if(job.state==="processing" && Number.isInteger(job.summary?.datasnap_checked)) {
      extra=" • DataSnap: "+job.summary.datasnap_checked+"/"+(job.summary.datasnap_total||0)+" seriais consultados";
    }
    if(job.summary?.parcial)extra=" • RELATORIO PARCIAL: "+(job.summary.limitation||"Validacao pendente");
    detail.textContent=label+" • "+(states[job.state]||job.state)+extra;
    detail.classList.toggle("quality-error",job.state==="failed");
    byId("stockReportsDownload").hidden=job.state!=="ready";
    byId("stockReportsDownload").disabled=job.state!=="ready";
    if(job.error)message("Erro na geracao: "+job.error,true);
    if(job.state==="ready"){
      document.dispatchEvent(new CustomEvent("dominium:stock-report-ready",{detail:job}));
    }
    if(job.state==="ready")message(job.summary?.parcial
      ? "Arquivo disponivel com evidencias parciais e pendencias explicitadas. Confira a aba Fontes e criterios."
      : "Relatorio concluido com a ultima QUERY validada.");
    stopPoll();
    if(["queued","processing"].includes(job.state) && isActive()) {
      pollTimer=setTimeout(()=>void readJob(job.id),3500);
    }
  }
  async function readJob(id) {
    try {
      const res=await request("/api/stock/analyses/jobs/"+id,{timeoutMs:30000});
      if(res.job && isActive())renderJob(res.job);
    } catch(error){message("Nao foi possivel atualizar o andamento: "+error.message,true);}
  }
  async function refresh() {
    if(!isActive()||pending)return;
    stopPoll();
    if(state.allCities){
      message("Todas as cidades: utilize Análise de equipamentos, que reúne os arquivos das bases. QUERY e Suspeitos exigem escolher uma cidade.");
      byId("stockReportsSource").textContent="Escopo consolidado; nenhuma QUERY de uma cidade isolada será apresentada como total.";
      byId("stockReportsHistory").replaceChildren();
      pane.querySelectorAll("[data-stock-report]").forEach(button=>button.disabled=true);
      return;
    }
    lastProfile=state.profile;
    setBusy(true);
    try {
      const [available,history]=await Promise.all([
        state.profile==="all"?Promise.resolve({latest:null}):
          request("/api/stock/analyses/available?city="+encodeURIComponent(state.profile),{timeoutMs:25000}),
        request("/api/stock/analyses/jobs",{timeoutMs:25000})
      ]);
      if(lastProfile!==state.profile || !isActive())return;
      const q=available.latest;
      byId("stockReportsSource").textContent=q
        ? "QUERY validada: "+new Date(q.created_at*1000).toLocaleString("pt-BR")
          +" • "+q.total_rows.toLocaleString("pt-BR")+" registros • "+state.profile.toUpperCase()
        : "Nao ha QUERY Atlas concluida para esta operacao. Gere a QUERY na area Atlas Query.";
      if(!q)message(state.profile==="all"
        ?"Na visao Todos, use a subaba Analise de equipamentos. Para gerar QUERY ou Suspeitos, selecione uma cidade."
        :"Nenhuma QUERY validada. Nao sera gerada outra automaticamente.");
      const select=byId("stockReportsHistory");
      const opts=document.createDocumentFragment();
      for(const job of (history.jobs||[]).filter(x=>x.city===state.profile)) {
        const option=document.createElement("option");
        option.value=job.id;
        option.textContent=(names[job.kind]||job.kind)+" • "+job.city.toUpperCase()
          +" • "+new Date(job.created_at*1000).toLocaleString("pt-BR")
          +" • "+job.state;
        opts.append(option);
      }
      select.replaceChildren(opts);
      for(const kind of ["query","suspeitos"]){
        const job=(history.jobs||[]).find(x=>x.city===state.profile && x.kind===kind
          && x.state==="ready" && x.summary?.filter_version==="dmv_diniz_me_eireli_v1");
        latestDone[kind]=job||null;
        const info=byId(kind==="query"?"stockQueryLastResult":"stockSuspectsLastResult");
        const button=byId(kind==="query"?"stockQueryLastDownload":"stockSuspectsLastDownload");
        const older=(history.jobs||[]).find(x=>x.city===state.profile&&x.kind===kind&&x.state==="ready");
        info.textContent=job?"Última concluída: "+new Date(job.updated_at*1000).toLocaleString("pt-BR")
           :older?"Versão anterior sem filtro DMV DINIZ. Atualize o tratamento para usar os dados corretos."
           :"Nenhum relatório concluído";
        button.hidden=!job;
      }
      const same=(history.jobs||[]).find(x=>x.city===state.profile);
      if(same){select.value=same.id;renderJob(same);}
      else{
        current=null;
        byId("stockReportsDownload").hidden=true;
        byId("stockReportsDownload").disabled=true;
        byId("stockReportsProgress").textContent="";
      }
    } catch(error){message("Falha ao consultar relatorios: "+(error.message||""),true);}
    finally{setBusy(false);}
  }
  async function start(kind) {
    if(pending||!allowed()||!isActive()||!names[kind])return;
    stopPoll();setBusy(true);message("Solicitando "+names[kind]+". A QUERY existente sera reutilizada.");
    try {
      const response=await request("/api/stock/analyses/jobs",{
        method:"POST",headers:{"content-type":"application/json"},
        body:JSON.stringify({city:state.profile,kind}),timeoutMs:30000
      });
      if(response.job){renderJob(response.job);
        message(response.reused ? "Execucao anterior reutilizada, sem criar outra QUERY no Atlas."
          : "Relatorio registrado. O servidor ira preparar o XLSX.");}
    } catch(error){message("Nao foi possivel iniciar: "+(error.message||""),true);}
    finally{setBusy(false);}
  }
  async function download() {
    if(!current || current.state!=="ready")return;
    try{
      const response=await requestBlob("/api/stock/analyses/jobs/"+current.id+"/export",
        {timeoutMs:120000});
      const file=response.blob;
      const signature=new Uint8Array(await file.slice(0,4).arrayBuffer());
      const isZip=signature.length===4 && signature[0]===0x50 && signature[1]===0x4B
        && signature[2]===0x03 && signature[3]===0x04;
      if (!isZip || file.size<300 || !file.type.includes("spreadsheetml.sheet")) {
        throw new Error("O servidor nao entregou um XLSX valido. O arquivo nao foi salvo.");
      }
      saveBlob(file, "DOMINIUM-"+current.kind+"-"+current.city+"-"+current.id.slice(0,8)+".xlsx");
    }catch(error){message("Erro ao baixar o XLSX: "+(error.message||""),true);}
  }
  async function downloadLatest(kind){
    const job=latestDone[kind];
    if(!job)return;
    try{
      const response=await requestBlob("/api/stock/analyses/jobs/"+job.id+"/export",{timeoutMs:120000});
      const bytes=new Uint8Array(await response.blob.slice(0,4).arrayBuffer());
      if(bytes[0]!==0x50||bytes[1]!==0x4B||bytes[2]!==0x03||bytes[3]!==0x04)throw new Error("Arquivo XLSX invalido");
      saveBlob(response.blob,"DOMINIUM-"+kind+"-"+job.city+"-"+job.id.slice(0,8)+".xlsx");
    }catch(error){message("Erro no download: "+error.message,true);}
  }
  byId("stockQueryLastDownload").addEventListener("click",()=>void downloadLatest("query"));
  byId("stockSuspectsLastDownload").addEventListener("click",()=>void downloadLatest("suspeitos"));
  tab.addEventListener("click",select);
  byId("stockReportsRefresh").addEventListener("click",()=>void refresh());
  byId("stockReportsHistory").addEventListener("change",e=>{if(e.target.value)void readJob(e.target.value);});
  byId("stockReportsDownload").addEventListener("click",()=>void download());
  pane.querySelectorAll("[data-stock-report]").forEach(button=>{
    button.addEventListener("click",()=>void start(button.dataset.stockReport));
  });
  document.addEventListener("dominium:module-change",()=>{
    if(!isActive())stopPoll();
  });
  window.addEventListener("hashchange",()=>{
    if(window.location.hash==="#analises-estoque" && state.activeModule==="stock")tab.click();
  });
  if(window.location.hash==="#analises-estoque" && state.activeModule==="stock")tab.click();
})();
