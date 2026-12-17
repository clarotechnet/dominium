'use strict';
const fs=require('node:fs');
const path=require('node:path');
const crypto=require('node:crypto');
const {allowedAdhesionRoute,validAdhesionBody}=require('./operational-policy');
const ORIGIN='https://dominium-import-bridge.daltonsymey1904.workers.dev';
function readConnection(){
  const filename=path.join(__dirname,'.desc-review-connection.json');
  const stored=fs.existsSync(filename)?JSON.parse(fs.readFileSync(filename,'utf8')):{};
  return {token:process.env.DOMINIUM_DESC_REVIEW_TOKEN||stored.token};
}
function createAdhesionMiddleware({connection=readConnection,fetchImpl=fetch}={}){
  return async(req,res)=>{
    res.set('cache-control','no-store');
    const session=req.dominiumSession;
    // Do not use a viewer's promoted transport role for durable writes.
    const user=session?.user;
    if(!user)return res.status(401).json({ok:false,error:'Entre no DOMINIUM'});
    if(!['admin','controller'].includes(user.role)||!/^([1-9][0-9]{0,14})$/.test(String(user.id||'')))
      return res.status(403).json({ok:false,error:'Fila exige operador ativo'});
    if(!allowedAdhesionRoute(req.method,req.originalUrl))
      return res.status(404).json({ok:false,error:'Rota ou cidade invalida'});
    let body;
    if(req.method==='POST'){
      const csrf=String(req.headers['x-csrf-token']||'');
      if(!csrf||crypto.createHash('sha256').update(csrf).digest('hex')!==session.csrf_hash)
        return res.status(403).json({ok:false,error:'Sessao invalida'});
      if(!String(req.headers['content-type']||'').toLowerCase().startsWith('application/json'))
        return res.status(415).json({ok:false,error:'Envie JSON'});
      if(!validAdhesionBody(req.body,req.originalUrl))
        return res.status(400).json({ok:false,error:'Escopo de fila invalido'});
      body=JSON.stringify(req.body);
      if(Buffer.byteLength(body)>16*1024)return res.status(413).json({ok:false,error:'Lote acima do limite'});
    }
    let sent=false;
    try{
      const {token}=connection();
      if(!/^[A-Za-z0-9_-]{43,128}$/.test(String(token||'')))throw Error('queue_connection_missing');
      sent=true;
      const response=await fetchImpl(ORIGIN+req.originalUrl,{method:req.method,body,redirect:'manual',
        signal:AbortSignal.timeout(15000),headers:{authorization:'Bearer '+token,accept:'application/json',
          'x-dominium-actor':'user-'+String(user.id),'x-dominium-operator-id':String(user.id),
          'x-dominium-role':user.role,...(body!==undefined?{'content-type':'application/json'}:{})}});
      if(response.status>=300&&response.status<400)throw Error('redirect');
      const raw=await response.text();
      if(Buffer.byteLength(raw)>16*1024*1024)throw Error('queue_result_limit');
      const data=JSON.parse(raw);
      if(!data||typeof data!=='object'||Array.isArray(data)||typeof data.ok!=='boolean')throw Error('bad_queue_result');
      return res.status(response.status).json(data);
    }catch{
      return res.status(502).json({ok:false,uncertain:sent&&req.method==='POST',safe_to_retry:false,
        error:'Ponte da fila indisponivel. Atualize a lista; nao repita a solicitacao sem conferir.'});
    }
  };
}
module.exports={createAdhesionMiddleware};
