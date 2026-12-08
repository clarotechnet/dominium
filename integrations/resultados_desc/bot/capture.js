'use strict';
const fs=require('node:fs/promises');
const path=require('node:path');
const crypto=require('node:crypto');
const {execFile}=require('node:child_process');
const {promisify}=require('node:util');
const exec=promisify(execFile);
const routes=['NTL-DMV_ADM','PWM-DMV_ADM','MRO-DMV','JCR-DMV_ADM','FTZ-DMV_ADM'];
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');

async function collectOnDemand(root, env=process.env, execute=exec) {
  const python=env.DOMINIUM_RESULTADOS_COLLECTOR_PYTHON;
  const repo=env.DOMINIUM_RESULTADOS_COLLECTOR_REPO;
  if(!python&&!repo) return false;
  if(!python||!repo||!path.isAbsolute(root)||!path.isAbsolute(python)||!path.isAbsolute(repo))
    throw Error('Coletor DESC mal configurado');
  // WSL interop, no shell expansion. The Windows interpreter reads the repo from
  // its Windows working directory and publishes to the same volume as the bot.
  const result=await execute('wslpath',['-w',root],{timeout:10000,maxBuffer:8192});
  const winRoot=result.stdout.trim();
  if(!/^[A-Za-z]:\\/.test(winRoot)) throw Error('Disco Windows nao confirmado');
  await execute(python,['-B','-m','integrations.resultados_desc.gateway_collect','--root',winRoot],
    {cwd:repo,timeout:1000000,maxBuffer:65536,windowsHide:true});
  return true;
}

async function currentCapture(root,day) {
  const today=path.join(root,'capturas',day);
  const entries=await fs.readdir(today,{withFileTypes:true});
  const latest=entries.filter(e=>e.isDirectory()&&/^\d{12}-[0-9a-f]{32}(?:\.partial)?$/.test(e.name))
    .map(e=>e.name).sort().at(-1);
  if(entries.some(e=>e.name==='captura.lock')||!latest||latest.endsWith('.partial'))
    throw Error('Ultima captura incompleta');
  const run=path.join(today,latest),folder=path.join(run,'relatorio');
  const manifest=JSON.parse(await fs.readFile(path.join(folder,'resultado.json'),'utf8'));
  const capture=JSON.parse(await fs.readFile(path.join(run,'captura.json'),'utf8'));
  if(capture.complete!==true||capture.date!==day||capture.started_at!==manifest.captured_at)
    throw Error('Manifesto de captura divergente');
  if(manifest.metrics.source_format==='csv'||capture.source==='gateway_bucket_csv'){
    if(manifest.capture_source!=='gateway_bucket_csv'||capture.source!=='gateway_bucket_csv'||
      manifest.metrics.source_format!=='csv'||manifest.metrics.resource_label!=='login_tecnico')
      throw Error('Origem CSV divergente');
    if(Object.keys(capture.routes||{}).length!==routes.length)
      throw Error('Captura CSV incompleta');
    const suffix=day.slice(8)+'_'+day.slice(5,7)+'_'+day.slice(2,4);
    for(const route of routes){
      const entry=capture.routes[route],filename='Atividades-'+route+'_'+suffix+'.csv';
      if(!entry||entry.format!=='csv'||entry.hierarchical!==null||
        entry.rows!==manifest.metrics.source_rows[route]||entry.rows<0||
        !Number.isInteger(entry.rows)||entry.sha256!==manifest.inputs[route]||
        entry.file.replace(/\\/g,'/')!==route+'/'+filename)
        throw Error('Rota CSV divergente: '+route);
      const raw=await fs.readFile(path.join(run,route,filename));
      if(sha(raw)!==entry.sha256)throw Error('CSV alterado: '+route);
    }
  }
  return {manifest,readImage:name=>fs.readFile(path.join(folder,name))};
}
module.exports={collectOnDemand,currentCapture};
