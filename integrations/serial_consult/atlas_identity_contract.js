// Atlas result contract. Validate actual equipment fields, not the query echo.
"use strict";
function norm(v) { return String(v || "").toUpperCase().replace(/[^A-Z0-9]/g,""); }
function valid(v) { return /^[A-Z0-9]{8,30}$/.test(v) && /\d/.test(v) &&
  (!/^\d+$/.test(v) || (v.length >= 10 && v.length <= 18)); }
function fieldCodes(v) {
  const raw=String(v||"").toUpperCase();
  const codes=(raw.match(/[A-Z0-9]+/g)||[]).filter(valid);
  for(const mac of raw.match(/\b(?:[0-9A-F]{2}[:-]){5}[0-9A-F]{2}\b/g)||[]) { const code=norm(mac); if (valid(code)) codes.push(code); }
  return codes;
}
function validatedAtlasIdentity(result, requested) {
  if (!result || result.ok !== true || result.identity_evidence_version !== 1 ||
      result.identity_verified !== true || result.serial_encontrado !== true ||
      result.serial_baixavel_confirmado !== true || result.partial === true) return null;
  if (typeof result.serial_consultado !== "string" || typeof result.serial_consulta_atlas !== "string" ||
      typeof result.numero_serie !== "string" || typeof result.serial_baixavel !== "string") return null;
  const r = result.serial_consultado;
  const q = result.serial_consulta_atlas;
  const wanted = new Set((Array.isArray(requested)?requested:[requested]).map(norm).filter(valid));
  if (!wanted.has(r) || !valid(q)) return null;
  const fields = new Set(fieldCodes(result.numero_serie));
  if (!Array.isArray(result.enderecaveis) || !Array.isArray(result.enderecaveis_negrito) ||
      !Array.isArray(result.identificadores_confirmados)) return null;
  for (const code of result.enderecaveis) {
    if (typeof code !== "string" || !valid(code)) return null;
    fields.add(code);
  }
  const claimed = new Set(result.identificadores_confirmados);
  if (fields.size !== claimed.size || [...fields].some(x=>!claimed.has(x)) ||
      !fields.has(r) || !fields.has(q)) return null;
  const bold = [...new Set(result.enderecaveis_negrito)];
  if (bold.length !== 1 || !fields.has(bold[0]) || result.serial_baixavel !== bold[0]) return null;
  if (result.numero_contrato && result.historico_ordem_confirmada !== true) return null;
  if (result.current_owner_verified === true || result.current_contract_verified === true) return null;
  return { serial: bold[0], requested:r, identifiers:[...fields] };
}
function matchesAtlasPayload(payload,serials) {
  if (!payload || payload.ok !== true) return false;
  const result=payload.resultado || payload.data?.resultado || payload.data || payload;
  const evidence=validatedAtlasIdentity(result,serials);
  return !!evidence && (!payload.serial || norm(payload.serial) === evidence.requested);
}
module.exports={validatedAtlasIdentity,matchesAtlasPayload};
