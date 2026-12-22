"""Read-only official Imperium serial history, isolated from older relay clients."""
from __future__ import annotations

import json
import logging
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

RUNTIME = Path(r"C:\DominiumRuntime\Imperium\FerramentaImperiumDireto-OLLAMA")
PYTHON = Path(r"C:\DominiumRuntime\Python312\python.exe")
ENABLE_FILE = Path(r"C:\DominiumRuntime\DescRelay-20261010\state\serial-official-profiles.json")
PROFILES = {"natal", "fortaleza", "recife", "mossoro"}
SOURCE = "imperium_official_http"
READ_LOCK = threading.Lock()
SERIAL_PATTERN = re.compile(r"[A-Z0-9][A-Z0-9._/-]{3,49}\Z")


def enabled_profiles():
    if not ENABLE_FILE.is_file():
        return set()
    data = json.loads(ENABLE_FILE.read_text(encoding="utf-8"))
    profiles = data.get("profiles") if isinstance(data, dict) else None
    if (not isinstance(data, dict) or data.get("version") != 1 or
            not isinstance(profiles, list) or any(p not in PROFILES for p in profiles)):
        raise ValueError("Configuracao da consulta oficial invalida")
    return set(profiles)


def validate_request(serials, mode, profile):
    if profile not in PROFILES or mode not in {"analitico", "sintetico"}:
        raise ValueError("Base ou modo invalido")
    if (not isinstance(serials, list) or not 1 <= len(serials) <= 20 or
            any(not isinstance(s, str) or not SERIAL_PATTERN.fullmatch(s) for s in serials) or
            len(set(serials)) != len(serials)):
        raise ValueError("Seriais invalidos")


def normalize_history(result, serials, mode, profile):
    if (not isinstance(result, dict) or result.get("ok") is not True or
            result.get("profile") != profile or result.get("tipo") != ("A" if mode == "analitico" else "S")):
        raise ValueError("Resposta oficial sem base ou modo confirmado")
    data = result.get("data")
    records = data.get("data") if isinstance(data, dict) else None
    if not isinstance(records, list):
        raise ValueError("Resposta oficial sem lista de seriais")
    requested = set(serials)
    output = {}
    for row in records:
        if not isinstance(row, dict):
            raise ValueError("Registro oficial invalido")
        serial = str(row.get("Serial") or "").strip().upper()
        if serial not in requested or serial in output:
            raise ValueError("Imperium retornou serial diferente ou duplicado")
        movements = row.get("Movimentos")
        if not isinstance(movements, list):
            raise ValueError("Historico oficial sem lista de movimentos")
        clean = []
        for move in movements:
            if (not isinstance(move, dict) or not move.get("Data") or not move.get("Movimento")
                    or (move.get("Serial") and str(move["Serial"]).strip().upper() != serial)):
                raise ValueError("Movimentacao oficial invalida")
            if not isinstance(move.get("Id"), int) or not isinstance(move.get("Data"), str):
                raise ValueError("Data ou identificador de movimento invalido")
            clean.append({**move, "Serial": serial, "Smart": row.get("Smart") or ""})
        clean.sort(key=lambda m: (m["Data"], m["Id"]), reverse=True)
        output[serial] = {"source": SOURCE, "mode": mode, "serial": serial,
                          "verified": True, "count": len(clean), "movements": clean,
                          "boxes": [], "boxes_available": False}
    if set(output) != requested:
        raise ValueError("Imperium nao retornou todas as identidades solicitadas")
    return output


def verified_stock(result, serial, stock_id, stock_name, profile):
    if result.get("ok") is not True or result.get("profile") != profile:
        raise ValueError("Estoque oficial sem base confirmada")
    groups = result.get("data", {}).get("data")
    if not isinstance(groups, list):
        raise ValueError("Formato oficial de estoque invalido")
    for group in groups:
        items = group.get("Equipamentos")
        if not isinstance(items, list):
            raise ValueError("Grupo de estoque invalido")
        for item in items:
            serial_list = item.get("Serializados")
            if not isinstance(serial_list, list):
                raise ValueError("Lista de serializados invalida")
            for link in serial_list:
                equipment_serial = str(link.get("SerialNumber") or "").strip().upper()
                smart = str(link.get("Smart") or "").strip().upper()
                if serial in (equipment_serial, smart):
                    return {"found": True, "verified": True, "failed_stocks": 0, "scanned": 1,
                            "total_stocks": 1, "source": SOURCE,
                            "owner": {"stock_id": stock_id, "stock_name": stock_name},
                            "equipment": {"code": item.get("CodigoEquipamento"), "name": item.get("Equipamento"),
                                          "brand": item.get("Marca"), "group": group.get("Grupo")},
                            "stock_serial": {"serial": equipment_serial, "smart": smart}}
    return {"found": False, "verified": False, "failed_stocks": 0, "scanned": 1, "total_stocks": 1}


def read_official(api, serials, mode, profile, *, clock=time.monotonic):
    validate_request(serials, mode, profile)
    start = clock()
    queried = api.serial_movements({"tipo": "A" if mode == "analitico" else "S", "seriais": serials})
    histories = normalize_history(queried, serials, mode, profile)
    stocks = {}
    output = {}
    for serial, history in histories.items():
        live = {"found": False, "verified": False, "failed_stocks": 0}
        latest = history["movements"][0] if history["movements"] else None
        if latest:
            stock_id = latest.get("IdEstoqueDestino")
            name = latest.get("EstDestino")
            # Customer is not a technician stock; no custody inferred from movements.
            if type(stock_id) is int and 1 < stock_id < 1_000_000 and str(name).upper() != "CLIENTE":
                try:
                    if stock_id not in stocks:
                        if clock() - start > 30:
                            raise TimeoutError("Orcamento de consulta de estoque")
                        stocks[stock_id] = api.stock_balance(stock_id)
                    live = verified_stock(stocks[stock_id], serial, stock_id, name, profile)
                except Exception as exc:
                    logging.warning("Official stock verification unavailable: %s", type(exc).__name__)
                    live["failed_stocks"] = 1
        output[serial] = {"history": history, "live": live}
    return output


def query_official(serials, mode, profile):
    validate_request(serials, mode, profile)
    if not READ_LOCK.acquire(blocking=False):
        raise RuntimeError("Outra consulta oficial de seriais em andamento")
    try:
        result = subprocess.run(
            [str(PYTHON), "-B", str(Path(__file__).resolve()), "--worker"],
            input=json.dumps({"serials": serials, "mode": mode, "profile": profile}),
            encoding="utf-8", capture_output=True, timeout=80, cwd=RUNTIME,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False,
        )
        if result.returncode != 0:
            raise RuntimeError("Consulta oficial indisponivel")
        data = json.loads(result.stdout)
        if not isinstance(data, dict) or set(data) != set(serials):
            raise ValueError("Identidades oficiais divergentes")
        return data
    finally:
        READ_LOCK.release()


def worker():
    # A separate process selects the current four-tenant API client instead of
    # the older two-tenant module already imported by the relay. Credentials
    # are decrypted locally only; no DataSnap network calls are made.
    sys.path.insert(0, str(RUNTIME))
    from datasnap_client import load_credentials
    from imperium_http_api import ImperiumHTTPClient
    from imperium_official_read_pilot import ImperiumResources, standard_serial_profile

    request = json.load(sys.stdin)
    serials, mode, profile = request["serials"], request["mode"], request["profile"]
    validate_request(serials, mode, profile)
    selected = standard_serial_profile(RUNTIME, {"profile": [profile]}, path="/api/resources/serial-movements")
    credentials = load_credentials(RUNTIME / "config" / "imperium_http_credentials.dat")
    client = ImperiumHTTPClient(credentials["username"], credentials["password"], tenant=selected, timeout=25)
    data = read_official(ImperiumResources(client, tenant=selected), serials, mode, selected)
    print(json.dumps(data, ensure_ascii=True))


if __name__ == "__main__":
    if sys.argv[1:] != ["--worker"]:
        raise SystemExit(2)
    try:
        worker()
    except Exception as exc:
        logging.warning("Official serial worker: %s", type(exc).__name__)
        raise SystemExit(1)
