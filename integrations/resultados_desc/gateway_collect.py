"""Collect native CSV through the authorized server gateway, without browser preference changes."""
import argparse
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from .collector import archive_run
from .metrics import ROUTES

GATEWAY="http://127.0.0.1:9341"
PANEL="http://127.0.0.1:8765"
BRT=timezone(timedelta(hours=-3))


def read_json(url, timeout=10):
    with urlopen(url,timeout=timeout) as response:
        data=json.load(response)
    if not isinstance(data,dict) or data.get("ok") is not True:
        raise RuntimeError("Resposta operacional nao confirmada")
    return data


def gateway_exporter(day, request=read_json, now=None):
    clock=now or (lambda:datetime.now(BRT))
    def guard():
        if clock().date()!=day:
            raise ValueError("Coleta CSV somente da data corrente")
        status=request(PANEL+"/api/toa-automation")
        if status.get("ok") is not True or status.get("running") is not False:
            raise RuntimeError("Importacao TOA ativa ou incerta")
        health=request(GATEWAY+"/health")
        if health.get("ok") is not True or health.get("read_only") is not True or health.get("scope")!="disconnection":
            raise RuntimeError("Gateway DESC nao confirmado")
    guard()
    result=request(GATEWAY+"/toa/buckets")
    names=[r.get("name") for r in result.get("buckets",[]) if isinstance(r,dict)]
    if result.get("ok") is not True or any(names.count(route)!=1 for route in ROUTES):
        raise ValueError("Cinco buckets DESC nao confirmados")
    def export_one(route, requested, directory):
        if requested!=day or route not in ROUTES:
            raise ValueError("Rota ou data fora do escopo")
        guard()
        response=request(GATEWAY+"/toa/export?"+urlencode({"route":route,"date":day.isoformat()}),timeout=120)
        result=response.get("result")
        name=f"Atividades-{route}_{day:%d_%m_%y}.csv"
        if response.get("ok") is not True or not isinstance(result,dict) or result.get("route")!=route or result.get("format")!="csv" or result.get("filename")!=name:
            raise ValueError(f"{route}: gateway nao retornou o CSV nativo esperado")
        content=result.get("csv")
        if not isinstance(content,str) or not content.strip() or len(content)>15*1024*1024:
            raise ValueError(f"{route}: conteudo CSV ausente ou excessivo")
        guard()
        path=Path(directory)/name
        with path.open("xb") as f:
            f.write(content.encode("utf-8"))
        return path,{"source":"gateway_bucket_csv","route":route,"date":day.isoformat(),"format":"csv"}
    return export_one


def collect(root,day):
    return archive_run(root,day,gateway_exporter(day),source="gateway_bucket_csv")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",required=True,type=Path)
    args=parser.parse_args()
    result=collect(args.root,datetime.now(BRT).date())
    print("CAPTURE_READY",result,flush=True)
