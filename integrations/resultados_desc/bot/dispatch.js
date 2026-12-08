'use strict';
const {createHash} = require('node:crypto');
const {confirmedGroups} = require('./destinations');

const profiles = {mro:'mossoro',pe:'recife',ce:'fortaleza',ntl:'natal'};
const digest = value => createHash('sha256').update(value).digest('hex');
// Only the explicitly approved test chat can receive test media. Keep its JID out of source.
const TEST_FINGERPRINT = '9a0bdd560559d20effecb1aa97337ffbf3cdeaded66425bc2694b452b98d23ba';

function parseCommand(raw) {
  if (/^!?testedesc\s+visual$/i.test(String(raw).trim())) {
    return {name:'testedesc', profiles:Object.values(profiles), revision:'painel-v1'};
  }
  const match = /^(?:!(resultado|edesc)|!?(testedesc))(?:\s+(ntl|mro|pe|ce))?$/i.exec(String(raw).trim());
  if (!match) return null;
  const name = (match[1] || match[2]).toLowerCase();
  const region = match[3]?.toLowerCase();
  return {name,region,profiles:region ? [profiles[region]] : Object.values(profiles)};
}
function isTestGroup(chatId) {
  return typeof chatId==='string' && digest(chatId)===TEST_FINGERPRINT;
}
async function deliveryTargets(parsed, {chatId, sock, existing, productionReady}) {
  if (parsed.name==='testedesc') {
    if (!isTestGroup(chatId)) throw Error('testedesc disponível somente no grupo de teste confirmado');
    return Object.fromEntries(parsed.profiles.map(p=>[p,[chatId]]));
  }
  if (parsed.name!=='edesc') throw Error('Prévia local sem distribuição');
  if (!productionReady) throw Error('Encerramento aguarda homologação da captura operacional');
  return confirmedGroups(Object.values(await sock.groupFetchAllParticipating()),existing,parsed.profiles);
}

module.exports={parseCommand,isTestGroup,deliveryTargets};
