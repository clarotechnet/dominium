"""Read-only Imperium queries for the four operational bases."""
from __future__ import annotations

import json
import re
import time
import urllib.request
from urllib.parse import urlencode

try:
    from .commission_official import BASES, RUNTIME_ROOT, official_http_module
except ImportError:
    from commission_official import BASES, RUNTIME_ROOT, official_http_module


def ensure(valid):
    if not valid:
        raise ValueError("Consulta oficial de OS inconsistente")


class Reader:
    def __init__(self, city, budget=40):
        from datasnap_client import load_credentials
        ensure(city in BASES)
        self.deadline = time.monotonic() + budget
        http = official_http_module()
        credentials = load_credentials(RUNTIME_ROOT / 'config' / 'imperium_http_credentials.dat')
        client = http.ImperiumHTTPClient(credentials['username'], credentials['password'],
                                         tenant=city, timeout=12)
        path = http.TENANT_PATHS[city][1]
        ensure(path == client._close_path and path.endswith('/ordemservico'))
        self.url = client.base_url + path
        self.client = client
        self.token = client.login()

    def _get(self, suffix):
        remaining = self.deadline - time.monotonic()
        ensure(remaining > 0)
        req = urllib.request.Request(self.url + suffix, headers={
            "Authorization": "Bearer " + self.token, "Accept": "application/json",
            "Cache-Control": "no-store"}, method="GET")
        with self.client._opener(req, timeout=min(15, remaining)) as resp:
            ensure(resp.status == 200)
            raw = resp.read(16 * 1024 * 1024 + 1)
        ensure(len(raw) <= 16 * 1024 * 1024)
        body = json.loads(raw)
        ensure(isinstance(body, dict) and isinstance(body.get('data'), list)
               and isinstance(body.get('meta'), dict))
        return body['data'], body['meta']

    def list_range(self, start, end):
        rows = {}
        for page in range(1, 201):
            batch, meta = self._get('?' + urlencode(dict(
                datainicio=start, datafim=end, tipodata='cadastro',
                tamanhopagina=500, pagina=page, ordem='asc')))
            ensure(all(type(meta.get(k)) is int for k in
                       ('pagina','tamanhopagina','totalregistros','totalpaginas')))
            if page == 1:
                total, pages = meta['totalregistros'], meta['totalpaginas']
                ensure(0 <= total <= 100000 and
                       (pages == (total+499)//500 or (total == 0 and pages == 1)))
            ensure(meta['pagina'] == page and meta['tamanhopagina'] == 500 and
                   meta['totalregistros'] == total and meta['totalpaginas'] == pages and
                   len(batch) == min(500, total-len(rows)))
            for row in batch:
                oid = row['idos']
                ensure(type(oid) is int and oid > 0 and oid not in rows
                       and start <= row['data'] <= end)
                rows[oid] = row
            if page >= pages:
                ensure(len(rows) == total)
                return rows
        raise ValueError("Excesso de paginas")

    def contract(self, contract):
        ensure(re.fullmatch(r'[0-9]{5,18}', contract))
        rows, meta = self._get('/contrato/' + contract)
        ensure(meta.get('contrato') == contract and type(meta.get('totalos')) is int
               and meta['totalos'] == len(rows))
        seen = set()
        for row in rows:
            oid = row['idos']
            ensure(type(oid) is int and oid > 0 and oid not in seen and
                   row['contrato'] == contract and
                   (row['status'] is None or
                    (type(row['status']) is int and row['status'] in (1, 2, 3, 4))) and
                   isinstance(row.get('data'), str) and
                   all(isinstance(row.get(k), list) for k in
                       ('equipamentosinstalados', 'equipamentosretirados',
                        'miscelaneas', 'historicostatus', 'niveisdesinal')))
            seen.add(oid)
        return rows
