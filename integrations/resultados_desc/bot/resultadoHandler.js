'use strict';
const fs = require('node:fs/promises');
const path = require('node:path');
const crypto = require('node:crypto');

const profiles = Object.freeze({mro:'mossoro', pe:'recife', ce:'fortaleza', ntl:'natal'});
const views = ['resumo','kpis','produtividade'];
const sha = b => crypto.createHash('sha256').update(b).digest('hex');
const isResultadoCommand = text => /^!resultado(?:\s+(ntl|mro|pe|ce))?$/i.test(String(text).trim());
const localDay = now => new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Fortaleza'}).format(now);
const png = b => Buffer.isBuffer(b) && b.length >= 24 && b.subarray(0,8).equals(Buffer.from('89504e470d0a1a0a','hex'));

// Use a new run directory. prepared.json is published only after every image was verified.
async function prepareResultado({command, allowed, manifest, readImage, runProfile, renderPartial, root, now=new Date(), fixture=false}) {
  if (!isResultadoCommand(command) || !allowed) return null;
  const day = localDay(now), captured = Date.parse(manifest.captured_at);
  if (manifest.version !== 1 || manifest.mode !== 'homologacao' || manifest.date !== day ||
      manifest.metrics.date !== day || (!fixture && (!Number.isFinite(captured) || localDay(captured)!==day ||
      captured>+now || +now-captured>30*60*1000))) throw Error('Captura fora da janela de 30 minutos ou sem origem confirmada');
  const routeNames = ['NTL-DMV_ADM','PWM-DMV_ADM','MRO-DMV','FTZ-DMV_ADM','JCR-DMV_ADM'];
  if (!routeNames.every(r => /^[0-9a-f]{64}$/.test(manifest.inputs[r]) && Number.isInteger(manifest.metrics.source_rows[r]))) throw Error('Captura incompleta');
  const requested = command.trim().toLowerCase().split(/\s+/)[1];
  const regions = requested ? [requested] : Object.keys(profiles);
  await fs.mkdir(root,{recursive:true});
  const dir = await fs.mkdtemp(path.join(root,day+'-'));
  const result = {date:day,mode:'homologacao',fixture,captured_at:manifest.captured_at,created_at:now.toISOString(),regions:[],errors:{}};
  for (const key of regions) {
    const city=key.toUpperCase(), profile=profiles[key];
    try {
      const data = await runProfile(profile);
      if (data?.ok!==true || data.complete!==true || data.profile!==profile || data.date!==day) throw Error('DataSnap não confirmou cidade e data');
      const pages=await renderPartial(data);
      if (!Array.isArray(pages) || pages.length!==1 || !png(pages[0])) throw Error('A parcial precisa de uma imagem completa');
      const images=[pages[0]];
      for (const view of views) {
        const entry=manifest.images[city][view], name=day+'-'+city+'-'+view+'.png';
        if (entry.name!==name) throw Error('Nome de imagem incompatível com a região');
        const image=await readImage(name);
        if (!png(image) || sha(image)!==entry.sha256) throw Error('Imagem divergente: '+view);
        images.push(image);
      }
      const entries=[];
      for (const [i,image] of images.entries()) {
        const name=city+'-'+(i+1)+'.png';
        await fs.writeFile(path.join(dir,name),image,{flag:'wx'});
        entries.push({name,sha256:sha(image)});
      }
      result.regions.push({city,profile,caption:'✨ RESULTADO DESCONEXÃO '+city+' '+day.slice(8)+'/'+day.slice(5,7)+' ✨',images:entries});
    } catch(error) {
      result.errors[city]=error.message;
    }
  }
  await fs.writeFile(path.join(dir,'prepared.json'),JSON.stringify(result,null,2),{flag:'wx'});
  return {dir,...result};
}

// The command resolves approved destinations before calling the transport.
// A durable per-day reservation blocks automatic retries after a crash or uncertain ACK.
async function deliverConfirmed({dir, ledger, approvedDestinations, connected, send, now=new Date()}) {
  const run=JSON.parse(await fs.readFile(path.join(dir,'prepared.json'),'utf8'));
  if (run.fixture || run.date!==localDay(now) || !run.regions.length || Object.keys(run.errors).length ||
      !Number.isFinite(Date.parse(run.captured_at)) || +now-Date.parse(run.captured_at)>30*60*1000 || +now<Date.parse(run.captured_at) ||
      !Number.isFinite(Date.parse(run.created_at)) || +now<Date.parse(run.created_at) ||
      +now-Date.parse(run.created_at)>30*60*1000) throw Error('Lote incompleto, vencido ou de amostra');
  const jobs=[];
  for (const r of run.regions) {
    if (profiles[r.city.toLowerCase()]!==r.profile || r.images.length!==4) throw Error('Região inválida');
    const targets=approvedDestinations?.[r.profile];
    if (!Array.isArray(targets) || !targets.length || !targets.every(t=>typeof t==='string' && t.endsWith('@g.us'))) throw Error('Grupo sem confirmação');
    const images=[];
    for (const [i,entry] of r.images.entries()) {
      if(entry.name!==r.city+'-'+(i+1)+'.png') throw Error('Sequência divergente');
      const image=await fs.readFile(path.join(dir,entry.name));
      if (!png(image) || sha(image)!==entry.sha256) throw Error('Imagem alterada');
      images.push(image);
    }
    for (const dest of new Set(targets)) jobs.push({r,dest,images});
  }
  for (const {r,dest,images} of jobs) {
    const base=path.join(ledger,run.date,r.city,sha(dest));
    await fs.mkdir(base,{recursive:true});
    for (const [i,image] of images.entries()) {
      const marker=path.join(base,String(i+1));
      try {
        const ack=JSON.parse(await fs.readFile(marker+'.ack','utf8'));
        if (ack.sha256!==sha(image)) throw Error('Lote já iniciado com outra captura');
        continue;
      } catch(e) {if(e.code!=='ENOENT') throw e;}
      if (!(await connected())) throw Error('WhatsApp desconectado');
      try {await fs.writeFile(marker,sha(image),{flag:'wx'});}
      catch(e){if(e.code==='EEXIST') throw Error('Envio em andamento ou sem confirmação; conferir no grupo');throw e;}
      const reply=await send(dest,{image,mimetype:'image/png',...(i===0?{caption:r.caption}:{})});
      if (!reply?.key?.id) throw Error('WhatsApp sem confirmação; conferir no grupo');
      await fs.writeFile(marker+'.ack',JSON.stringify({id:reply.key.id,sha256:sha(image)}),{flag:'wx'});
    }
  }
}
module.exports={prepareResultado,deliverConfirmed,isResultadoCommand,localDay};
