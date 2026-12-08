"""Collect native CSV through the authorized server gateway, without browser preference changes."""
import argparse
from datetime import datetime, timezone, timedelta
import json
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from .collector import archive_run
from .metrics import ROUTES

GATEWAY="http://127.0.0.1:9341"
PANEL="http://127.0.0.1:8765"
BRT=timezone(timedelta(hours=-3))
WAIT_SECONDS=300
POLL_SECONDS=10


class ImportBusy(RuntimeError):
    """Confirmed scheduled importer owns the TOA read window."""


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
        if status.get("ok") is not True or not isinstance(status.get("running"),bool):
            raise RuntimeError("Estado da importacao TOA incerto")
        if status["running"]:
            raise ImportBusy("Importacao TOA ativa")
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


def collect_waiting(root,day,*,run=collect,clock=time.monotonic,pause=time.sleep,
                    wait_seconds=WAIT_SECONDS,poll_seconds=POLL_SECONDS):
    """Retry only confirmed importer contention, always starting a fresh archive.
    A partially captured round stays quarantined by archive_run. Do not retry
    uncertain state, a failed gateway, invalid data, or an orphaned lock.
    """
    deadline=clock()+wait_seconds
    while True:
        try:
            return run(root,day)
        except ImportBusy:
            remaining=deadline-clock()
            if remaining<=0:
                raise
            pause(min(poll_seconds,remaining))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",required=True,type=Path)
    args=parser.parse_args()
    try:
        result=collect_waiting(args.root,datetime.now(BRT).date())
    except ImportBusy:
        print("IMPORT_BUSY_TIMEOUT",flush=True)
        raise SystemExit(75)
    print("CAPTURE_READY",result,flush=True)
