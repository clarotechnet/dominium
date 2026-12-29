import { validateData, canAccess, validateClaim } from './core.mjs';
const url=Deno.env.get('SUPABASE_URL')||'';
const service=Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')||'';
const MAX_BYTES=11*1024*1024;
function json(data,status=200){return new Response(JSON.stringify(data),{status,headers:{
  'Content-Type':'application/json','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'
}});}
async function rest(path,method='GET',body=undefined){
  const r=await fetch(url+'/rest/v1/'+path,{method,headers:{apikey:service,Authorization:'Bearer '+service,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
  if(!r.ok)throw Error('Banco indisponível');
  return r.json();
}
const rpc=(name,body)=>rest('rpc/'+name,'POST',body);
Deno.serve(async req=>{
  if(req.method!=='POST')return json({ok:false,error:'Método inválido'},405);
  const key=req.headers.get('x-dominium-edge-key')||'';
  if(!service||!url||key.length<32||key.length>256)return json({ok:false,error:'Acesso negado'},403);
  try{
    if(await rpc('dominium_web_bridge_ok',{p_token:key})!==true)return json({ok:false,error:'Acesso negado'},403);
    if(Number(req.headers.get('content-length')||0)>MAX_BYTES)return json({ok:false,error:'Arquivo acima do limite'},413);
    const raw=await req.text();
    if(new TextEncoder().encode(raw).length>MAX_BYTES)return json({ok:false,error:'Arquivo acima do limite'},413);
    let b;try{b=JSON.parse(raw);}catch{return json({ok:false,error:'JSON inválido'},400);}
    const actor=Number(b?.actor_user_id),write=['put','claim'].includes(b?.action);
    if(!Number.isSafeInteger(actor)||actor<=0)return json({ok:false,error:'Acesso negado'},403);
    if(!['get','put','history','claim'].includes(b.action))return json({ok:false,error:'Ação inválida'},400);
    const [user]=await rest('dominium_profiles?select=role,status&id=eq.'+actor+'&limit=1');
    let permissions=[];
    if(user?.role==='viewer'){
      const [assigned]=await rest('dominium_access_assignments?select=profile_id&user_id=eq.'+actor+'&limit=1');
      if(assigned){
        const [profile]=await rest('dominium_access_profiles?select=permissions&id=eq.'+Number(assigned.profile_id)+'&limit=1');
        permissions=profile?.permissions||[];
      }
    }
    if(!canAccess(user,permissions,write))return json({ok:false,error:'Acesso negado'},403);
    if(b.action==='history'){
      const rows=[];
      for(let offset=0;offset<=100000;offset+=1000){
        const page=await rest('dominium_manual_sent_routes?select=profile,contract,city,bairro,epo,technician,agenda,registered_at&order=profile.asc,contract.asc&limit=1000&offset='+offset);
        if(!Array.isArray(page))throw Error('Histórico inválido');
        rows.push(...page);
        if(page.length<1000)return json({ok:true,rows});
      }
      throw Error('Histórico acima do limite');
    }
    if(b.action==='claim'){
      let rows;try{rows=validateClaim(b);}catch(e){return json({ok:false,error:e.message},400);}
      const result=await rpc('dominium_manual_sent_claim',{p_revision:b.revision,p_actor_id:actor,p_batch:b.batch_id,p_rows:rows});
      if(!result?.ok){const messages={already_registered:'Outro controlador já registrou um contrato deste lote. Gere novamente.',revision_conflict:'A base mudou. Gere novamente.',batch_conflict:'Lote divergente.',access_denied:'Acesso negado',invalid_batch:'Lote inválido'};
        return json({ok:false,error:messages[result?.error]||'Registro recusado'},result?.error==='access_denied'?403:409);}
      return json(result);
    }
    if(!write){
      const known=Number(b.known_revision);
      if(!Number.isInteger(known)||known<0)return json({ok:false,error:'Versão inválida'},400);
      const [meta]=await rest('dominium_manual_safra?select=revision,source_name,created_at&id=eq.true');
      if(!meta)return json({ok:true,revision:0});
      if(meta.revision===known)return json({ok:true,...meta});
      const [full]=await rest('dominium_manual_safra?select=revision,source_name,created_at,data&id=eq.true');
      return full?json({ok:true,...full}):json({ok:true,revision:0});
    }
    if(!Number.isInteger(b.expected_revision)||b.expected_revision<0||typeof b.source_name!=='string'||!b.source_name.trim()||b.source_name.length>200)
      return json({ok:false,error:'Versão ou origem inválida'},400);
    try{validateData(b.data);}catch(e){return json({ok:false,error:e.message},400);}
    const result=await rpc('dominium_manual_safra_put',{p_expected_revision:b.expected_revision,p_data:b.data,p_source_name:b.source_name,p_actor_id:actor});
    if(!result?.ok)return json({ok:false,error:'A base mudou. Atualize e importe novamente.',revision:result?.revision},409);
    return json(result);
  }catch{return json({ok:false,error:'Painel Manual compartilhado indisponível'},503);}
});
