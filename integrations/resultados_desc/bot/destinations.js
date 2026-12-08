'use strict';
const norm = value => String(value||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
const cityWords = {
  natal:/\b(natal|ntl|parnamirim|pwm)\b/, mossoro:/\b(mossoro|mro)\b/,
  recife:/\b(recife|jcr|pe)\b/, fortaleza:/\b(fortaleza|ftz|ce)\b/,
};
function confirmedGroups(groups, existing, profiles) {
  const controllers = groups.filter(g => norm(g.subject)==='controladores desc dmv');
  if (controllers.length!==1) throw Error('Grupo Controladores - Desc DMV não identificado de forma única');
  const result={};
  const controller=controllers[0].id;
  if (typeof controller!=='string' || !controller.endsWith('@g.us'))
    throw Error('Identidade do grupo Controladores invalida');
  const owners=new Map();
  for (const [profile,ids] of Object.entries(existing||{})) {
    for (const id of Array.isArray(ids)?ids:[]) {
      if (owners.has(id)) throw Error('Destino regional duplicado: '+profile);
      owners.set(id,profile);
    }
  }
  for (const p of profiles) {
    const ids=existing[p];
    if (!cityWords[p] || !Array.isArray(ids) || ids.length!==2 ||
        new Set(ids).size!==2 || ids.includes(controller) ||
        !ids.every(id=>typeof id==='string' && id.endsWith('@g.us')))
      throw Error('Destinos regionais nao confirmados: '+p);
    const matches=groups.filter(g=>ids.includes(g.id));
    if (matches.length!==2 || new Set(matches.map(g=>g.id)).size!==2)
      throw Error('Grupos regionais ausentes ou ambiguos: '+p);
    // The two existing !eparcial IDs are the authoritative regional allowlist.
    // A route name may use only the state or a generic title; reject explicit
    // conflicting regions, while requiring the ordinary DESC group to identify its city.
    const local=matches.filter(g=>{
      const label=norm(g.subject);
      return !Object.entries(cityWords).some(([other,pattern])=>other!==p && pattern.test(label));
    });
    const desc=local.filter(g=>cityWords[p].test(norm(g.subject)) && !/\brotas?\b/.test(norm(g.subject)) &&
      /\b(desc|desconexao)\b/.test(norm(g.subject)));
    const rota=local.filter(g=>/\brotas?\b/.test(norm(g.subject)));
    if (desc.length!==1 || rota.length!==1 || desc[0].id===rota[0].id)
      throw Error('Grupo de desconexao ou rota sem confirmacao: '+p);
    result[p]=[controller,desc[0].id,rota[0].id];
  }
  return result;
}
module.exports={confirmedGroups};
