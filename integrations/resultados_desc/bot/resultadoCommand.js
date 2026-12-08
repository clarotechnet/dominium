'use strict';
const fs = require('node:fs/promises');
const path = require('node:path');
const {prepareResultado, deliverConfirmed, localDay} = require('./resultadoHandler');
const {parseCommand,isTestGroup,deliveryTargets} = require('./dispatch');
const {runDataSnap} = require('./parcialHandler');
const {renderParcialPngPages} = require('./parcialImageRenderer');
const {DESTINATIONS} = require('./eparcialHandler');
const {currentCapture,collectOnDemand}=require('./capture');
let running = false;
const isResultadoCommand = value => Boolean(parseCommand(value));

function errorNotice(error) {
  if(error?.code===75 || String(error?.message||'').includes('IMPORT_BUSY_TIMEOUT'))
    return 'A importacao do TOA continuou ocupada por 5 minutos. Nenhuma nova imagem foi enviada. Tente novamente quando finalizar.';
  if(String(error?.message||'').includes('aguarda homologa'))
    return 'O envio oficial ainda aguarda homologacao. Use testedesc no grupo de teste.';
  return 'Nao foi possivel concluir o resultado DESC. Se houve envio parcial, confira o grupo antes de repetir. O erro foi registrado no servidor.';
}

async function handleResultado({command,allowed,chatId,sock,notify}) {
  const parsed=parseCommand(command);
  if (!parsed || (parsed.name==='testedesc' ? !isTestGroup(chatId) : !allowed)) return null;
  const tell=async text=>{
    if(typeof notify==='function') {
      try {await notify(text);} catch(e) {console.error('[RESULTADO DESC] aviso indisponivel:',e.name);}
    }
  };
  if (running) {
    await tell('Ja existe uma preparacao de resultados em andamento. Nao vou iniciar outra coleta.');
    return null;
  }
  running=true;
  try {
    const root=process.env.DOMINIUM_RESULTADOS_DESC;
    if (!root || !path.isAbsolute(root)) throw Error('Diretório de resultados não configurado');
    let now=new Date(); const day=localDay(now);
    const preview=parsed.name==='resultado';
    let targets;
    if (!preview) targets=await deliveryTargets(parsed,{
      chatId,sock,existing:DESTINATIONS,productionReady:process.env.DOMINIUM_EDESC_HOMOLOGADO==='1'
    });
    const scope=parsed.revision ? path.join('testedesc','revisoes',parsed.revision) : parsed.name;
    const pointer=path.join(root,'distribuicao',day,scope,parsed.region||'todas','lote.json');
    let prepared;
    if (!preview) {
      try {
        const saved=JSON.parse(await fs.readFile(pointer,'utf8'));
        const dir=path.join(root,'previas',path.basename(saved));
        prepared={...JSON.parse(await fs.readFile(path.join(dir,'prepared.json'),'utf8')),dir};
      } catch(error) {if (error.code!=='ENOENT') throw error;}
    }
    if (!prepared) {
      await tell('Preparando resultado DESC. Se o TOA estiver importando, a coleta aguarda uma janela livre por ate 5 minutos.');
      await collectOnDemand(root);
      now=new Date();
      if(localDay(now)!==day) throw Error('Data mudou durante a coleta');
      const capture=await currentCapture(root,day);
      if (parsed.revision && capture.manifest.visual_revision!==parsed.revision)
        throw Error('Captura sem a revisao visual solicitada');
      prepared=await prepareResultado({command:'!resultado'+(parsed.region?' '+parsed.region:''),
        allowed:true,...capture,now,runProfile:runDataSnap,renderPartial:renderParcialPngPages,
        root:path.join(root,'previas')});
      if (Object.keys(prepared.errors).length) {
        await tell('Resultado incompleto nas regioes '+Object.keys(prepared.errors).join(', ')+'. Nenhuma imagem foi enviada.');
        return prepared;
      }
      if (preview) {
        await tell('Previa DESC gerada com '+prepared.regions.reduce((n,r)=>n+r.images.length,0)+' imagens. Nenhum envio operacional.');
        return prepared;
      }
      await fs.mkdir(path.dirname(pointer),{recursive:true});
      await fs.writeFile(pointer,JSON.stringify(path.basename(prepared.dir)),{flag:'wx'});
    }
    const send=async (target,body)=>{
      if (parsed.name==='testedesc') {
        if (!isTestGroup(target)) throw Error('Destino de teste divergente');
        if(body.caption) body={...body,caption:'🧪 TESTE\n'+body.caption};
      }
      return sock.sendMessage(target,body);
    };
    await deliverConfirmed({dir:prepared.dir,ledger:path.join(root,'envios',scope),
      approvedDestinations:targets,connected:()=>Boolean(sock?.user && sock?.ws?.isOpen),send});
    return prepared;
  } catch(error) {
    await tell(errorNotice(error));
    throw error;
  } finally {running=false;}
}
module.exports={handleResultado,isResultadoCommand,errorNotice};
