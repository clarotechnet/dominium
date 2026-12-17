"""DOMINIUM operational adapter for the persistent adhesion engine.

Calls the server's existing TOA lookup and close service (not a browser or
stored session cookie). The Node subprocess has no transport privileges; it
only produces a plan from server evidence and the existing shared planner.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
from pathlib import Path

from adhesion_batch_engine import ReviewRequired, RetryRead


class AdhesionRuntimeAdapter:
    def __init__(self, *, profile, user, codes, lookup, orders, close, enabled,
                 planner: Path, node=None, mode=lambda profile: "live"):
        self.profile = profile
        self.user = user
        self.codes = codes
        self.lookup = lookup
        self.orders = orders
        self.close = close
        self.enabled = enabled
        self.mode = mode
        self.planner = planner
        self.node = node or os.getenv("DOMINIUM_NODE", "node")

    def authorize(self, claim):
        if not self.enabled():
            raise ReviewRequired("Motor de adesao desligado")
        if claim.get("mode", "live") != self.mode(claim["profile"]):
            raise ReviewRequired("Modo da fila nao corresponde a configuracao atual")
        profile = self.profile(claim["profile"])
        if not profile.close_enabled or not profile.official_close_enabled:
            raise ReviewRequired("Baixa oficial desabilitada nesta base")
        try:
            user = self.user(claim["actor_id"])
        except Exception as exc:
            raise RetryRead("Nao foi possivel revalidar o operador") from exc
        if (not isinstance(user, dict) or user.get("role") not in {"admin", "controller"}
                or user.get("status") != "active"
                or str(user.get("id")) != str(claim["actor_id"])):
            raise ReviewRequired("Operador da fila nao possui mais permissao de baixa")
        return user

    def report(self, claim):
        profile = self.profile(claim["profile"])
        try:
            return profile.close_report.public_state(dt.date.fromisoformat(claim["day"]))
        except Exception as exc:
            raise RetryRead("Nao foi possivel consultar o relatorio persistente") from exc

    @staticmethod
    def _scope(claim):
        return {"profile": claim["profile"], "date": claim["day"],
                "contract": claim["contract"]}

    @staticmethod
    def _read_result(response, source):
        status, data = response
        if status in {408, 409, 429, 502, 503, 504} or (
                status == 400 and "adhesion_activity_scope_unconfirmed" in str(data.get("error", ""))):
            raise RetryRead(f"{source} temporariamente indisponivel; somente leitura sera repetida")
        if status != 200 or data.get("ok") is False:
            raise ReviewRequired(f"{source}: {str(data.get('error', 'evidencia invalida'))[:350]}")
        return data

    def _fresh(self, claim):
        user = self.authorize(claim)
        data = self._read_result(self.orders(claim["profile"], claim["day"], user), "Imperium")
        if data.get("stale") is True or not isinstance(data.get("orders"), list):
            raise RetryRead("Lista atualizada de OS indisponivel")
        return data["orders"]

    def _run_planner(self, claim, action, **data):
        payload = {
            "action": action, **self._scope(claim),
            "closeCodes": self.codes(self.profile(claim["profile"])), **data,
        }
        try:
            process = subprocess.run([self.node, str(self.planner)],
                                     input=json.dumps(payload, ensure_ascii=False),
                                     encoding="utf-8", capture_output=True,
                                     check=False, timeout=45)
            result = json.loads(process.stdout)
        except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
            raise ReviewRequired("Planejador backend indisponivel; nenhuma baixa enviada") from exc
        if (process.returncode != 0 or result.get("ok") is not True
                or not isinstance(result.get("result"), dict)):
            raise ReviewRequired(str(result.get("error", "Planejador rejeitou a operacao"))[:600])
        return result["result"]

    def plan(self, claim, records):
        actor = self.authorize(claim)
        raw = self.lookup(claim["profile"], claim["day"], claim["contract"], actor)
        payload = self._read_result(raw, "TOA")
        orders = self._fresh(claim)
        return self._run_planner(claim, "plan", payload=payload,
                                 orders=orders, records=records)

    def prepare_send(self, claim, candidate):
        orders = self._fresh(claim)
        return self._run_planner(claim, "prepare", candidate=candidate, orders=orders)

    def send(self, claim, prepared):
        actor = self.authorize(claim)
        if claim.get("mode", "live") != "live":
            raise ReviewRequired("Simulacao nao pode enviar baixas")
        # The endpoint's full authorization, operation scope, material and
        # duplicate guards remain authoritative. No transport retry here.
        status, response = self.close(
            claim["profile"], prepared["id_os"], prepared["body"], actor)
        return {"request_id": response.get("request_id", ""), "status": status}
