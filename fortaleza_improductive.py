"""Strict, code-only Fortaleza batch eligibility. No write or stock side effects."""
from __future__ import annotations

import datetime as dt
import re
import unicodedata

SUPPORTED_CODES = frozenset({"101", "106", "107", "125", "206", "211", "305", "306", "312", "404"})
ROUTES = frozenset({"FTZ-DMV_01", "FTZ-DMV_01_VT", "FTZ-DMV_ADM"})
ALLOWED_BODY = frozenset({
    "fortaleza_improductive", "contract", "toa_activity_id", "num_os", "code",
    "transport", "operation_source", "manual_scope", "approved_state_hash",
    "scheduled_date", "materials", "installed_equipment", "removed_equipment", "city",
})


def normalized(value):
    return "".join(c for c in unicodedata.normalize("NFKD", str(value or "").strip().upper())
                   if not unicodedata.combining(c))


def validate_body(body, profile, id_os, today):
    if (not isinstance(body, dict) or body.get("fortaleza_improductive") is not True
            or profile != "fortaleza" or body.get("transport") != "datasnap"
            or set(body) - ALLOWED_BODY or str(body.get("code")) not in SUPPORTED_CODES
            or body.get("operation_source") != "imperium_cache"):
        raise ValueError("Lote DataSnap improdutivo restrito a Fortaleza")
    if any(body.get(k) != [] for k in ("materials", "installed_equipment", "removed_equipment")):
        raise ValueError("Lote improdutivo nao permite equipamentos ou materiais")
    contract, os_number, aid = (str(body.get(k) or "") for k in ("contract", "num_os", "toa_activity_id"))
    if not all(re.fullmatch(r"\d{5,18}", value) for value in (contract, os_number, aid)):
        raise ValueError("Identidade de contrato, OS ou atividade invalida")
    if normalized(body.get("city")) != "FORTALEZA":
        raise ValueError("Cidade divergente")
    scope = body.get("manual_scope")
    if (not isinstance(scope, dict) or scope.get("profile_key") != "fortaleza"
            or str(scope.get("id_os")) != str(id_os) or str(scope.get("num_os")) != os_number
            or str(scope.get("contract")) != contract
            or scope.get("state_hash") != body.get("approved_state_hash")
            or not re.fullmatch(r"[a-f0-9]{64}", str(body.get("approved_state_hash") or ""))):
        raise ValueError("Escopo atual da OS nao confirmado")
    if scope.get("cache_date") != today.isoformat():
        raise ValueError("Atualize a lista de hoje no Imperium")
    try:
        day = dt.date.fromisoformat(str(body.get("scheduled_date") or ""))
    except ValueError as exc:
        raise ValueError("Data TOA invalida") from exc
    if not 0 <= (today - day).days <= 30:
        raise ValueError("Data TOA fora do periodo de 30 dias")
    return contract, os_number, aid, day.isoformat()


def verify_capture(body, profile, order, today, payload):
    contract, os_number, aid, day = validate_body(body, profile, order.id_os, today)
    if str(order.contract) != contract or str(order.num_os) != os_number:
        raise ValueError("OS/contrato divergente no Imperium")
    if not isinstance(payload, dict) or payload.get("ok") is not True:
        raise ValueError("Consulta TOA indisponivel")
    results = payload.get("results")
    if not isinstance(results, list) or len(results) != 1 or not isinstance(results[0], dict):
        raise ValueError("Atividade TOA ambigua")
    a = results[0]
    if (str(a.get("contract")) != contract or str(a.get("aid")) != aid
            or normalized(a.get("city")) != "FORTALEZA" or a.get("scheduled_date") != day
            or normalized(a.get("activity_status")) not in {"COMPLETE", "COMPLETED", "CONCLUIDO", "CONCLUIDA"}
            or normalized(a.get("route_name")) not in ROUTES
            or a.get("found") is not True
            or not isinstance(a.get("validation_errors"), list) or a["validation_errors"]
            or a.get("operation_blockers") or a.get("materials_complete") is False):
        raise ValueError("Atividade TOA nao confirmada na cidade, data e rota solicitadas")
    if any(not isinstance(a.get(k), list) or a[k] for k in ("installed_equipment", "removed_equipment", "materials")):
        raise ValueError("Atividade possui movimentacao de equipamentos ou materiais")
    tasks = a.get("tasks")
    if not isinstance(tasks, list):
        raise ValueError("Tarefas TOA indisponiveis")
    exact = [t for t in tasks if isinstance(t, dict) and str(t.get("os_number")) == os_number
             and not t.get("imperium_only")]
    source_code = str(exact[0].get("close_code")) if len(exact) == 1 else ""
    if "ADM" not in normalized(a.get("route_name")):
        from adhesion_rules import imperium_code
        source_code = imperium_code(source_code)
    if (len(exact) != 1 or source_code != str(body["code"])
            or normalized(exact[0].get("status")) not in {"N", "NAO EXECUTADA", "NAO EXECUTADO", "NOT EXECUTED"}):
        raise ValueError("Codigo improdutivo explicito da OS nao confirmado no TOA")
    return True
