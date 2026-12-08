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
  for (const p of profiles) {
    const matches=groups.filter(g=>{
      const label=norm(g.subject);
      return existing[p]?.includes(g.id) && g.id!==controllers[0].id && !/\brotas?\b/.test(label) &&
        /\b(desc|desconexao)\b/.test(label) && cityWords[p].test(label);
    });
    if (matches.length!==1) throw Error('Grupo de desconexão sem confirmação: '+p);
    result[p]=[controllers[0].id,matches[0].id];
  }
  return result;
}
module.exports={confirmedGroups};
