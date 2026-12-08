"use strict";
(() => {
  const el = id => document.getElementById(id);
  const buttons = [...document.querySelectorAll("[data-view]")];
  const regions = [...el("region").options].map(option => option.value);
  const labels = {resumo: "Resumo operacional", kpis: "KPIs", produtividade: "Produtividade"};
  let view = "resumo", manifest, urls = new Map(), revision = 0;

  function show() {
    const city = el("region").value;
    const item = manifest.images[city][view];
    const data = manifest.metrics.cities[city];
    el("panel").src = urls.get(item.name);
    el("panel").alt = labels[view] + " · " + city + " · " + manifest.date;
    el("save").href = urls.get(item.name);
    el("save").download = item.name;
    el("date").textContent = manifest.date.split("-").reverse().join("/") + " · Homologação";
    buttons.forEach(b => b.setAttribute("aria-pressed", String(b.dataset.view === view)));
    const table = document.createElement("table");
    const number = n => n.toLocaleString("pt-BR", {maximumFractionDigits: 1});
    let headers, rows;
    if (view === "kpis") {
      headers = ["Indicador", "Valor"];
      rows = [["Atividades", data.total], ["Produtivas", data.productive], ["Improdutivas", data.unproductive],
        ["Canceladas", data.cancelled], ["Pendentes", data.pending], ["Técnicos ativos", data.active_technicians],
        ["Produtivas por técnico", number(data.productive_per_tech)], ["Improdutivas por técnico", number(data.unproductive_per_tech)],
        ["Tempo médio", data.average_duration]];
    } else if (view === "resumo") {
      headers = ["Serviço", "Produtivas / total", "Tempo médio"];
      rows = data.services.map(s => [s.service, s.productive + " / " + s.total, s.average_duration]);
    } else {
      headers = ["Serviço", "Produtividade", "Participação na agenda"];
      rows = data.services.map(s => [s.service, number(s.productivity) + "%", number(100*s.total/data.total) + "%"]);
    }
    for (const [i,row] of [headers,...rows].entries()) {
      const tr = table.insertRow();
      for (const value of row) {const cell = document.createElement(i ? "td" : "th"); cell.textContent = value; tr.append(cell);}
    }
    el("readout").replaceChildren(...(data.total ? [table] : [document.createTextNode("Sem atividades DESC neste período.")]));
  }

  async function load(file) {
    const id = ++revision;
    el("report").hidden = true;
    for (const url of urls.values()) URL.revokeObjectURL(url);
    urls = new Map();
    if (!file) return;
    el("status").textContent = "Verificando relatório…";
    const pending = new Map();
    try {
      if (file.size > 32e6) throw Error("O arquivo excede 32 MB.");
      let bytes = 0, entries = 0;
      const archive = fflate.unzipSync(new Uint8Array(await file.arrayBuffer()), {filter(entry) {
        bytes += entry.originalSize;
        if (++entries > 13 || bytes > 40e6) throw Error("Estrutura do ZIP inválida.");
        return true;
      }});
      const m = JSON.parse(new TextDecoder().decode(archive["resultado.json"]));
      if (m.version !== 1 || m.mode !== "homologacao" || !/^\d{4}-\d\d-\d\d$/.test(m.date) || m.date !== m.metrics.date) throw Error("Manifesto incompatível.");
      for (const city of regions) for (const key of Object.keys(labels)) {
        const item = m.images[city][key], name = m.date+"-"+city+"-"+key+".png";
        const data = archive[name];
        if (!m.metrics.cities[city] || item.name !== name || !data || data[0] !== 137 || data[1] !== 80) throw Error("Imagem ausente ou incompatível.");
        const digest = await crypto.subtle.digest("SHA-256",data);
        const hex = [...new Uint8Array(digest)].map(b => b.toString(16).padStart(2,"0")).join("");
        if (hex !== item.sha256) throw Error("A integridade de uma imagem diverge do manifesto.");
        pending.set(name, URL.createObjectURL(new Blob([data], {type:"image/png"})));
      }
      if (id !== revision) return;
      manifest = m; urls = pending; show();
      el("report").hidden = false;
      el("status").textContent = "Relatório carregado · 5 rotas · 4 regiões.";
    } catch (error) {
      if (id === revision) el("status").textContent = "Relatório indisponível. "+error.message;
    } finally {
      if (urls !== pending) for (const url of pending.values()) URL.revokeObjectURL(url);
    }
  }
  el("file").addEventListener("change",e => load(e.target.files[0]));
  el("region").addEventListener("change",show);
  buttons.forEach(b => b.addEventListener("click",() => {view = b.dataset.view; show();}));
  if (window.descExample) load(new Blob([fflate.strToU8(atob(window.descExample),true)]));
})();
