"use strict";

const { allowedStockAnalysisRoute } = require("./stock-analysis-policy");
const { allowedConfrontRoute } = require("./confront-policy");
const { allowedAtlasQueryRoute } = require("./atlas-query-policy");
const { allowedRoute: allowedDescRoute } = require("./disconnection-policy");
const { allowedBacklogRoute } = require("./operational-policy");

const exact = (path, ...routes) => routes.includes(path);
const pathStarts = (path, prefix) => path === prefix || path.startsWith(prefix + "/");
function hasDescRoute(method, target) {
  try { return Boolean(allowedDescRoute(method,target)); }
  catch { return false; }
}

const permissions = Object.freeze({
  "overview.view": "Visão geral e todas as operações",
  "orders.view": "Consultar ordens de serviço",
  "orders.create": "Criar ordens de serviço",
  "orders.close": "Baixar ordens de serviço",
  "orders.control": "Controle de baixas",
  "imports.manage": "Importar CSV e consultar importações",
  "desc.view": "Consultar Desconexão e Visão Claro",
  "desc.operate": "Executar ações de Desconexão",
  "backlog.view": "Consultar Análise Backlog e Fora de Rota",
  "backlog.operate": "Executar e atualizar Análise Backlog",
  "stock.inventory.view": "Consultar estoque por técnico e gerar PDF",
  "stock.inventory.write": "Dar baixa no estoque por técnico",
  "stock.serials.view": "Consultar seriais",
  "stock.quality.view": "Consultar Controle de Qualidade",
  "stock.quality.write": "Editar Controle de Qualidade",
  "stock.daily.view": "Consultar Estoque Diário",
  "stock.daily.write": "Importar Estoque Diário",
  "stock.analyses.view": "Consultar Análises e Relatórios do estoque",
  "stock.analyses.run": "Gerar, importar e salvar análises do estoque",
  "stock.atlas.view": "Consultar Query | Atlas",
  "stock.atlas.run": "Executar consultas Query | Atlas",
  "reports.orders": "Exportar Relatórios de OS",
  "reports.commissions": "Exportar Relatórios de Comissão",
  "reports.closes": "Consultar e exportar Relatório de baixas",
  "technicians.view": "Consultar cadastro de técnicos",
  "intelligence.view": "Consultar Central inteligente",
  "database.view": "Consultar base operacional",
  "history.view": "Consultar histórico operacional",
});

const prerequisites = Object.freeze({
  "orders.close":["orders.view"],
  "orders.control":["orders.view"],
  "desc.operate":["desc.view"],
  "backlog.operate":["backlog.view"],
  "stock.inventory.write":["stock.inventory.view"],
  "stock.quality.write":["stock.quality.view"],
  "stock.daily.write":["stock.daily.view"],
  "stock.analyses.run":["stock.analyses.view"],
  "stock.atlas.run":["stock.atlas.view"],
});

function normalizedPermissions(value) {
  if (!Array.isArray(value) || value.length > Object.keys(permissions).length ||
      value.some(code => typeof code !== "string" || !Object.hasOwn(permissions, code))) return null;
  const result = new Set(value);
  for (const code of value) for (const needed of prerequisites[code] || []) result.add(needed);
  return [...result].sort();
}

function allowedManagedRoute(method, path, body, granted, target = path) {
  if (!Array.isArray(granted) || typeof path !== "string" ||
      !/^\/api\/(?:[a-z0-9_.-]+\/)*[a-z0-9_.-]+$/.test(path) ||
      path.split("/").some(part => part === "." || part === "..")) return false;
  const has = (...codes) => codes.some(code => granted.includes(code));
  if (method === "HEAD") return false; // HEAD shortcuts must not resolve to a different handler.
  if (method === "GET") {
    if (exact(path, "/api/profiles", "/api/status")) return true;
    if (path === "/api/orders") return has("orders.view", "overview.view", "database.view");
    if (path === "/api/technicians") return has("technicians.view", "orders.create", "orders.close");
    if (/^\/api\/orders\/\d+\/(?:installer|material-inventory|installer-change-preview|serialized-transfer-preview)$/.test(path)) return has("orders.close");
    if (exact(path, "/api/toa-automation", "/api/auto-improductive-close")) return has("overview.view", "orders.control", "imports.manage");
    if (exact(path, "/api/toa-live/status", "/api/toa-contracts")) return has("overview.view", "orders.view", "orders.control", "backlog.view");
    if (path === "/api/monitor/snapshot") return has("overview.view", "orders.control");
    if (path === "/api/toa-datalake/feed" || pathStarts(path,"/api/operational/contracts")) return has("database.view", "orders.view");
    if (path === "/api/import-targets") return has("imports.manage");
    if (exact(path,"/api/logs","/api/failures","/api/import-history")) return has("history.view", "imports.manage");
    if (pathStarts(path,"/api/intelligence") || path === "/api/health-check") return has("intelligence.view", "overview.view");
    if (hasDescRoute(method,target) || path === "/api/disconnect-automation") return has("desc.view");
    if (allowedBacklogRoute(method,target) || exact(path,"/api/fora-rota/state","/api/fora-rota/manual")) return has("backlog.view");
    if (exact(path,"/api/stock","/api/stock/technicians") ||
        /^\/api\/imperium-official\/stocks(?:\/\d+\/items)?$/.test(path)) return has("stock.inventory.view", "orders.create");
    if (exact(path,"/api/serials/consult","/api/stock/serial-owner")) return has("stock.serials.view","stock.inventory.view");
    if (path === "/api/stock/quality-control") return has("stock.quality.view");
    if (path === "/api/stock/daily") return has("stock.daily.view");
    if (allowedStockAnalysisRoute(method,target)) {
      return path === "/api/stock/analyses/material-audit" ? has("stock.daily.view") : has("stock.analyses.view");
    }
    if (allowedConfrontRoute(method,target) || allowedAtlasQueryRoute(method,target)) return has("stock.atlas.view");
    if (path === "/api/order-reports/export.xlsx") return has("reports.orders");
    if (path === "/api/commission-reports/export.xlsx") return has("reports.commissions");
    if (path === "/api/close-report") {
      // Live tracking exposes the executor queue, not just close receipts.
      const query = new URLSearchParams(String(target).split("?").slice(1).join("?"));
      if (query.has("live")) return has("orders.control");
    }
    if (exact(path,"/api/close-report","/api/close-report/export.xlsx")) return has("reports.closes", "orders.control");
  }
  if (method !== "POST") return false;
  if (exact(path,"/api/stock/pdf/batch","/api/stock/batch")) return has("stock.inventory.view");
  if (path === "/api/stock/writeoff") return has("stock.inventory.write");
  if (path === "/api/stock/quality-control") return has("stock.quality.write");
  if (path === "/api/stock/daily" || exact(path,"/api/stock/analyses/material-audit/capture","/api/stock/analyses/material-audit/verify")) return has("stock.daily.write");
  if (allowedStockAnalysisRoute(method,target)) return has("stock.analyses.run");
  if (allowedConfrontRoute(method,target) || allowedAtlasQueryRoute(method,target)) return has("stock.atlas.run");
  if (path === "/api/orders/bulk-create") return has("orders.create");
  if (/^\/api\/(?:fortaleza-improductive\/)?orders\/\d+\/(?:close|material-paste|move-installer|transfer-serial)$/.test(path)) return has("orders.close");
  if (path === "/api/toa-live/lookup") return has("orders.view", "orders.close", "desc.operate");
  if (exact(path,"/api/imports/preview","/api/imports/commit","/api/toa-automation/run","/api/toa-agenda/import","/api/toa-capture/analyze")) return has("imports.manage");
  if (exact(path,"/api/auto-improductive-close/toggle","/api/monitor/snapshot/clear")) return has("orders.control");
  if (hasDescRoute(method,target) || /^\/api\/disconnect-automation\/(?:prepare|action|claim|update)$/.test(path)) return has("desc.operate");
  if (allowedBacklogRoute(method,target)) return has("backlog.operate");
  if (path === "/api/fora-rota/manual") return has("backlog.operate");
  if (path === "/api/fora-rota/state") return body?.action === "get_all" ? has("backlog.view") : has("backlog.operate");
  return false;
}

module.exports = {permissions, prerequisites, normalizedPermissions, allowedManagedRoute};
