/* Navegacao consolidada de Estoque (mantem os modulos existentes). */
(() => {
  const group = document.getElementById("stockGroupToggle");
  const children = document.getElementById("stockNavChildren");
  const inventory = document.getElementById("stockModule");
  const serials = document.getElementById("serialsModule");
  const quality = document.getElementById("stockQualityModule");
  const daily = document.getElementById("stockDailyModule");
  const reports = document.getElementById("stockReportsModule");
  const misc = document.getElementById("stockMiscModule");
  const miscTab = document.getElementById("miscTab");
  const nodes = document.getElementById("stockNodesModule");
  const nodesTab = document.getElementById("materialNodesTab");
  const reportsTab = document.getElementById("stockReportsTab");
  const reportsPane = document.getElementById("stockReportsPane");
  const dailyTab = document.getElementById("stockDailyTab");
  const inventoryTab = document.getElementById("stockInventoryTab");
  const qualityTab = document.getElementById("stockQualityTab");
  const inventoryPane = document.getElementById("stockInventoryPane");
  const qualityPane = document.getElementById("stockQualityPane");
  const dailyPane = document.getElementById("stockDailyPane");
  if (!group || !children || !inventory || !serials || !quality || !inventoryTab || !qualityTab) return;

  function expand(open) {
    group.setAttribute("aria-expanded", String(open));
    children.hidden = !open;
  }
  function isQuality() {
    return state.activeModule === "stock" && qualityTab.getAttribute("aria-selected") === "true";
  }
  function exclusiveTab() {
    const views = [
      { name: "inventory", tab: inventoryTab, pane: inventoryPane },
      { name: "quality", tab: qualityTab, pane: qualityPane },
      { name: "daily", tab: dailyTab, pane: dailyPane },
      { name: "reports", tab: reportsTab, pane: reportsPane },
    ].filter((view) => view.tab && view.pane);
    const available = views.filter(view => !view.tab.hasAttribute("data-access-hidden"));
    // Visible pane is authoritative; a stale .active class is not.
    const chosen = available.find((view) => !view.pane.classList.contains("hidden"))
      || available.find((view) => view.tab.getAttribute("aria-selected") === "true")
      || available[0];
    for (const view of views) {
      const active = view === chosen;
      view.tab.classList.toggle("active", active);
      view.tab.setAttribute("aria-selected", String(active));
      view.pane.classList.toggle("hidden", !active);
    }
    return chosen?.name;
  }
  function updateHighlight() {
    const selected = exclusiveTab();
    const stockActive = state.activeModule === "stock";
    const serialActive = state.activeModule === "serials";
    const queryActive = state.activeModule === "confront";
    const qcActive = stockActive && selected === "quality";
    const dailyActive = stockActive && selected === "daily";
    const reportsActive = stockActive && selected === "reports";
    group.classList.toggle("active", stockActive || serialActive || queryActive);
    inventory.classList.toggle("active", stockActive && !qcActive && !dailyActive && !reportsActive);
    daily?.classList.toggle("active", dailyActive);
    const miscActive = reportsActive && miscTab?.getAttribute("aria-selected") === "true";
    const nodesActive = reportsActive && nodesTab?.getAttribute("aria-selected") === "true";
    reports?.classList.toggle("active", reportsActive && !miscActive && !nodesActive);
    nodes?.classList.toggle("active", nodesActive);
    misc?.classList.toggle("active", miscActive);
    quality.classList.toggle("active", qcActive);
    serials.classList.toggle("active", serialActive);
    if (stockActive || serialActive || queryActive) expand(true);
  }
  function openAllCityReadOnly() {
    if (state.activeModule !== "stock" || !state.allCities) return;
    // A análise consolidada é a única consulta de estoque compatível com city=all.
    reportsTab?.click();
    document.querySelector('[data-stock-analysis-tab="equipamentos"]')?.click();
    updateHighlight();
  }
  function setQualityAddress(active) {
    if (state.activeModule !== "stock") return;
    const target = active ? "#controle-qualidade" : "#estoque";
    if (window.location.hash !== target) {
      const url = new URL(window.location.href);
      url.hash = target;
      window.history.replaceState(null, "", url.pathname + url.search + url.hash);
    }
  }
  group.addEventListener("click", () => expand(children.hidden));
  inventory.addEventListener("click", () => {
    inventoryTab.click();
    updateHighlight();
  });
  quality.addEventListener("click", () => {
    if (state.activeModule !== "stock") setModule("stock");
    qualityTab.click();
    updateHighlight();
  });
  serials.addEventListener("click", updateHighlight);
  daily?.addEventListener("click", () => {
    if (state.activeModule !== "stock") setModule("stock");
    dailyTab?.click();
    updateHighlight();
  });
  dailyTab?.addEventListener("click", updateHighlight);
  reports?.addEventListener("click", () => {
    if (state.activeModule !== "stock") setModule("stock");
    reportsTab?.click();
    if (miscTab?.getAttribute("aria-selected") === "true" || nodesTab?.getAttribute("aria-selected") === "true") {
      document.querySelector('[data-stock-analysis-tab="equipamentos"]')?.click();
    }
    updateHighlight();
  });
  misc?.addEventListener("click", () => {
    if (state.activeModule !== "stock") setModule("stock");
    reportsTab?.click();
    miscTab?.click();
    updateHighlight();
  });
  nodes?.addEventListener("click", () => {
    if (!state.authUser || !DominiumAccess.has(state.authUser, "stock.analyses.view")) return;
    if (state.activeModule !== "stock") setModule("stock");
    reportsTab?.click();
    nodesTab?.click();
    updateHighlight();
  });
  reportsTab?.addEventListener("click", updateHighlight);
  inventoryTab.addEventListener("click", () => {
    setQualityAddress(false);
    updateHighlight();
  });
  qualityTab.addEventListener("click", () => {
    setQualityAddress(true);
    updateHighlight();
  });
  document.addEventListener("dominium:module-change", updateHighlight);
  document.addEventListener("dominium:stock-tab-change", updateHighlight);
  window.DominiumStockNavigation = { sync: updateHighlight, openAllCityReadOnly };
  window.addEventListener("hashchange", () => {
    if (window.location.hash === "#controle-qualidade") qualityTab.click();
      if (window.location.hash === "#estoque-diario") dailyTab?.click();
    if (window.location.hash === "#analises-estoque") reportsTab?.click();
    updateHighlight();
  });
  if (window.location.hash === "#controle-qualidade") qualityTab.click();
  if (window.location.hash === "#estoque-diario") dailyTab?.click();
  if (window.location.hash === "#analises-estoque") reportsTab?.click();
  updateHighlight();
  window.addEventListener("load", () => {
    if (state.activeModule === "stock" && state.allCities) openAllCityReadOnly();
  });
})();
