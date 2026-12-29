export const REQUIRED = ['CD_NET','NM_CIDADE','NOME','ENDEREÇO','BAIRRO','EPO'];
export const COLUMNS = [...REQUIRED,'CHAVE','DDD','TEL SMS','TEL URA','TEL AGENDA CONFIRMADA','END ALTERNATIVO',
  'NR_SERIAL','NR_MAC','Sub Tipo de Equip','DS_SUBTIPO_EQPTO','DS_MODELO_EQPTO','DATA_PEND','NR_DIAS_EM_ABERTO'];
export function validateData(data) {
  if(!data || Object.keys(data).length!==1 || !Array.isArray(data.cols) || data.cols.length!==COLUMNS.length) throw Error('Base SAFRA inválida');
  const seen=new Map();let length=-1;
  const cell=v=>typeof v==='string' && v.length<=4096;
  for(const c of data.cols) {
    if(!c||!COLUMNS.includes(c.n)||seen.has(c.n))throw Error('Coluna SAFRA inválida');
    let getter, size;
    if(Array.isArray(c.v)&&Object.keys(c).length===2&&c.v.every(cell)){
      size=c.v.length;getter=i=>c.v[i];
    }else if(Array.isArray(c.d)&&Array.isArray(c.i)&&Object.keys(c).length===3&&
      c.d.length<=100000&&c.d.every(cell)&&c.i.every(i=>Number.isInteger(i)&&i>=-1&&i<c.d.length)){
      size=c.i.length;getter=i=>i>=0?c.d[i]:'';
    }else throw Error('Valores SAFRA inválidos');
    if(size<1||size>100000||(length!==-1&&size!==length))throw Error('Quantidade de linhas inválida');
    length=size;seen.set(c.n,getter);
  }
  if(!COLUMNS.every(k=>seen.has(k)))throw Error('Colunas SAFRA incompletas');
  const contract=seen.get('CD_NET'),city=seen.get('NM_CIDADE');
  if(!Array.from({length},(_,i)=>i).some(i=>/^\d{4,15}$/.test(contract(i))&&city(i).trim()))throw Error('Nenhum contrato válido');
  return length;
}
export function canAccess(user,permissions,write) {
  if(user?.status!=='active')return false;
  if(['admin','controller'].includes(user.role))return true;
  return user.role==='viewer'&&Array.isArray(permissions)&&permissions.includes(write?'backlog.operate':'backlog.view');
}

export const MANUAL_PROFILES = {NATAL:'natal',PARNAMARIM:'natal',FORTALEZA:'fortaleza',MOSSORO:'mossoro',RECIFE:'recife',OLINDA:'recife',JABOATAO:'recife','JABOATAO DOS GUARARAPES':'recife'};
export function validateClaim(b) {
  if(!Number.isInteger(b.revision)||b.revision<1||!(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(b.batch_id||''))||!Array.isArray(b.rows)||b.rows.length<1||b.rows.length>100)throw Error('Lote inválido');
  const keys=new Set();
  for(const r of b.rows){
    if(!r||typeof r!=='object'||MANUAL_PROFILES[r.city]!==r.profile||!/^\d{4,15}$/.test(r.contract||''))throw Error('Contrato ou cidade inválido');
    if(typeof r.bairro!=='string'||r.bairro.length>200)throw Error('Bairro inválido');
    for(const [field,limit] of [['epo',200],['technician',100],['agenda',80]])if(typeof r[field]!=='string'||!r[field].trim()||r[field].length>limit)throw Error('Dados de rota inválidos');
    const key=r.profile+'|'+r.contract;if(keys.has(key))throw Error('Contrato duplicado no lote');keys.add(key);
  }
  return b.rows.map(({profile,contract,city,bairro,epo,technician,agenda})=>({profile,contract,city,bairro,epo,technician,agenda}));
}
