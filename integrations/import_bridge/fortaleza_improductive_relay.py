"""Authenticated relay adapter for the explicit Fortaleza improductive queue.

Caller is the existing private relay after its bearer authentication. The public
middleware binds the operator/controller identity from the authenticated session.
Never forward client-provided technician/stock fields or repeat a write.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import re
import threading
import time
import urllib.error
import urllib.request
from types import SimpleNamespace
from urllib.parse import unquote

from fortaleza_improductive import validate_body, verify_capture, normalized

EXTRA_CAPTURED_CODES = frozenset({"107","206","211","305"})

CONTROLLER_ID = "90321"
ROUTE = re.compile(r"/api/fortaleza-improductive/orders/([1-9][0-9]{0,9})/close\?profile=fortaleza")
BASE = "http://127.0.0.1:8765"
LOCK = threading.Lock()
STABLE_SCOPE_FIELDS = ("project_id", "source", "profile_key", "city_scope",
                       "cache_date", "id_os", "num_os", "contract", "id_service",
                       "service", "status")


class RelayError(Exception):
    def __init__(self, status, message, uncertain=False):
        super().__init__(message)
        self.status = status
        self.uncertain = uncertain

    def payload(self):
        return {"ok": False, "error": str(self), "uncertain": self.uncertain,
                "safe_to_retry": False}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_local(path, body=None, timeout=45, actor=""):
    # Paths are generated internally, not supplied by the browser.
    headers = {"Accept": "application/json"}
    if actor:
        # Existing audit convention; never send credentials to the operational endpoint.
        from urllib.parse import quote
        headers["X-Dominium-Actor"] = quote(actor)
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=True).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(BASE + path, headers=headers, data=data)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(req, timeout=timeout) as response:
            raw = response.read(16 * 1024 * 1024 + 1)
        if len(raw) > 16 * 1024 * 1024:
            raise ValueError("Resposta acima do limite")
        payload = json.loads(raw)
        if not isinstance(payload, dict) or payload.get("ok") is False:
            raise ValueError("Resposta operacional invalida")
        return payload
    except urllib.error.HTTPError as exc:
        if body is None and path.startswith("/api/orders?") and exc.code == 409:
            raise RelayError(409, "Imperium ocupado durante consulta") from None
        raise RelayError(502, "Operacao indisponivel; consulte o relatorio antes de repetir",
                         uncertain=body is not None and "/close?" in path) from None
    except (OSError, ValueError, urllib.error.URLError):
        raise RelayError(502, "Operacao indisponivel; consulte o relatorio antes de repetir",
                         uncertain=body is not None and "/close?" in path) from None


def read_fresh_orders(call, path, *, budget=35, wait=time.sleep, now=time.monotonic):
    """Wait on read-only contention. Never retry the close POST."""
    deadline = now() + budget
    while now() < deadline:
        remaining = deadline - now()
        try:
            payload = call(path, timeout=min(remaining, 25))
            if not isinstance(payload.get("orders"), list):
                raise RelayError(502, "Lista Imperium invalida")
            if payload.get("stale") is not True:
                return payload
        except RelayError as exc:
            if exc.status != 409:
                raise
        remaining = deadline - now()
        if remaining <= 0:
            break
        wait(min(2.0, remaining))
    raise RelayError(409, "Imperium ocupado; lista atualizada nao confirmada, nenhuma nova baixa autorizada")


def matching_orders(payload, os_number):
    if payload.get("stale") is True or not isinstance(payload.get("orders"), list):
        raise RelayError(409, "Lista Imperium desatualizada; nenhuma nova baixa enviada")
    return [o for o in payload["orders"]
            if isinstance(o, dict) and str(o.get("num_os")) == os_number]


def matching_report(payload, os_number):
    if not isinstance(payload.get("records"), list):
        raise RelayError(502, "Relatorio de baixa indisponivel")
    return [r for r in payload["records"]
            if isinstance(r, dict) and str(r.get("num_os")) == os_number]


def verify_operator(headers):
    role = headers.get("X-Dominium-Role", "")
    operator_id = headers.get("X-Dominium-Operator-Id", "")
    controller_id = headers.get("X-Dominium-Controller-Id", "")
    actor = unquote(headers.get("X-Dominium-Actor", ""))[:100]
    if (role not in {"admin", "controller"} or not re.fullmatch(r"[1-9]\d{0,14}", operator_id)
            or controller_id != CONTROLLER_ID or not actor or any(ord(c) < 32 for c in actor)):
        raise RelayError(403, "Identidade Imperium de Fortaleza nao validada")
    return actor, operator_id


def close_one(body, id_os, actor, *, call=request_local, today=None):
    today = today or dt.date.today()
    contract, os_number, aid, original_day = validate_body(body, "fortaleza", id_os, today)
    report_path = "/api/close-report?profile=fortaleza&date=" + today.isoformat()
    orders_path = ("/api/orders?profile=fortaleza&date=" + today.isoformat()
                   + "&status=field&service_type=all&wait_for_fresh=1")
    if matching_report(call(report_path), os_number):
        raise RelayError(409, "OS com tentativa anterior; confira o relatorio antes de repetir")
    capture = call("/api/toa-live/lookup?profile=fortaleza", {
        "query": contract, "expected_profile_key": "fortaleza", "expected_date": original_day,
    }, timeout=75)
    if capture.get("profile") != "fortaleza":
        raise RelayError(400, "Resposta TOA fora da cidade solicitada")
    order = SimpleNamespace(id_os=id_os, contract=contract, num_os=os_number)
    verify_capture(body, "fortaleza", order, today, capture)
    matches = capture["results"][0].get("imperium_matches")
    if not isinstance(matches, list) or len([
        m for m in matches if isinstance(m, dict) and str(m.get("contract")) == contract
        and str(m.get("num_os")) == os_number and str(m.get("id_os")) == str(id_os)
    ]) != 1:
        raise RelayError(400, "Vinculo TOA/Imperium da OS nao confirmado")

    rows = matching_orders(read_fresh_orders(call, orders_path), os_number)
    if len(rows) != 1:
        raise RelayError(409, "OS nao localizada de forma unica em campo")
    row = rows[0]
    if (str(row.get("id_os")) != str(id_os) or str(row.get("contract")) != contract
            or row.get("status") != "EM CAMPO" or normalized(row.get("city")) != "FORTALEZA"
            or row.get("operation_source") != "imperium_cache" or row.get("operation_blockers")):
        raise RelayError(409, "Estado atual da OS diverge; nenhuma baixa enviada")
    scope = row.get("manual_scope")
    if not isinstance(scope, dict) or any(
        scope.get(k) != body["manual_scope"].get(k) for k in STABLE_SCOPE_FIELDS
    ):
        raise RelayError(409, "Identidade da OS alterada; atualize a lista")
    fresh = {**body, "manual_scope": scope, "approved_state_hash": row.get("approved_state_hash")}
    validate_body(fresh, "fortaleza", id_os, today)
    # Existing report and operation gate still enforce durable deduplication.
    if matching_report(call(report_path), os_number):
        raise RelayError(409, "OS com tentativa anterior; nenhuma nova baixa enviada")
    # Forward only the known code-only fields to the existing private runtime.
    local_body = {k: fresh[k] for k in (
        "num_os", "code", "transport", "operation_source", "manual_scope",
        "approved_state_hash", "scheduled_date", "materials", "installed_equipment",
        "removed_equipment", "city",
    )}
    if str(fresh["code"]) in EXTRA_CAPTURED_CODES:
        # Only the authenticated scoped relay supplies these additional fields.
        # They permit the isolated captured-code runtime path, not stock writes.
        local_body = fresh.copy()
    logging.info("FTZ improdutiva: operador=%s contrato=%s os=%s codigo=%s",
                 actor, contract, os_number, body["code"])
    try:
        result = call(f"/api/orders/{id_os}/close?profile=fortaleza", local_body,
                      timeout=150, actor=actor)
        records = matching_report(call(report_path), os_number)
        confirmed = any(
            r.get("state") == "confirmed" and str(r.get("close_code")) == str(body["code"])
            and r.get("transport") == "datasnap" for r in records
        )
        if (result.get("ok") is not True or not confirmed
                or matching_orders(read_fresh_orders(call, orders_path), os_number)):
            raise RelayError(502, "Confirmacao inconclusiva; nao repetir a baixa", uncertain=True)
    except Exception as exc:
        logging.warning("FTZ improdutiva: resultado exige conferencia os=%s tipo=%s",
                        os_number, type(exc).__name__)
        raise RelayError(502, "Confirmacao inconclusiva; confira o relatorio antes de repetir",
                         uncertain=True) from None
    return {"ok": True, "confirmed": True, "num_os": os_number, "code": body["code"],
            "transport": "datasnap"}


def dispatch(handler):
    """Return False for every existing route; only handle our dedicated route."""
    if not handler.path.startswith("/api/fortaleza-improductive/"):
        return False
    match = ROUTE.fullmatch(handler.path)
    if handler.command != "POST" or not match:
        handler._json(404, {"ok": False, "error": "Rota improdutiva invalida"})
        return True
    try:
        actor, operator_id = verify_operator(handler.headers)
        body = handler._read_json()
        if not LOCK.acquire(blocking=False):
            raise RelayError(409, "Fila improdutiva ocupada; nenhuma baixa enviada")
        try:
            logging.info("FTZ improdutiva: operador_dominium=%s", operator_id)
            result = close_one(body, int(match.group(1)), actor)
        finally:
            LOCK.release()
        handler._json(200, result)
    except RelayError as exc:
        handler._json(exc.status, exc.payload())
    except ValueError as exc:
        handler._json(400, {"ok": False, "error": str(exc), "safe_to_retry": False})
    except Exception as exc:
        logging.warning("FTZ improdutiva: falha %s", type(exc).__name__)
        handler._json(502, {"ok": False, "error": "Falha operacional; confira o relatorio",
                            "uncertain": True, "safe_to_retry": False})
    return True
