"""Validated interim commission report. Two official views, legacy contract/displacement only."""
from __future__ import annotations
import collections
import importlib.util
import os
import sys
import threading
import json
import urllib.request
from decimal import Decimal, InvalidOperation
from pathlib import Path

BASES = ('natal','fortaleza','mossoro','recife')
VALUES = ('Valor','ValorInstalador','ValorAuxiliar')
COUNTS = ('QtdContrato','QtdOs')
MAX_BYTES = 16 * 1024 * 1024
MAX_ROWS = 100000
RUNTIME_ROOT = Path(os.environ.get('DOMINIUM_IMPERIUM_RUNTIME_ROOT',r'C:\DominiumRuntime\Imperium\FerramentaImperiumDireto-OLLAMA'))
_HTTP_MODULE = None
_HTTP_LOCK = threading.Lock()

def official_http_module():
    # Several relay dependencies also import the historical DominiumMain client.
    # Load only the current four-base client under a private module alias.
    global _HTTP_MODULE
    with _HTTP_LOCK:
        if _HTTP_MODULE is not None:
            return _HTTP_MODULE
        name = '_dominium_commission_current_http'
        spec = importlib.util.spec_from_file_location(name,RUNTIME_ROOT/'imperium_http_api.py')
        if spec is None or spec.loader is None:
            raise RuntimeError('Cliente HTTP oficial indisponivel')
        module=importlib.util.module_from_spec(spec)
        sys.modules[name]=module
        try:
            spec.loader.exec_module(module)
            if not set(BASES).issubset(module.TENANT_PATHS):
                raise RuntimeError('Cliente HTTP oficial sem as quatro bases')
        except Exception:
            sys.modules.pop(name,None)
            raise
        _HTTP_MODULE=module
        return module

def decimal(v):
    if v is None or isinstance(v,bool):
        raise ValueError('Campo numerico de comissao ausente')
    try:
        d=Decimal(str(v))
    except InvalidOperation as e:
        raise ValueError('Campo numerico de comissao invalido') from e
    if not d.is_finite():
        raise ValueError('Campo numerico de comissao invalido')
    return d

def integer(v):
    d=decimal(v)
    if d != d.to_integral_value():
        raise ValueError('Identificador/contagem invalido')
    return int(d)

def flatten(payload):
    rows=payload if isinstance(payload,list) else payload.get('data') if isinstance(payload,dict) else None
    if not isinstance(rows,list) or len(rows)>MAX_ROWS:
        raise ValueError('Resposta oficial de comissao invalida')
    seen=set(); analytic=[]; synthetic=[]
    for item in rows:
        if not isinstance(item,dict) or not isinstance(item.get('NomeAbreviado'),str) or not isinstance(item.get('Comissoes'),list):
            raise ValueError('Instalador oficial invalido')
        installer=integer(item.get('IdInstalador'))
        if installer<=0 or installer in seen: raise ValueError('Instalador duplicado/invalido')
        seen.add(installer); sums={k:Decimal(0) for k in VALUES}; products=set()
        for p in item['Comissoes']:
            if not isinstance(p,dict) or not isinstance(p.get('Produto'),str):
                raise ValueError('Produto oficial invalido')
            product=integer(p.get('IdComissionamento'))
            if product in products: raise ValueError('Produto duplicado no instalador')
            products.add(product)
            v={k:decimal(p.get(k)) for k in VALUES}
            analytic.append({'IdInstalador':installer,'NomeAbreviado':item['NomeAbreviado'],'IdComissionamento':product,'Produto':p['Produto'],**{k:integer(p.get(k)) for k in COUNTS},**v})
            for k in VALUES:sums[k]+=v[k]
            if len(analytic)>MAX_ROWS:raise ValueError('Relatorio acima do limite')
        synthetic.append({'IdInstalador':installer,'NomeAbreviado':item['NomeAbreviado'],**sums})
    return synthetic,analytic

def merge_legacy(payload,legacy):
    synthetic,analytic=flatten(payload)
    old=legacy['DspListaInstaladores']; contracts=legacy['DspContratosComissInst']
    by_id={integer(x['IdInstalador']):x for x in old}
    if len(by_id)!=len(old) or set(by_id)!=set(x['IdInstalador'] for x in synthetic):
        raise ValueError('Instaladores oficiais divergem do relatorio original')
    for x in synthetic:
        y=by_id[x['IdInstalador']]
        if x['NomeAbreviado']!=y['NomeAbreviado'] or any(x[k].quantize(Decimal('.01'))!=decimal(y[k]).quantize(Decimal('.01')) for k in VALUES):
            raise ValueError('Totais oficiais de comissao divergentes')
        # Never infer missing displacement; preserve the actual native field.
        x['ValorDeslocamento']=y['ValorDeslocamento']
    return {'DspListaInstaladores':synthetic,'DspComissInstSint':analytic,'DspContratosComissInst':contracts}

def get_official(profile,start,end):
    from commission_reports import validate_range
    http=official_http_module()
    from datasnap_client import load_credentials
    validate_range(start,end)
    if profile not in BASES:raise ValueError('Cidade invalida')
    path=RUNTIME_ROOT/'config'/'imperium_http_credentials.dat'
    c=load_credentials(path)
    client=http.ImperiumHTTPClient(c['username'],c['password'],tenant=profile,timeout=60)
    prefix=http.TENANT_PATHS[profile][1].rsplit('/',1)[0]
    route=prefix+'/comissaoservicos/comissao/instaladores/'+start+'/'+end
    req=urllib.request.Request(client.base_url+route,headers={'Authorization':'Bearer '+client.login(),'Accept':'application/json','Cache-Control':'no-store'},method='GET')
    with client._opener(req,timeout=60) as response:
        if response.status!=200:raise ValueError('Consulta oficial de comissao falhou')
        raw=response.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('Relatorio acima do limite')
    return json.loads(raw,parse_float=Decimal)

def fetch_hybrid(profile,start,end,*,get_json=get_official,legacy_fetcher=None):
    if legacy_fetcher is None:
        from commission_reports import fetch_datasets
        legacy_fetcher=fetch_datasets
    payload=get_json(profile,start,end)
    legacy=legacy_fetcher(profile,start,end,dataset_names=('DspListaInstaladores','DspContratosComissInst'))
    return merge_legacy(payload,legacy)
