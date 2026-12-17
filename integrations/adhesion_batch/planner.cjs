"use strict";
// Backend-safe adapter for the current adhesion planner. No DOM, credentials,
// network or Imperium writes. The marked rules are exact copies of the pure
// browser helpers; the parity regression prevents a silent rules fork.
// The authoritative candidate selection remains static/adhesion-batch.js.
const shared = require("../../static/adhesion-batch.js");
let state = {};
// BEGIN BROWSER RULES (parity-tested)
const CANONICAL_MATERIAL_MAP = {
  "22066907": { code: "22026219", name: "CABO COAXIAL RG6 TRISH SEM MENSAG BRANCO", unit: "M" },
  "22066906": { code: "22026223", name: "CABO COAXIAL RG6 TRISH COM MENSAG PRETO", unit: "M" },
  "22061796": { code: "22061736", name: "CABO DROP 1FO LOW F FIG8 LOW CINZA", unit: "M" },
  "22026267": { code: "22061736", name: "CABO DROP 1FO LOW F FIG8 LOW CINZA", unit: "M" },
  "22057620": { code: "22065513", name: "CONECTOR FO CAMPO CPO SC APC FRKW", unit: "UN" },
  "22069613": { code: "22065513", name: "CONECTOR FO CAMPO CPO SC APC FRKW", unit: "UN" },
  "22065512": { code: "22065513", name: "CONECTOR FO CAMPO CPO SC APC FRKW", unit: "UN" },
  "22057635": { code: "22025139", name: "FIXADOR FIO BR RG6 CIRCUL 7MM", unit: "UN" },
  "22060738": { code: "22025139", name: "FIXADOR FIO BR RG6 CIRCUL 7MM", unit: "UN" },
  "22026219": { code: "22026219", name: "CABO COAXIAL RG6 TRISH SEM MENSAG BRANCO", unit: "M" },
  "22026223": { code: "22026223", name: "CABO COAXIAL RG6 TRISH COM MENSAG PRETO", unit: "M" },
  "22061736": { code: "22061736", name: "CABO DROP 1FO LOW F FIG8 LOW CINZA", unit: "M" },
  "22065513": { code: "22065513", name: "CONECTOR FO CAMPO CPO SC APC FRKW", unit: "UN" },
  "22025139": { code: "22025139", name: "FIXADOR FIO BR RG6 CIRCUL 7MM", unit: "UN" },
  "22024800": { code: "22024800", name: "ANEL DE VEDACAO WEATHER SEAL 1/2 CONEC F", unit: "UN" },
  "22025321": { code: "22024800", name: "ANEL DE VEDACAO WEATHER SEAL 1/2 CONEC F", unit: "UN" },
  "22025136": { code: "22025136", name: "BUCHA P/CABO RG6/59 BRANCA", unit: "UN" },
  "22026189": { code: "22026189", name: "CONEC_RI COMPRESSAO F-6", unit: "UN" },
  "22056364": { code: "22056364", name: "MINI ISOLADOR CPE P/CM DECODER", unit: "UN" },
  "22067384": { code: "22067384", name: "MINI ISOLADOR CPE CABLE MODEM E DECODER", unit: "UN" },
  "22056365": { code: "22056365", name: "PROTETOR P/MINI ISOLADOR CPE", unit: "UN" },
  "22056366": { code: "22056366", name: "ISOLADOR COAXIAL QUADRADO - CISP-HR", unit: "UN" },
  "22066517": { code: "22056366", name: "ISOLADOR COAXIAL QUADRADO - CISP-HR", unit: "UN" },
  "22056394": { code: "22056366", name: "ISOLADOR COAXIAL QUADRADO - CISP-HR", unit: "UN" },
  "22025091": { code: "22025139", name: "FIXADOR FIO BR RG6 CIRCUL 7MM", unit: "UN" },
  "22025139": { code: "22025139", name: "FIXADOR FIO BR RG6 CIRCUL 7MM", unit: "UN" },
  "22057635": { code: "22025139", name: "FIXADOR FIO BR RG6 CIRCUL 7MM", unit: "UN" },
  "22060738": { code: "22025139", name: "FIXADOR FIO BR RG6 CIRCUL 7MM", unit: "UN" },
  "22025072": { code: "22064608", name: "FITA ISOLANTE 3M HIGHLAND 19MM X 20M", unit: "M" },
  "22064608": { code: "22064608", name: "FITA ISOLANTE 3M HIGHLAND 19MM X 20M", unit: "M" },
  "22056696": { code: "22064608", name: "FITA ISOLANTE 3M HIGHLAND 19MM X 20M", unit: "M" },
  "22055828": { code: "22055828", name: "ABRACADEIRA HELLERMANN T50R-PT", unit: "UN" },
  "22023400": { code: "22055828", name: "ABRACADEIRA HELLERMANN T50R-PT", unit: "UN" },
  "22025247": { code: "22055828", name: "ABRACADEIRA HELLERMANN T50R-PT", unit: "UN" },
  "22056346": { code: "22055828", name: "ABRACADEIRA HELLERMANN T50R-PT", unit: "UN" },
  "22026502": { code: "22026502", name: "PITAO S8 C/BUCHA", unit: "UN" },
  "22056395": { code: "22026502", name: "PITAO S8 C/BUCHA", unit: "UN" },
  "22061434": { code: "22061434", name: "PITAO C/FLANGE + BUCHA S10", unit: "UN" },
  "22026489": { code: "22061434", name: "PITAO C/FLANGE + BUCHA S10", unit: "UN" },
  "22061811": { code: "22061811", name: "CONECTOR UTP RJ45 M CAT 5 24AWG", unit: "UN" },
  "22026169": { code: "22061811", name: "CONECTOR UTP RJ45 M CAT 5 24AWG", unit: "UN" },
  "22059179": { code: "22061811", name: "CONECTOR UTP RJ45 M CAT 5 24AWG", unit: "UN" },
  "22026147": { code: "22026147", name: "CONEC_RI COMPRESSAO F-11", unit: "UN" },
  "22056764": { code: "22026147", name: "CONEC_RI COMPRESSAO F-11", unit: "UN" },
  "22057341": { code: "22057341", name: "CABO COAXIAL RG11 TRI C/M PT", unit: "M" },
  "22057156": { code: "22057341", name: "CABO COAXIAL RG11 TRI C/M PT", unit: "M" },
  "22056342": { code: "22065718", name: "MARCADOR CASA PRETO NR 0", unit: "UN" },
  "22065718": { code: "22065718", name: "MARCADOR CASA PRETO NR 0", unit: "UN" },
  "22055829": { code: "22065718", name: "MARCADOR CASA PRETO NR 0", unit: "UN" },
  "22066616": { code: "22065718", name: "MARCADOR CASA PRETO NR 0", unit: "UN" },
  "22056343": { code: "22065719", name: "MARCADOR CASA PRETO NR 1", unit: "UN" },
  "22065719": { code: "22065719", name: "MARCADOR CASA PRETO NR 1", unit: "UN" },
  "22055830": { code: "22065719", name: "MARCADOR CASA PRETO NR 1", unit: "UN" },
  "22066615": { code: "22065719", name: "MARCADOR CASA PRETO NR 1", unit: "UN" },
  "22056344": { code: "22065720", name: "MARCADOR CASA PRETO NR 2", unit: "UN" },
  "22065720": { code: "22065720", name: "MARCADOR CASA PRETO NR 2", unit: "UN" },
  "22055831": { code: "22065720", name: "MARCADOR CASA PRETO NR 2", unit: "UN" },
  "22066614": { code: "22065720", name: "MARCADOR CASA PRETO NR 2", unit: "UN" },
  "22056345": { code: "22065721", name: "MARCADOR CASA PRETO NR 3", unit: "UN" },
  "22065721": { code: "22065721", name: "MARCADOR CASA PRETO NR 3", unit: "UN" },
  "22055832": { code: "22065721", name: "MARCADOR CASA PRETO NR 3", unit: "UN" },
  "22066613": { code: "22065721", name: "MARCADOR CASA PRETO NR 3", unit: "UN" },
  "22056340": { code: "22065722", name: "MARCADOR CASA PRETO NR 4", unit: "UN" },
  "22065722": { code: "22065722", name: "MARCADOR CASA PRETO NR 4", unit: "UN" },
  "22055833": { code: "22065722", name: "MARCADOR CASA PRETO NR 4", unit: "UN" },
  "22066612": { code: "22065722", name: "MARCADOR CASA PRETO NR 4", unit: "UN" },
  "22056331": { code: "22065723", name: "MARCADOR CASA PRETO NR 5", unit: "UN" },
  "22065723": { code: "22065723", name: "MARCADOR CASA PRETO NR 5", unit: "UN" },
  "22055835": { code: "22065723", name: "MARCADOR CASA PRETO NR 5", unit: "UN" },
  "22066611": { code: "22065723", name: "MARCADOR CASA PRETO NR 5", unit: "UN" },
  "22056336": { code: "22065724", name: "MARCADOR CASA PRETO NR 6", unit: "UN" },
  "22065724": { code: "22065724", name: "MARCADOR CASA PRETO NR 6", unit: "UN" },
  "22066610": { code: "22065724", name: "MARCADOR CASA PRETO NR 6", unit: "UN" },
  "22056341": { code: "22065725", name: "MARCADOR CASA PRETO NR 7", unit: "UN" },
  "22065725": { code: "22065725", name: "MARCADOR CASA PRETO NR 7", unit: "UN" },
  "22055827": { code: "22065725", name: "MARCADOR CASA PRETO NR 7", unit: "UN" },
  "22066609": { code: "22065725", name: "MARCADOR CASA PRETO NR 7", unit: "UN" },
  "22056337": { code: "22065726", name: "MARCADOR CASA PRETO NR 8", unit: "UN" },
  "22065726": { code: "22065726", name: "MARCADOR CASA PRETO NR 8", unit: "UN" },
  "22055857": { code: "22065726", name: "MARCADOR CASA PRETO NR 8", unit: "UN" },
  "22066608": { code: "22065726", name: "MARCADOR CASA PRETO NR 8", unit: "UN" },
  "22056339": { code: "22065727", name: "MARCADOR CASA PRETO NR 9", unit: "UN" },
  "22065727": { code: "22065727", name: "MARCADOR CASA PRETO NR 9", unit: "UN" },
  "22066607": { code: "22065727", name: "MARCADOR CASA PRETO NR 9", unit: "UN" },
  "22025114": { code: "22065728", name: "MARCADOR CASA PRETO LETRA A", unit: "UN" },
  "22065728": { code: "22065728", name: "MARCADOR CASA PRETO LETRA A", unit: "UN" },
  "22025115": { code: "22065729", name: "MARCADOR CASA PRETO LETRA B", unit: "UN" },
  "22065729": { code: "22065729", name: "MARCADOR CASA PRETO LETRA B", unit: "UN" },
  "22025116": { code: "22025116", name: "MARCADOR CASA PTO LETRA C", unit: "UN" },
  "22065730": { code: "22025116", name: "MARCADOR CASA PTO LETRA C", unit: "UN" },
  "22025117": { code: "22025117", name: "MARCADOR CASA PTO LETRA D", unit: "UN" },
  "22065731": { code: "22025117", name: "MARCADOR CASA PTO LETRA D", unit: "UN" },
  "22025119": { code: "22025119", name: "MARCADOR CASA PTO LETRA E", unit: "UN" },
  "22065732": { code: "22025119", name: "MARCADOR CASA PTO LETRA E", unit: "UN" },
  "22025162": { code: "22025162", name: "MARCADOR APTO AMAR. NR.0", unit: "UN" },
  "22025250": { code: "22025250", name: "MARCADOR APTO AMAR. NR.1", unit: "UN" },
  "22025244": { code: "22025244", name: "MARCADOR APTO AMAR. NR.2", unit: "UN" },
  "22025241": { code: "22025241", name: "MARCADOR APTO AMAR. NR.3", unit: "UN" },
  "22025245": { code: "22025245", name: "MARCADOR APTO AMAR. NR.4", unit: "UN" },
  "22025237": { code: "22025237", name: "MARCADOR APTO AMAR. NR.5", unit: "UN" },
  "22025243": { code: "22025243", name: "MARCADOR APTO AMAR. NR.6", unit: "UN" },
  "22025238": { code: "22025238", name: "MARCADOR APTO AMAR. NR.7", unit: "UN" },
  "22025239": { code: "22025239", name: "MARCADOR APTO AMAR. NR.8", unit: "UN" },
  "22025240": { code: "22025240", name: "MARCADOR APTO AMAR. NR.9", unit: "UN" },
  "22025181": { code: "22025181", name: "MARCADOR APTO AMAR. LETRA A", unit: "UN" },
  "22025182": { code: "22025182", name: "MARCADOR APTO AMAR. LETRA B", unit: "UN" },
  "22025183": { code: "22025183", name: "MARCADOR APTO AMAR. LETRA C", unit: "UN" },
};

const APPROVED_MATERIAL_EQUIVALENCE_GROUPS = [
  { key: "fiber_connector", codes: ["22057620", "22065513", "22069613", "22065512"] },
  { key: "fixador_rg6", codes: ["22025091", "22025139", "22057635", "22060738"] },
  { key: "cabo_rg6_preto", codes: ["22026223", "22066906"] },
  { key: "cabo_rg6_branco", codes: ["22026219", "22066907"] },
  { key: "cabo_drop_1fo", codes: ["22061736", "22061796", "22026267"] },
  { key: "fita_isolante", codes: ["22025072", "22064608", "22056696"] },
  { key: "anel_vedacao", codes: ["22024800", "22025321"] },
  { key: "mini_isolador", codes: ["22056364", "22067384"] },
  { key: "isolador", codes: ["22056366", "22066517", "22056394"] },
  { key: "abracadeira", codes: ["22055828", "22023400", "22025247", "22056346"] },
  { key: "pitao_bucha", codes: ["22026502", "22056395", "22061434", "22026489"] },
  { key: "conector_utp_rj45", codes: ["22061811", "22026169", "22059179"] },
  { key: "conector_rg11", codes: ["22026147", "22056764"] },
  { key: "cabo_rg11", codes: ["22057341", "22057156"] },
  { key: "marcador_casa_0", codes: ["22056342", "22065718", "22066616", "22055829"] },
  { key: "marcador_casa_1", codes: ["22056343", "22065719", "22066615", "22055830"] },
  { key: "marcador_casa_2", codes: ["22056344", "22065720", "22066614", "22055831"] },
  { key: "marcador_casa_3", codes: ["22056345", "22065721", "22066613", "22055832"] },
  { key: "marcador_casa_4", codes: ["22056340", "22065722", "22066612", "22055833"] },
  { key: "marcador_casa_5", codes: ["22056331", "22065723", "22066611", "22055835"] },
  { key: "marcador_casa_6", codes: ["22056336", "22065724", "22066610"] },
  { key: "marcador_casa_7", codes: ["22056341", "22065725", "22066609", "22055827"] },
  { key: "marcador_casa_8", codes: ["22056337", "22065726", "22066608", "22055857"] },
  { key: "marcador_casa_9", codes: ["22056339", "22065727", "22066607"] },
  { key: "marcador_casa_a", codes: ["22025114", "22065728"] },
  { key: "marcador_casa_b", codes: ["22025115", "22065729"] },
  { key: "marcador_casa_c", codes: ["22025116", "22065730"] },
  { key: "marcador_casa_d", codes: ["22025117", "22065731"] },
  { key: "marcador_casa_e", codes: ["22025119", "22065732"] },
];

function normalize(value) {
  return String(value || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toUpperCase();
}

function findCloseDefinition(code) {
  const codeStr = String(code || "").trim();
  if (!codeStr) return null;
  return state.closeCodes.find((item) => String(item.code) === codeStr) || null;
}

function closeCodeAllowsMaterials(code) {
  const codeStr = String(code || "").trim();
  if (!codeStr) return false;
  if (codeStr === "430" || codeStr === "706") return false;
  if (codeStr === "409") return true;
  const def = findCloseDefinition(codeStr);
  return Boolean(def?.productive);
}

function automationProviderLabel(provider) {
  return String(provider?.name || provider?.external_id || provider?.id || "Nao informado");
}

function disconnectTaskExecuted(value) {
  const status = normalize(value);
  // The TOA uses N in slot 194 for completed activity tasks in DMV_ADM.
  // Activity completion is validated separately before this task-level check.
  if (status === "E" || status === "N") return true;
  return ["EXECUTAD", "CONCLUID", "COMPLETE", "FINALIZAD"]
    .some((candidate) => status.includes(candidate));
}

function disconnectActivityComplete(value) {
  const status = normalize(value);
  return ["COMPLETE", "CONCLUID", "EXECUTAD", "FINALIZAD"]
    .some((candidate) => status.includes(candidate));
}

function toaLiveMaterialIdentity(item) {
  const rawCode = String(item?.material_code || item?.code || "").trim();
  const rawDescription = String(item?.description || "").trim();
  const code = /^\d{6,8}$/.test(rawCode)
    ? rawCode
    : /(?:^|\D)(\d{6,8})(?:\D|$)/.exec(
      `${rawCode} ${rawDescription}`,
    )?.[1] || "";
  const canonical = CANONICAL_MATERIAL_MAP[code];
  // Preserve the exact material code reported by TOA. Equivalence is resolved in the backend.
  const targetCode = code;
  let description = rawDescription.replace(
    code ? new RegExp(`^${code}[\\s_/-]+`, "i") : /^$/,
    "",
  ).trim();
  if (!description || description.toLowerCase() === "undefined") {
    description = canonical ? canonical.name : targetCode;
  }
  const normalized = normalize(`${rawCode} ${rawDescription} ${description}`);
  const words = new Set(normalized.split(/\s+/).filter(Boolean));
  const ignored = (
    targetCode === "22057705"
    || targetCode === "22026096"
    || targetCode === "22066009"
    || targetCode === "22062576"
    || targetCode === "22026272"
    || targetCode === "433135"
    || normalized.includes("FONTE")
    || normalized.includes("ALIMENTAC")
    || normalized.includes("TRAFO")
    || normalized.includes("CABO DE FORCA")
    || normalized.includes("CABO FORCA")
    || normalized.includes("CABO DE FORÇA")
    || /CONTROLE[ _-]+REMOTO/.test(normalized)
    || normalized.includes("HDMI")
    || normalized.includes("PILHA")
    || normalized.includes("PILHAS")
    || normalized.includes("BATERIA")
    || normalized.includes("SAPATILHA")
    || normalized.includes("PROPE")
    || normalized.includes("DESCARTAVEL")
    || normalized.includes("EPI")
  );
  return {
    code: targetCode,
    description,
    ignored,
    source: rawCode || rawDescription || "(vazio)",
  };
}

function toaLiveSerialLooksLikeChip(serial) {
  // ICCID de chip e um identificador exclusivamente numerico e muito maior
  // que os seriais comuns de decoder/EMTA. Mantenha-o sempre como string:
  // converter para Number perderia precisao nos ultimos digitos.
  return /^\d{18,25}$/.test(String(serial || "").trim());
}

function toaLiveEquipmentType(item, batchAdhesion = false) {
  const label = normalize(`${item.type || ""} ${item.description || ""}`);
  const serial = String(item.serial || "").trim().toUpperCase();
  if (/\bMESH\b/.test(label)) return "mesh";
  if (/\b(?:SMART CARD|NAGRA)\b/.test(label)) return "smart";
  if (batchAdhesion && /\bSMART (?:CARD|SIM CARD NAGRA)\b/.test(label)) return "smart";
  if (batchAdhesion && /\bMESH\b/.test(label)) return "mesh";
  if (label.includes("CHIP") || label.includes("SIMCARD") || label.includes("SIM CARD")) return "chip";
  if (toaLiveSerialLooksLikeChip(serial)) return "chip";
  if (label.includes("SMART")) return "smart";
  if (label.includes("EMTA") || label.includes("MODEM") || label.includes("DOCSIS")) return "emta";
  if (label.includes("DECODER") || label.includes("DECO")) return "decoder";
  if (/^[0-9A-F]{12}$/i.test(serial)) return "emta";
  if (/^\d+$/.test(serial)) return "decoder";
  return "auto";
}

function toaLiveEquipmentDraft(items, order, contractOrders = [], batchAdhesion = false) {
  const rawValues = (items || [])
    .filter((item) => String(item.serial || "").trim())
    .map((item) => ({
      serial: String(item.serial || "").trim().toUpperCase(),
      type: toaLiveEquipmentType(item, batchAdhesion),
    }));
  const seenSerials = new Set();
  const values = [];
  for (const item of rawValues) {
    if (!seenSerials.has(item.serial)) {
      seenSerials.add(item.serial);
      values.push(item);
    }
  }
  if (!values.length) return [];
  const expected = expectedEquipmentType(order?.service || "", batchAdhesion);
  const matching = expected
    ? values.filter((item) => {
        if (expected === "decoder") return item.type === "decoder" || item.type === "smart";
        return item.type === expected;
      })
    : values;
  if (!matching.length) return expected ? [] : values;

  const activeOrders = (contractOrders && contractOrders.length)
    ? contractOrders
    : (state.orders || []).filter((item) => String(item.contract) === String(order?.contract));

  const phone = item => adhesionRole(item.service) === "phone";
  const hasInternet = activeOrders.some(item => adhesionRole(item.service) === "internet");
  if (expected === "emta" && hasInternet && phone(order)) return [];
  const matchingContractOrders = activeOrders.filter(item => !(expected === "emta" && hasInternet && phone(item)))
    .filter((item) => (expected ? expectedEquipmentType(item.service, batchAdhesion) === expected : !isNoEquipmentService(item.service)))
    .sort((a, b) => Number(a.id_os || 0) - Number(b.id_os || 0));

  if (matchingContractOrders.length <= 1) {
    return matching;
  }

  const osIndex = matchingContractOrders.findIndex(
    (item) => String(item.num_os) === String(order?.num_os) || Number(item.id_os) === Number(order?.id_os),
  );
  if (osIndex < 0) return matching;

  const itemsPerOS = Math.ceil(matching.length / matchingContractOrders.length);
  const start = osIndex * itemsPerOS;
  const end = Math.min(matching.length, (osIndex + 1) * itemsPerOS);
  return matching.slice(start, end);
}

function toaLiveMaterialsDraft(items) {
  return (items || [])
    .map((item) => {
      const identity = toaLiveMaterialIdentity(item);
      return {
        code: identity.code,
        description: identity.description,
        quantity: Number(item.used_quantity ?? item.quantity ?? 0),
        ignored: identity.ignored,
      };
    })
    .filter((item) => !item.ignored)
    .filter((item) => item.code && item.quantity > 0);
}

function toaLiveImperiumMatch(capture, task) {
  const matches = capture?.imperium_matches || [];
  const exact = matches.find((order) => String(order.num_os) === String(task?.os_number));
  if (exact) return exact;
  return null;
}

function validToaCloseSnapshot(order, capture) {
  if (!order || order.read_only || !order.approved_state_hash
    || (order.operation_blockers || []).length
    || String(order.contract) !== String(capture?.contract)
    || !/^(EM CAMPO|ABERTO|OPEN|PENDENTE)$/i.test(String(order.status || ""))) return false;
  if (order.operation_source === "toa_import") {
    return order.operation_identity?.profile_key === state.profile
      && String(order.operation_identity?.contract) === String(capture.contract)
      && String(order.operation_identity?.activity_id || "") === String(capture.aid || "")
      && Boolean(capture.aid && order.import_scope?.source_hash)
      && order.import_scope.expected_profile_key === state.profile;
  }
  if (["imperium_cache", "imperium_history"].includes(order.operation_source)) {
    return order.manual_scope?.profile_key === state.profile
      && order.manual_scope?.state_hash === order.approved_state_hash;
  }
  return false;
}

function isNoEquipmentService(service) {
  const norm = normalize(service || "");
  return (
    norm.includes("ASSINATURA")
    || norm.includes("CABO GPON")
    || norm.includes("INSTALACAO DE CABO")
    || norm.includes("INSTALACAO CABO")
    || norm.includes("PASSAGEM DE CABO")
    || norm.includes("LANCAMENTO DE CABO")
    || norm.includes("INSTALACAO CABO GPON")
  );
}

function adhesionImperiumCode(value) {
  const code = String(value || "").trim();
  const replacements = {126:"102",127:"102",134:"206",217:"203",209:"205",316:"305",
    471:"537",476:"537",473:"570",582:"516",584:"505",590:"516"};
  return /^50[0-9]$/.test(code) ? "505" : replacements[code] || code;
}

function adhesionRole(service) {
  const name = normalize(service).replace(/[^A-Z0-9]+/g," ").trim();
  if (/\b(?:RETIRAR|DESCONEXAO|CANCELAMENTO)\b/.test(name)) return "";
  if (/\bMUD(?:ANCA)? (?:DE )?END(?:ERECO)?\b/.test(name)) return "address";
  if (/\bMUD(?:ANCA)? (?:DE )?PACOTE\b/.test(name)) return /DIGITAL|DECODER|\bTV\b|STREAM/.test(name) ? "digitalSwap" : "swap";
  if (/ADESAO/.test(name) && /ASSINATURA/.test(name)) return "signature";
  if (/ENVIO.*CHIP/.test(name)) return "chip";
  if (/BASE ENTREGA STREAMING/.test(name)) return "tv";
  if (/MODERNIZACAO WI ?FI/.test(name)) return "internet";
  if (/^(?:\d+ )?INST PTO PORTAB$/.test(name)) return "phone";
  if (!/INSTAL|ADESAO|PORTABILIDADE/.test(name)) return "";
  if (/MESH/.test(name)) return "mesh";
  if (/VOIP|PORTABILIDADE|TELEFONE/.test(name)) return "phone";
  if (/VIRTUA|INTERNET/.test(name)) return "internet";
  if (/DIGITAL|STREAM|DECODER|\bTV\b/.test(name)) return "tv";
  return "";
}

function adhesionMovementError(order, code, installed, removed, capture) {
  const role = adhesionRole(order.service);
  const has = (list, type) => list.some(item => item.type === type && String(item.serial || "").trim());
  if (role === "signature" && code !== "409") return "Assinatura produtiva exige codigo 409.";
  if (role === "internet" && !has(installed, "emta")) return "EMTA instalado nao confirmado para o ponto de internet.";
  if (role === "phone" && !has(installed, "emta")) {
    const shares = (capture.imperium_matches || []).some(o => adhesionRole(o.service)==="internet") &&
      (capture.installed_equipment || []).some(item => toaLiveEquipmentType(item,true)==="emta" && item.serial);
    const existing = new Set((capture.customer_equipment || []).filter(item =>
      toaLiveEquipmentType(item,true)==="emta" && item.serial).map(item=>String(item.serial).trim().toUpperCase()));
    if (!shares && existing.size!==1) return "EMTA da linha telefonica sem vinculo confirmado.";
  }
  if (role === "tv" && !has(installed,"decoder")) return "Decoder instalado nao confirmado para o ponto de TV.";
  if (role === "mesh" && !has(installed,"mesh")) return "Serial Wi-Fi Mesh nao confirmado.";
  if (role === "chip" && (installed.length!==1 || installed[0].type!=="chip" || !/^\d{18,25}$/.test(installed[0].serial))) return "ICCID do chip nao confirmado.";
  if (role === "swap" || role === "digitalSwap") {
    const types = role === "digitalSwap" ? ["decoder"] : ["decoder","emta"];
    if (!types.some(t=>has(installed,t) && has(removed,t)) ||
        installed.some(i=>removed.some(r=>r.serial===i.serial))) return "Mudanca de pacote exige entrada e saida confirmadas. Confira o serial retirado.";
  }
  return "";
}

function adhesionInstalledItems(capture, order) {
  const items = capture.installed_equipment || [];
  if (adhesionRole(order.service) !== "phone") return items;
  const customer = new Set((capture.customer_equipment || [])
    .filter(item => item.serial && toaLiveEquipmentType(item, true) === "emta")
    .map(item => String(item.serial).trim().toUpperCase()));
  return items.filter(item => !(toaLiveEquipmentType(item, true) === "emta" &&
    customer.has(String(item.serial || "").trim().toUpperCase())));
}

function semiAutoMaterialGroupKey(candidate) {
  const capture = candidate?.capture || {};
  const aid = String(capture.aid || "").trim();
  if (aid) return `aid:${aid}`;
  return [
    "activity",
    String(capture.contract || "").trim(),
    String(capture.scheduled_date || "").trim(),
    normalize(capture.work_type || ""),
    String(capture.technician?.id || capture.technician_id || "").trim(),
  ].join("|");
}

function semiAutoCandidateAcceptsMaterials(candidate) {
  if (candidate?.inherited) return false;
  if (candidate?.batchAdhesion && candidate.batchCodeOnly) return false;
  if (candidate?.isDisconnect && String(candidate?.code || "").trim() === "430") return false;
  if (!closeCodeAllowsMaterials(candidate?.code)) return false;
  if (!toaLiveMaterialsDraft(candidate?.capture?.materials).length) return false;
  const service = normalize(candidate?.order?.service || candidate?.capture?.work_type || "");
  if (isNoEquipmentService(service)) return false;
  return true;
}

function semiAutoMaterialOwnerScore(candidate) {
  const service = normalize(candidate?.order?.service || candidate?.capture?.work_type || "");
  if (service.includes("ASSINATURA")) return 10;
  if (service.includes("PONTO VIRT") || service.includes("VIRTUA") || adhesionRole(service)==="internet") return 600;
  if (service.includes("PONTO VOIP") || service.includes("VOIP") || service.includes("PORTABILIDADE") || adhesionRole(service)==="phone") return 550;
  if (service.includes("INTERNET") || service.includes("EMTA")) return 500;
  if (service.includes("PONTO PRINCIPAL") || service.includes("PRINCIPAL")) return 450;
  if (service.includes("RETORNO CREDENCIADA") || service.includes("RETORNO")) return 400;
  if (service.includes("MANUTENCAO") || service.includes("REPARO") || service.includes("VISITA TECNICA")) return 350;
  if (service.includes("MUDANCA DE PACOTE")) return 300;
  if (service.includes("MUDANCA DE ENDERECO")) return 200;
  if (service.includes("INSTALACAO") || service.includes("ADESAO") || service.includes("INSTALAR")) return 100;
  if (isNoEquipmentService(service)) return 10;
  return 50;
}

function semiAutoAssignMaterialOwners(candidates) {
  const groups = new Map();
  (candidates || []).forEach((candidate, index) => {
    candidate.materialGroupKey = semiAutoMaterialGroupKey(candidate);
    candidate.materialOwner = false;
    candidate.materialOwnerOs = "";
    candidate.materialGroupSize = 0;
    candidate.materialEligible = semiAutoCandidateAcceptsMaterials(candidate);
    candidate.materialOrderIndex = index;
    const group = groups.get(candidate.materialGroupKey) || [];
    group.push(candidate);
    groups.set(candidate.materialGroupKey, group);
  });
  groups.forEach((group) => {
    const eligible = group.filter((candidate) => candidate.materialEligible);
    if (!eligible.length) return;
    const owner = eligible.reduce((selected, candidate) => {
      const scoreCandidate = semiAutoMaterialOwnerScore(candidate);
      const scoreSelected = semiAutoMaterialOwnerScore(selected);
      if (scoreCandidate > scoreSelected) return candidate;
      if (scoreCandidate === scoreSelected) {
        return candidate.materialOrderIndex < selected.materialOrderIndex ? candidate : selected;
      }
      return selected;
    });
    group.forEach((candidate) => {
      candidate.materialGroupSize = group.length;
      candidate.materialOwner = candidate === owner;
      candidate.materialOwnerOs = owner.numOs;
    });
  });
  return candidates;
}

function semiAutoCandidateMaterials(candidate) {
  if (!candidate?.materialOwner) return [];
  return toaLiveMaterialsDraft(candidate.capture?.materials);
}

function semiAutoEquipmentSerial(item) {
  return String(item?.serial || "").trim().toUpperCase();
}

function semiAutoObservationReplacement(capture, sourceSerial, allowedTargets) {
  const text = String(capture?.technician_observation || capture?.observation || "");
  const regex = /Troca do equipamento de serial:\s*([A-Za-z0-9]+)\s+pelo de serial:\s*([A-Za-z0-9]+)/gi;
  const source = String(sourceSerial || "").trim().toUpperCase();
  const targets = new Set(allowedTargets || []);
  const matches = [];
  let match;
  while ((match = regex.exec(text)) !== null) {
    const from = String(match[1] || "").trim().toUpperCase();
    const to = String(match[2] || "").trim().toUpperCase();
    if (from === source && targets.has(to)) matches.push(to);
  }
  return [...new Set(matches)].length === 1 ? [...new Set(matches)][0] : "";
}

function semiAutoStructuredEquipmentPlan(installed, removed, capture = {}) {
  const installedList = Array.isArray(installed) ? installed : [];
  const removedList = Array.isArray(removed) ? removed : [];
  const installedBySerial = new Map(installedList.map((item) => [semiAutoEquipmentSerial(item), item]).filter(([serial]) => serial));
  const removedBySerial = new Map(removedList.map((item) => [semiAutoEquipmentSerial(item), item]).filter(([serial]) => serial));
  const overlap = [...installedBySerial.keys()].filter((serial) => removedBySerial.has(serial));

  if (!overlap.length) {
    return { installed: installedList, removed: removedList, correction: null, error: "" };
  }
  if (overlap.length !== 1) {
    return {
      installed: installedList,
      removed: removedList,
      correction: null,
      error: `Mais de um serial aparece simultaneamente como instalado e retirado (${overlap.join(", ")}); revisar substituicoes antes da baixa`,
    };
  }

  const sourceSerial = overlap[0];
  const sourceInstalled = installedBySerial.get(sourceSerial);
  const sourceType = String(sourceInstalled?.type || "").trim().toLowerCase();
  let replacements = installedList.filter((item) => {
    const serial = semiAutoEquipmentSerial(item);
    return serial && serial !== sourceSerial && !removedBySerial.has(serial);
  });
  if (sourceType && sourceType !== "auto") {
    const sameType = replacements.filter((item) => String(item?.type || "").trim().toLowerCase() === sourceType);
    if (sameType.length) replacements = sameType;
  }

  let replacement = replacements.length === 1 ? replacements[0] : null;
  if (!replacement && replacements.length) {
    const allowedTargets = replacements.map(semiAutoEquipmentSerial).filter(Boolean);
    const observedTarget = semiAutoObservationReplacement(capture, sourceSerial, allowedTargets);
    replacement = replacements.find((item) => semiAutoEquipmentSerial(item) === observedTarget) || null;
  }
  if (!replacement) {
    return {
      installed: installedList,
      removed: removedList,
      correction: null,
      error: `O serial ${sourceSerial} aparece como instalado e retirado, mas o equipamento substituto nao foi identificado de forma unica`,
    };
  }

  const replacementSerial = semiAutoEquipmentSerial(replacement);
  return {
    installed: installedList.filter((item) => semiAutoEquipmentSerial(item) !== replacementSerial),
    removed: removedList.filter((item) => semiAutoEquipmentSerial(item) !== sourceSerial),
    correction: {
      installed: [replacement],
      removed: [removedBySerial.get(sourceSerial)],
      materials: [],
      source_serial: sourceSerial,
      replacement_serial: replacementSerial,
    },
    error: "",
  };
}

function semiAutoCandidateEquipmentPlan(candidate) {
  if (candidate?.inherited) return { installed: [], removed: [], correction: null, error: "" };
  const match = candidate?.order || toaLiveImperiumMatch(candidate?.capture, candidate?.task);
  if (!match) return { installed: [], removed: [], correction: null, error: "OS nao encontrada no Imperium" };
  const capture = candidate?.capture || {};
  const service = normalize(match.service);
  if (service.includes("ASSINATURA")) return { installed: [], removed: [], correction: null, error: "" };
  if (!candidate.batchAdhesion && candidate.materialGroupSize > 1 && !candidate.materialOwner && (candidate.isDisconnect || !adhesionRole(match.service))) return { installed: [], removed: [], correction: null, error: "" };

  const contractOrders = (capture.imperium_matches && capture.imperium_matches.length)
    ? capture.imperium_matches
    : (state.orders || []).filter((item) => String(item.contract) === String(match.contract));
  const batchAdhesion = candidate.batchAdhesion === true;
  const rawInstalled = toaLiveEquipmentDraft(adhesionInstalledItems(capture, match), match, contractOrders, batchAdhesion);
  const untypedRemoved = toaLiveEquipmentDraft(capture.removed_equipment, match, contractOrders, batchAdhesion);
  const installedType = rawInstalled.find((item) => item.type && item.type !== "auto")?.type || "";
  const expectedType = expectedEquipmentType(match.service, batchAdhesion);
  const rawRemoved = untypedRemoved.map((item) => {
    if (item.type && item.type !== "auto") return item;
    const resolvedType = installedType
      || expectedType
      || (/^[0-9A-F]{12}$/i.test(item.serial) ? "emta" : (/^\d+$/.test(item.serial) ? "decoder" : "emta"));
    return { ...item, type: resolvedType };
  });
  const plan = semiAutoStructuredEquipmentPlan(rawInstalled, rawRemoved, capture);
  candidate.equipmentCorrectionPlan = plan.correction;
  candidate.equipmentPlanError = plan.error;
  return plan;
}

function expectedEquipmentType(service, batchAdhesion = false) {
  const value = normalize(service);
  const byRole = {phone:"emta",internet:"emta",tv:"decoder",digitalSwap:"decoder",mesh:"mesh",chip:"chip"};
  const required = byRole[adhesionRole(service)];
  if (required) return required;
  if (batchAdhesion && /\bMESH\b/.test(value)) return "mesh";
  if (value.includes("CHIP") || value.includes("SIM CARD") || value.includes("SIMCARD") || value.includes("LINHA MOVEL")) return "chip";
  if (value.includes("STREAM") || value.includes("DECODER") || value.includes("CLARO TV") || value.includes("TV")) return "decoder";
  if (value.includes("PONTO VIRT") || value.includes("VIRTUA") || value.includes("EMTA") || value.includes("INTERNET") || value.includes("BANDA LARGA") || value.includes("WIFI") || value.includes("MODEM")) return "emta";
  return "";
}

function autoCloseMaterialFamily(code) {
  const codeStr = String(code || "").trim();
  const group = APPROVED_MATERIAL_EQUIVALENCE_GROUPS.find((item) => item.codes.includes(codeStr));
  return group || { key: `code_${codeStr}`, codes: [codeStr] };
}

function consolidateAutoCloseMaterials(materials = []) {
  const grouped = new Map();
  (materials || []).forEach((material) => {
    const quantity = Number(material?.quantity || 0);
    const code = String(material?.code || "").trim();
    if (!code || !Number.isFinite(quantity) || quantity <= 0) return;
    const family = autoCloseMaterialFamily(code);
    // Preserve the concrete TOA code. Equivalence is resolved authoritatively
    // by the Imperium backend/DspLoc, never by frontend text or family guesses.
    const key = `code_${code}`;
    const current = grouped.get(key) || {
      ...material,
      code,
      quantity: 0,
      sourceCodes: [code],
      materialFamily: family.key,
    };
    current.quantity += quantity;
    grouped.set(key, current);
  });
  return [...grouped.values()];
}

function defaultMovement(order, code) {
  if (code === "430") return "remove";
  if (code === "706") return "install";
  if (code === "517" || code === "518" || code === "519" || code === "520" || code === "521") return "swap";
  const service = normalize(order.service);
  return (service.includes("TROCA") || service.includes("MUDANCA DE PACOTE") || service.includes("RETORNO")) ? "swap" : "install";
}
// END BROWSER RULES

function context(input) {
  if (!["natal", "recife", "fortaleza"].includes(input.profile) ||
      !/^\d{5,18}$/.test(input.contract || "") || !/^\d{4}-\d\d-\d\d$/.test(input.date || "") ||
      !Array.isArray(input.orders) || !Array.isArray(input.closeCodes)) {
    throw Error("Escopo invalido do planejador de adesao");
  }
  state = { profile: input.profile, orders: input.orders, closeCodes: input.closeCodes };
  return {profile: input.profile, contract: input.contract, date: input.date, epoch: 0};
}

function plan(input) {
  const scope = context(input), held = [], toaOnly = [];
  const records = Array.isArray(input.records) ? input.records : [];
  const deps = {
    complete: disconnectActivityComplete, executed: disconnectTaskExecuted,
    route: automationProviderLabel, hold: reasons => held.push(...reasons),
    toaOnly: reason => toaOnly.push(reason), confirmedCloses: records,
    imperiumCode: adhesionImperiumCode, movementError: adhesionMovementError,
    valid: validToaCloseSnapshot, knownCode: code => state.closeCodes.some(c=>c.code===code),
    assign: semiAutoAssignMaterialOwners, equipment: semiAutoCandidateEquipmentPlan,
    materials: toaLiveMaterialsDraft, allowsMaterials: closeCodeAllowsMaterials,
    equipmentType: item => toaLiveEquipmentType(item, true),
    expectedType: service => expectedEquipmentType(service, true),
    productive: code => Boolean(state.closeCodes.find(c=>c.code===code)?.productive),
  };
  const candidates = shared.selectCandidates(input.payload, input.orders, scope, deps);
  const outcome = !candidates.length && !held.length && !toaOnly.length ?
    shared.emptyContractOutcome(input.payload, input.orders, {ok:true,date:scope.date,records}, scope) : null;
  return {candidates,held,toaOnly,outcome};
}

function prepareSend(input) {
  const scope = context(input);
  const candidate = input.candidate;
  if (!candidate || candidate.batchAdhesion !== true || candidate.isDisconnect ||
      candidate.batchScope?.profile !== scope.profile || candidate.batchScope?.date !== scope.date ||
      String(candidate.order?.contract) !== scope.contract) throw Error("Escopo da candidata divergente");
  const fresh = shared.refreshCandidate(candidate, input.orders, validToaCloseSnapshot);
  const {order, capture} = fresh;
  const code = String(fresh.task?.close_code || fresh.code || "").trim();
  const definition = findCloseDefinition(code);
  if (!definition || code !== String(fresh.code) || ["410","430"].includes(code))
    throw Error("Codigo invalido para adesao oficial");
  const codeOnly = fresh.batchCodeOnly === true;
  const equipment = codeOnly ? {installed:[],removed:[],error:"",correction:null} :
    semiAutoCandidateEquipmentPlan(fresh);
  if (equipment.error || equipment.correction) throw Error("Equipamentos exigem tratativa");
  const {installed,removed} = equipment;
  const improductive = !definition.productive || ["106","555","510"].includes(code);
  if (improductive && (installed.length || removed.length))
    throw Error("Improdutiva com movimentacao de equipamento exige revisao");
  if (definition.productive) {
    const problem = adhesionMovementError(order, code, installed, removed, capture);
    if (problem) throw Error(problem);
  }
  const materials = codeOnly || improductive || !closeCodeAllowsMaterials(code) ? [] :
    consolidateAutoCloseMaterials(semiAutoCandidateMaterials(fresh)
      .filter(item=>!toaLiveMaterialIdentity(item).ignored));
  const inherited = codeOnly && fresh.batchInheritedFrom;
  const technician = inherited ? undefined : {
    name: String(capture.assigned_technician?.name || capture.technician_name || capture.technician || "").trim(),
    login: String(capture.assigned_technician?.external_id || capture.assigned_technician?.login || capture.technician_login || "").trim().toUpperCase(),
    id: String(capture.assigned_technician?.id || "").trim(),
  };
  const body = {
    profile: scope.profile, code, num_os: String(order.num_os),
    transport: "official_http", adhesion_batch: true,
    ...(inherited ? {inherited_close_from_os: fresh.batchInheritedFrom} : {}),
    toa_technician: technician,
    observation: String(capture.technician_observation || capture.observation || "").trim(),
    operation_source: order.operation_source,
    operation_identity: order.operation_identity, import_scope: order.import_scope,
    approved_source_hash: order.import_scope?.source_hash || order.manual_scope?.source_hash,
    approved_state_hash: order.approved_state_hash, manual_scope: order.manual_scope,
    scheduled_date: scope.date,
    movement: (code==="517" || (installed.length && removed.length)) ? "swap" :
      (removed.length ? "remove" : defaultMovement(order, code)),
    installed_equipment: installed, removed_equipment: removed,
    materials: materials.map(item=>({...item,equivalence_confirmed:true})),
  };
  return {id_os: order.id_os, contract:scope.contract, body};
}

module.exports = {plan, prepareSend};
if (require.main === module) {
  try {
    const input = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
    const result = input.action === "plan" ? plan(input) :
      input.action === "prepare" ? prepareSend(input) : (()=>{throw Error("Acao invalida")})();
    process.stdout.write(JSON.stringify({ok:true,result}));
  } catch (error) {
    process.stdout.write(JSON.stringify({ok:false,error:String(error.message || error).slice(0,600)}));
    process.exitCode = 2;
  }
}
