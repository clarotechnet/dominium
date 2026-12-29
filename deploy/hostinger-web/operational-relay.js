'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { allowedTechnetReview, allowedOperationalRead, allowedToaLookup, allowedQualityControl, allowedDailyStock, allowedOperationalWrite } = require('./operational-policy');
const { allowedConfrontRoute } = require('./confront-policy');
const {allowedAtlasQueryRoute}=require('./atlas-query-policy');
const {allowedStockAnalysisRoute}=require('./stock-analysis-policy');
const {allowedOrderReport}=require('./order-report-policy');
const {allowedCommissionReport}=require('./commission-report-policy');

const WORKER_ORIGIN = 'https://dominium-import-bridge.daltonsymey1904.workers.dev';
function readPrivateConnection() {
  const filename = path.join(__dirname, '.desc-review-connection.json');
  const stored = fs.existsSync(filename) ? JSON.parse(fs.readFileSync(filename, 'utf8')) : {};
  return { token: process.env.DOMINIUM_DESC_REVIEW_TOKEN || stored.token };
}

async function fetchScheduledOrders(profile, date, connection = readPrivateConnection, fetcher = fetch) {
  const { token } = connection();
  if (!/^[A-Za-z0-9_-]{43,128}$/.test(String(token || ""))) {
    throw new Error("operational_private_relay_not_configured");
  }
  // The ordinary field-list route can return a stale cache while a close is
  // holding the operation gate. Ask for a fresh read through the fair gate;
  // unlike the adhesion-only snapshot route, this also refreshes the panel's
  // authoritative order cache used by manual operations.
  const query = new URLSearchParams({ profile, date, status: "field", service_type: "all", wait_for_fresh: "1" });
  const response = await fetcher(WORKER_ORIGIN + "/api/orders?" + query, {
    headers: {
      authorization: "Bearer " + token,
      "x-dominium-role": "viewer",
      "x-dominium-actor": "dominium-rotina-ordens",
      accept: "application/json",
    },
    redirect: "error",
    signal: AbortSignal.timeout(65_000),
  });
  if (!response.ok) throw new Error("operational_read_http_" + response.status);
  const payload = await response.json();
  if (payload?.source !== "imperium_v16" || payload.stale !== false) {
    throw new Error("operational_read_not_confirmed_official");
  }
  return payload;
}

function resolveOperationalRead(req, connection = readPrivateConnection) {
  const report = allowedOrderReport(req.method, req.originalUrl) ||
    allowedCommissionReport(req.method, req.originalUrl);
  const confrontation = report || allowedConfrontRoute(req.method, req.originalUrl) ||
    allowedAtlasQueryRoute(req.method, req.originalUrl) ||
    allowedStockAnalysisRoute(req.method, req.originalUrl);
  const toaLookup = allowedToaLookup(req.method, req.originalUrl);
  const technetReview = allowedTechnetReview(req.method, req.originalUrl);
  const quality = allowedQualityControl(req.method, req.originalUrl);
  const daily = allowedDailyStock(req.method, req.originalUrl);
  const write = allowedOperationalWrite(req.method, req.originalUrl);
  if (!confrontation && !technetReview && !toaLookup && !quality && !daily && !allowedOperationalRead(req.method, req.originalUrl) && !allowedOperationalWrite(req.method,req.originalUrl)) return null;
  const analysisRead=allowedStockAnalysisRoute(req.method,req.originalUrl) && req.method==='GET';
  if (!req.dominiumSession || (((confrontation && !analysisRead) || technetReview || toaLookup || ((quality || daily) && req.method === 'POST') || write)
    ? !['admin','controller'].includes(req.dominiumUser?.role)
    : !['admin','controller','viewer'].includes(req.dominiumUser?.role))) {
    throw new Error('operational_session_required');
  }
  const actor = confrontation
    ? ('user-' + String(req.dominiumUser.id || ''))
    : String(req.dominiumUser.display_name || req.dominiumUser.username || req.dominiumUser.id || '').slice(0,100);
  const { token } = connection();
  if (!actor || !/^[A-Za-z0-9_-]{43,128}$/.test(String(token || ''))) {
    throw new Error('operational_private_relay_not_configured');
  }
  return {
    url: WORKER_ORIGIN + req.originalUrl,
    headers: {
      authorization: 'Bearer ' + token,
      'x-dominium-role': req.dominiumUser.role,
      'x-dominium-actor': encodeURIComponent(actor),
    },
  };
}
// A proxy POST body must retain its media type across Hostinger -> Worker.
// Do not forward browser CSRF/cookie; preserve only the safe JSON media type
// for explicit allowlisted jobs routes.
function restorePrivateJsonContentType(req, headers, body) {
  if (!headers || !req || req.method !== 'POST' || body === undefined) return;
  const url=String(req.originalUrl||'');
  if (!allowedConfrontRoute('POST',url) && !allowedAtlasQueryRoute('POST',url) && !allowedStockAnalysisRoute('POST',url) &&
      !allowedTechnetReview('POST',url) && !allowedToaLookup('POST',url) && !allowedQualityControl('POST',url) && !allowedDailyStock('POST',url) && !allowedOperationalWrite('POST',url)) return;
  const original=String(req.headers?.['content-type']||'').toLowerCase();
  if (!original.startsWith('application/json')) return;
  headers['content-type']='application/json';
}
async function toaLookupFailure(upstream) {
  if (upstream?.status === 502) {
    const payload = await upstream.json().catch(() => null);
    if (payload?.ok === false && payload.error === 'TOA secundario nao localizado') {
      return { ok: false, error: 'TOA secundario nao localizado' };
    }
  }
  return { ok: false, error: 'Consulta ao TOA indisponivel. Nenhuma baixa foi enviada nesta tentativa.' };
}
module.exports = { fetchScheduledOrders, resolveOperationalRead, restorePrivateJsonContentType, toaLookupFailure };
