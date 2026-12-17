'use strict';

// Read-only paths that may pass from the authenticated Hostinger app
// through the private Workers VPC connector to the local Windows backend.
// Mutations have a separate exact policy below; never accept arbitrary paths.
const ROUTES = new Set([
  '/api/orders',
  '/api/toa-contracts',
  '/api/toa-live/status',
  '/api/toa-automation',
  '/api/toa-capture/lots',
  '/api/operational/contracts',
  '/api/auto-improductive-close',
  '/api/health-check',
  '/api/profiles',
  '/api/status',
  '/api/technicians',
  '/api/stock/technicians',
  '/api/monitor/snapshot',
  '/api/failures',
  '/api/intelligence',
  '/api/intelligence/report',
  '/api/intelligence/serial-audit',
  '/api/logs',
  '/api/close-report',
  '/api/stock',
  '/api/stock/serial-owner',
  '/api/serials/consult',
  '/api/disconnect-automation',
  '/api/intelligence/report.pdf',
  '/api/close-report/export.xlsx',
  '/api/toa-datalake/feed',
]);

const DETAIL_ROUTE = /^\/api\/(?:orders\/\d+\/(?:installer|material-inventory|installer-change-preview|serialized-transfer-preview)|operational\/contracts\/[0-9]+|imperium-official\/stocks(?:\/[1-9][0-9]{0,9}\/items)?)$/;

function allowedOperationalRead(method, requestTarget) {
  if (method !== 'GET' || typeof requestTarget !== 'string' ||
      requestTarget.length > 4096 || !requestTarget.startsWith('/api/') ||
      requestTarget.startsWith('//') || requestTarget.includes('#')) return false;
  let url;
  try { url = new URL(requestTarget, 'https://dominium.invalid'); } catch { return false; }
  if (url.origin !== 'https://dominium.invalid' ||
      url.pathname.includes('%') || url.pathname.includes('//')) return false;
  return ROUTES.has(url.pathname) || DETAIL_ROUTE.test(url.pathname);
}
// The live lookup is a read action transported as POST. Keep it separate
// from GET permissions and never allow connect/close routes through it.
function allowedTechnetReview(method, target) {
  return method === 'POST' && target === '/api/technet/review?profile=natal';
}
function allowedToaLookup(method, requestTarget) {
  return method === 'POST' && typeof requestTarget === 'string' &&
    /^\/api\/toa-live\/lookup\?profile=(?:natal|fortaleza|mossoro|recife)$/.test(requestTarget);
}
// Dedicated durable queue. All routes carry exactly one explicit city.
function allowedAdhesionRoute(method, target) {
  if (typeof target !== 'string') return false;
  const profile='\\?profile=(?:natal|recife|fortaleza)$';
  const base='^/api/adhesion-jobs';
  if (method==='GET') return new RegExp(base+'(?:/[a-f0-9]{32})?'+profile).test(target);
  if (method==='POST') return new RegExp(base+'(?:/[a-f0-9]{32}/(?:pause|resume|cancel|recheck))?'+profile).test(target);
  return false;
}
function validAdhesionBody(body,target) {
  if (!allowedAdhesionRoute('POST',target) || !body || typeof body!=='object' || Array.isArray(body)) return false;
  if (!target.startsWith('/api/adhesion-jobs?')) return Object.keys(body).length===0;
  return Object.keys(body).length===3 && body.profile===target.split('=')[1] &&
    /^\d{4}-\d{2}-\d{2}$/.test(String(body.date||'')) &&
    Array.isArray(body.contracts) && body.contracts.length>=1 && body.contracts.length<=300 &&
    new Set(body.contracts).size===body.contracts.length &&
    body.contracts.every(c=>typeof c==='string' && /^\d{5,18}$/.test(c));
}
function allowedOrderClose(method, requestTarget) {
  return method === 'POST' && typeof requestTarget === 'string' &&
    /^\/api\/orders\/[1-9][0-9]{0,9}\/close\?profile=(?:natal|fortaleza|mossoro|recife)$/.test(requestTarget);
}
// Dedicated route: never widen the existing official close endpoint.
const FTZ_CONTROLLER_ID=90321;
const FTZ_IMPRODUCTIVE_CODES=new Set(["101","106","107","125","206","211","305","306","312","404"]);
const FTZ_BODY_KEYS=new Set(["fortaleza_improductive","contract","toa_activity_id","num_os","code","transport","operation_source","manual_scope","approved_state_hash","scheduled_date","materials","installed_equipment","removed_equipment","city"]);
function allowedFortalezaImproductiveClose(method,target) {
  return method==="POST" && typeof target==="string" &&
    /^\/api\/fortaleza-improductive\/orders\/[1-9][0-9]{0,9}\/close\?profile=fortaleza$/.test(target);
}
function validFortalezaImproductiveBody(body,target) {
  if(!allowedFortalezaImproductiveClose("POST",target) || !body || typeof body!=="object" || Array.isArray(body) ||
    Object.keys(body).some(k=>!FTZ_BODY_KEYS.has(k)) || body.fortaleza_improductive!==true ||
    body.transport!=="datasnap" || body.operation_source!=="imperium_cache" ||
    !FTZ_IMPRODUCTIVE_CODES.has(String(body.code)) || body.city!=="FORTALEZA" ||
    !["materials","installed_equipment","removed_equipment"].every(k=>Array.isArray(body[k])&&!body[k].length) ||
    !["contract","num_os","toa_activity_id"].every(k=>/^\d{5,18}$/.test(String(body[k]||""))) ||
    !/^\d{4}-\d{2}-\d{2}$/.test(String(body.scheduled_date||"")) ||
    !/^[a-f0-9]{64}$/.test(String(body.approved_state_hash||""))) return false;
  const scope=body.manual_scope, id=target.match(/\/orders\/(\d+)\//)[1];
  return Boolean(scope && typeof scope==="object" && !Array.isArray(scope) &&
    scope.profile_key==="fortaleza" && String(scope.id_os)===id &&
    String(scope.contract)===String(body.contract) && String(scope.num_os)===String(body.num_os) &&
    scope.state_hash===body.approved_state_hash && scope.status==="EM CAMPO");
}
function validFortalezaOperator(user) {
  return Boolean(user && ["admin","controller"].includes(user.role) &&
    /^[1-9]\d{0,14}$/.test(String(user.id||"")) &&
    Number(user.imperium_identities?.fortaleza?.controller_id)===FTZ_CONTROLLER_ID);
}

function validOfficialCloseBody(body) {
  return Boolean(body && typeof body === 'object' && !Array.isArray(body) &&
    body.transport === 'official_http');
}
function closeTransportFailure() {
  return {ok:false,uncertain:true,safe_to_retry:false,error:'A resposta da baixa nao foi confirmada. Confira o relatorio e o estado da OS no Imperium antes de repetir.'};
}
// Somente GET/POST nesta rota; nenhuma outra gravacao operacional.
function allowedQualityControl(method, requestTarget) {
  return (method === 'GET' || method === 'POST') &&
    requestTarget === '/api/stock/quality-control';
}
function allowedDailyStock(method, target) {
  return (method === 'POST' && target === '/api/stock/daily') ||
    (method === 'GET' && /^\/api\/stock\/daily(?:\?id=[a-fA-F0-9-]{36})?$/.test(target));
}
// Exact operational POST routes. Never proxy arbitrary URL paths to Windows.
const OPERATIONAL_WRITES = new Set([
  '/api/orders/bulk-create',
  '/api/auto-improductive-close/toggle',
  '/api/stock/batch',
  '/api/stock/pdf/batch',
  '/api/stock/writeoff',
  '/api/toa-automation/run',
  '/api/toa-capture/analyze',
  '/api/toa-agenda/import',
  '/api/toa-live/connect',
  '/api/monitor/snapshot/clear',
  '/api/voice/synthesize',
]);
const SCOPED_WRITES = /^\/api\/orders\/[1-9][0-9]{0,9}\/(?:material-paste|move-installer|transfer-serial)\?profile=(?:natal|fortaleza|mossoro|recife)$/;
const DISCONNECT_WRITES = /^\/api\/disconnect-automation\/(?:prepare|action|claim|update)$/;
function allowedOperationalWrite(method,target) {
  if(method!=='POST' || typeof target!=='string' || target.length>512 ||
    !target.startsWith('/api/') || target.startsWith('//') ||
    target.includes('#') || target.includes('\\')) return false;
  let url;
  try {url=new URL(target,'https://dominium.invalid');}catch{return false;}
  if(url.origin!=='https://dominium.invalid'||url.pathname.includes('%')||
    url.pathname.includes('//'))return false;
  if(SCOPED_WRITES.test(target) || DISCONNECT_WRITES.test(target))return true;
  // Only OS creation uses a city-scoped POST. All other routes reject query params.
  if(url.pathname==='/api/orders/bulk-create')
    return /^\/api\/orders\/bulk-create\?profile=(?:natal|fortaleza|mossoro|recife)$/.test(target);
  if (!OPERATIONAL_WRITES.has(url.pathname)) return false;
  // The UI uses apiUrl() to append exactly one selected city.
  return url.search==='' || /^\?profile=(?:natal|fortaleza|mossoro|recife)$/.test(url.search);
}
// Backlog: exact routes, narrow query parameters, no arbitrary backend proxy.
function allowedBacklogRoute(method,target) {
  if((method!=='GET' && method!=='POST') ||
    typeof target!=='string' || target.length>512 ||
    !target.startsWith('/api/backlog/year/') ||
    target.includes('#') || target.includes('\\') || target.includes('//')) return false;
  let u;
  try {u=new URL(target,'https://dominium.invalid');} catch{return false;}
  if(u.origin!=='https://dominium.invalid' || u.pathname.includes('%'))return false;
  if(method==='POST'){
    return !u.search && new Set([
      '/api/backlog/year/start','/api/backlog/year/pause',
      '/api/backlog/year/routes','/api/backlog/year/sent'
    ]).has(u.pathname);
  }
  if(u.pathname==='/api/backlog/year/status' || u.pathname==='/api/backlog/year/sent')
    return !u.search;
  const keys=[...u.searchParams.keys()];
  if(new Set(keys).size!==keys.length)return false;
  const bounded=(key,max)=>!u.searchParams.has(key) ||
    (/^[0-9]{1,4}$/.test(u.searchParams.get(key)) &&
      Number(u.searchParams.get(key))>=1 && Number(u.searchParams.get(key))<=max);
  if(u.pathname==='/api/backlog/year/compare'){
    if(keys.some(k=>!['limit','codes'].includes(k)) || !bounded('limit',1000))return false;
    return !u.searchParams.has('codes') ||
      /^(?:[0-9]{3}(?:,[0-9]{3}){0,9})?$/.test(u.searchParams.get('codes'));
  }
  if(u.pathname==='/api/backlog/year/fora-rota'){
    if(keys.some(k=>!['limit','profile'].includes(k))||!bounded('limit',300))return false;
    return !u.searchParams.has('profile') ||
      ['natal','fortaleza','mossoro','recife'].includes(u.searchParams.get('profile'));
  }
  return false;
}

function validBulkCreateBody(value) {
  return Boolean(value && typeof value==='object' && !Array.isArray(value) &&
    value.confirmed===true && /^[A-Za-z0-9_-]{12,100}$/.test(String(value.request_id||'')) &&
    Number.isSafeInteger(value.technician_id) && value.technician_id>0 &&
    typeof value.service==='string' && value.service.length>0 && value.service.length<=120 &&
    (typeof value.contracts==='string' || Array.isArray(value.contracts)));
}
function operationTransportFailure() {
  return {ok:false,uncertain:true,safe_to_retry:false,
    error:'A resposta do Imperium nao foi confirmada. Confira a OS no sistema antes de repetir esta operacao.'};
}

module.exports = { allowedAdhesionRoute, validAdhesionBody, allowedTechnetReview, allowedOperationalRead, allowedToaLookup, allowedOrderClose,
  allowedQualityControl, allowedDailyStock, allowedOperationalWrite, validBulkCreateBody,
  allowedBacklogRoute, operationTransportFailure, validOfficialCloseBody, closeTransportFailure,
  allowedFortalezaImproductiveClose, validFortalezaImproductiveBody, validFortalezaOperator, FTZ_CONTROLLER_ID };
