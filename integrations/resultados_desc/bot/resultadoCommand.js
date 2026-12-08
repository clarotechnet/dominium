'use strict';
const fs = require('node:fs/promises');
const path = require('node:path');
const {prepareResultado, deliverConfirmed, localDay} = require('./resultadoHandler');
const {parseCommand,isTestGroup,deliveryTargets} = require('./dispatch');
const {runDataSnap} = require('./parcialHandler');
const {renderParcialPngPages} = require('./parcialImageRenderer');
const {DESTINATIONS} = require('./eparcialHandler');
let running = false;
const isResultadoCommand = value => Boolean(parseCommand(value));

async function currentCapture(root,day) {
  const today = path.join(root,'capturas',day);
  const entries = await fs.readdir(today,{withFileTypes:true});
  const latest = entries.filter(e=>e.isDirectory() && /^\d{12}-[0-9a-f]{32}(?:\.partial)?$/.test(e.name))
    .map(e=>e.name).sort().at(-1);
  if (entries.some(e=>e.name==='captura.lock') || !latest || latest.endsWith('.partial')) {
    throw Error('Última captura incompleta');
  }
  const folder = path.join(today,latest,'relatorio');
  const manifest = JSON.parse(await fs.readFile(path.join(folder,'resultado.json'),'utf8'));
  return {manifest,readImage:name=>fs.readFile(path.join(folder,name))};
}

async function handleResultado({command,allowed,chatId,sock}) {
  const parsed=parseCommand(command);
  if (!parsed || (parsed.name==='testedesc' ? !isTestGroup(chatId) : !allowed)) return null;
  if (running) throw Error('Já existe uma preparação de resultados em andamento');
  running=true;
  try {
    const root=process.env.DOMINIUM_RESULTADOS_DESC;
    if (!root || !path.isAbsolute(root)) throw Error('Diretório de resultados não configurado');
    const now=new Date(), day=localDay(now);
    const preview=parsed.name==='resultado';
    let targets;
    if (!preview) targets=await deliveryTargets(parsed,{
      chatId,sock,existing:DESTINATIONS,productionReady:process.env.DOMINIUM_EDESC_HOMOLOGADO==='1'
    });
    const pointer=path.join(root,'distribuicao',day,parsed.name,parsed.region||'todas','lote.json');
    let prepared;
    if (!preview) {
      try {
        const saved=JSON.parse(await fs.readFile(pointer,'utf8'));
        const dir=path.join(root,'previas',path.basename(saved));
        prepared={...JSON.parse(await fs.readFile(path.join(dir,'prepared.json'),'utf8')),dir};
      } catch(error) {if (error.code!=='ENOENT') throw error;}
    }
    if (!prepared) {
      const capture=await currentCapture(root,day);
      prepared=await prepareResultado({command:'!resultado'+(parsed.region?' '+parsed.region:''),
        allowed:true,...capture,now,runProfile:runDataSnap,renderPartial:renderParcialPngPages,
        root:path.join(root,'previas')});
      if (preview || Object.keys(prepared.errors).length) return prepared;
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
    await deliverConfirmed({dir:prepared.dir,ledger:path.join(root,'envios',parsed.name),
      approvedDestinations:targets,connected:()=>Boolean(sock?.user && sock?.ws?.isOpen),send});
    return prepared;
  } finally {running=false;}
}
module.exports={handleResultado,isResultadoCommand};
