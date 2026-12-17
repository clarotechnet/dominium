import policy from '../../deploy/hostinger-web/import-policy.js';
import descPolicy from '../../deploy/hostinger-web/disconnection-policy.js';
import operationalPolicy from '../../deploy/hostinger-web/operational-policy.js';
import confrontPolicy from '../../deploy/hostinger-web/confront-policy.js';
import atlasPolicy from '../../deploy/hostinger-web/atlas-query-policy.js';
import stockAnalysisPolicy from '../../deploy/hostinger-web/stock-analysis-policy.js';
import orderReportPolicy from '../../deploy/hostinger-web/order-report-policy.js';
import commissionReportPolicy from '../../deploy/hostinger-web/commission-report-policy.js';
const {allowedImportRoute, MAX_IMPORT_BYTES} = policy;
const {allowedAdhesionRoute,validAdhesionBody,allowedTechnetReview,allowedOperationalRead,allowedToaLookup,allowedOrderClose,allowedQualityControl,allowedDailyStock,allowedOperationalWrite,validBulkCreateBody,operationTransportFailure,validOfficialCloseBody,closeTransportFailure,allowedFortalezaImproductiveClose,validFortalezaImproductiveBody,FTZ_CONTROLLER_ID} = operationalPolicy;
const {allowedConfrontRoute} = confrontPolicy;
const {allowedAtlasQueryRoute} = atlasPolicy;
const {allowedStockAnalysisRoute} = stockAnalysisPolicy;
const {allowedOrderReport} = orderReportPolicy;
const {allowedCommissionReport} = commissionReportPolicy;
function json(status, error) {
  return Response.json({ok:false,error},{status,headers:{'cache-control':'no-store','x-content-type-options':'nosniff'}});
}
async function authorized(request, token) {
  if (!/^[A-Za-z0-9_-]{43,128}$/.test(String(token||''))) return false;
  const hash=async value=>new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(value)));
  const [a,b]=await Promise.all([hash(request.headers.get('authorization')||''),hash('Bearer '+token)]);
  let diff=0;for(let i=0;i<a.length;i++)diff|=a[i]^b[i];return diff===0;
}
export default {
  async fetch(request,env) {
    if (!await authorized(request,env.IMPORT_TOKEN)) return json(401,'Conexão interna não autorizada');
    const url=new URL(request.url);
    const desc=url.pathname.startsWith('/api/disconnection/');
    const officialStock=/^\/api\/imperium-official\/stocks(?:\/[1-9][0-9]{0,9}\/items)?$/.test(url.pathname);
    const serialConsult=url.pathname==='/api/serials/consult';
    const confrontation=allowedConfrontRoute(request.method,url.pathname+url.search);
    const query=allowedAtlasQueryRoute(request.method,url.pathname+url.search);
    const analysis=allowedStockAnalysisRoute(request.method,url.pathname+url.search);
    const reports=allowedOrderReport(request.method,url.pathname+url.search) ||
      allowedCommissionReport(request.method,url.pathname+url.search);
    const monitor=request.method==='GET' && url.pathname==='/api/monitor/snapshot';
    const operational=allowedOperationalRead(request.method,url.pathname+url.search);
    const technetReview=allowedTechnetReview(request.method,url.pathname+url.search);
    const toaLookup=allowedToaLookup(request.method,url.pathname+url.search);
    const quality=allowedQualityControl(request.method,url.pathname+url.search);
    const daily=allowedDailyStock(request.method,url.pathname+url.search);
    const ftzClose=allowedFortalezaImproductiveClose(request.method,url.pathname+url.search);
    const orderClose=ftzClose || allowedOrderClose(request.method,url.pathname+url.search);
    const operationalWrite=allowedOperationalWrite(request.method,url.pathname+url.search);
    const bulkCreate=url.pathname==='/api/orders/bulk-create' && operationalWrite;
    const adhesion=allowedAdhesionRoute(request.method,url.pathname+url.search);
    const role=request.headers.get('x-dominium-role');
    if (!(((operational && !officialStock && !serialConsult && !confrontation && !query && !analysis && !reports && !toaLookup) || ((quality || daily || analysis) && request.method==='GET')) ? ['admin','controller','viewer'] : ['admin','controller']).includes(role) ||
        !request.headers.get('x-dominium-actor')) return json(403,'Operador não identificado');
    if(adhesion && !/^[1-9][0-9]{0,14}$/.test(request.headers.get('x-dominium-operator-id')||''))return json(403,'Operador de adesao nao identificado');
    if(ftzClose && (!/^[1-9]\d{0,14}$/.test(request.headers.get('x-dominium-operator-id')||'') || request.headers.get('x-dominium-controller-id')!==String(FTZ_CONTROLLER_ID))) return json(403,'Identidade Imperium de Fortaleza nao validada');
    let route;
    try {route=(operational || confrontation || query || analysis || reports || technetReview || toaLookup || orderClose || operationalWrite || quality || daily || adhesion) ? url.pathname+url.search : (desc ? descPolicy.allowedRoute : allowedImportRoute)(request.method,url.pathname+url.search);}
    catch {return json(404,'Rota não permitida');}
    const headers=new Headers({Accept:'application/json','X-Dominium-Actor':request.headers.get('x-dominium-actor')});
    if(desc || officialStock || serialConsult || confrontation || query || analysis || reports || quality || daily || monitor || technetReview)headers.set('Authorization',request.headers.get('authorization'));
    if(desc || officialStock || serialConsult || confrontation || query || analysis || reports || quality || daily || monitor || technetReview)headers.set('X-Dominium-Role',role);
    if(adhesion){
      headers.set('Authorization',request.headers.get('authorization'));
      headers.set('X-Dominium-Role',role);
      headers.set('X-Dominium-Operator-Id',request.headers.get('x-dominium-operator-id'));
    }
    if(ftzClose){
      headers.set('Authorization',request.headers.get('authorization'));
      headers.set('X-Dominium-Role',role);
      headers.set('X-Dominium-Operator-Id',request.headers.get('x-dominium-operator-id'));
      headers.set('X-Dominium-Controller-Id',String(FTZ_CONTROLLER_ID));
    }
    let body;
    if (request.method==='POST') {
      if (!request.headers.get('content-type')?.toLowerCase().startsWith('application/json')) return json(415,'Envie JSON');
      const maxBytes=adhesion ? 16*1024 : technetReview ? 8192 : url.pathname==='/api/toa-agenda/import' ? 24*1024*1024 :
        operationalWrite ? 256*1024 :
        (analysis && ['/api/stock/analyses/daily/import','/api/stock/analyses/misc/missing','/api/stock/analyses/misc/excess'].includes(url.pathname)) ? 5*1024*1024 :
        (desc || confrontation || query || analysis || reports || technetReview || toaLookup || orderClose || quality || daily) ? 64*1024 : MAX_IMPORT_BYTES;
      if (Number(request.headers.get('content-length')||0)>maxBytes) return json(413,'Arquivo acima do limite');
      body=await request.arrayBuffer();
      if(body.byteLength>maxBytes)return json(413,'Arquivo acima do limite');
      if(adhesion){
        let payload;
        try {payload=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(body));}
        catch {return json(400,'JSON de fila invalido');}
        if(!validAdhesionBody(payload,url.pathname+url.search))return json(400,'Escopo de fila invalido');
      }
      if(orderClose){
        let payload;
        try {payload=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(body));}
        catch {return json(400,'Corpo JSON invalido');}
        if(ftzClose ? !validFortalezaImproductiveBody(payload,url.pathname+url.search) : !validOfficialCloseBody(payload))return json(400,'Canal ou escopo de baixa invalido');
      }
      if(bulkCreate) {
        let payload;
        try {payload=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(body));}
        catch {return json(400,'JSON de criacao invalido');}
        if(!validBulkCreateBody(payload))return json(400,'Criacao exige confirmacao e identificador unico');
      }
      headers.set('Content-Type','application/json');
    }
    try {
      const service=(ftzClose || desc || officialStock || serialConsult || confrontation || query || analysis || reports || quality || daily || monitor || technetReview) ? env.DESC_SERVICE : env.IMPORT_SERVICE;
      const origin=(ftzClose || desc || officialStock || serialConsult || confrontation || query || analysis || reports || quality || daily || monitor || technetReview) ? 'http://127.0.0.1:8793' : 'http://127.0.0.1:8765';
      const upstream=await service.fetch(new Request(origin+route,
        {method:request.method,headers,body,redirect:'manual'}));
      if (adhesion && upstream.status>=300 && upstream.status<400) return json(502,'Ponte da fila indisponivel; consulte a lista antes de repetir');
      if (upstream.status>=300 && upstream.status<400) return (orderClose || operationalWrite)
        ? Response.json(orderClose ? closeTransportFailure() : operationTransportFailure(),{status:502,headers:{'cache-control':'no-store'}})
        : json(502,'Redirecionamento interno bloqueado');
      return new Response(upstream.body,{status:upstream.status,headers:{
        'Content-Type':upstream.headers.get('content-type')||'application/json',
        ...(upstream.headers.has('content-disposition') ? {'Content-Disposition':upstream.headers.get('content-disposition')} : {}),
        'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Dominium-Backend':'private-import-bridge'}});
    } catch {if(adhesion) return json(502,'Ponte da fila indisponivel; consulte a lista antes de repetir');
      return (orderClose || operationalWrite)
      ? Response.json(orderClose ? closeTransportFailure() : operationTransportFailure(),{status:502,headers:{'cache-control':'no-store'}})
      : json(502,'Servidor operacional indisponível; não repita uma importação sem conferir o histórico');}
  }
};
