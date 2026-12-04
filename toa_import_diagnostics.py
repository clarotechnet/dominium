"""Read-only classification of Imperium import responses, without replaying writes."""
from __future__ import annotations

import unicodedata


def import_issue_counts(rows):
    counts = {"presence_unconfirmed": 0, "service_not_found": 0,
              "installer_sync_unconfirmed": 0, "result_unconfirmed": 0}
    for row in rows or ():
        if not isinstance(row, dict):
            continue
        value = row.get("import_status") or row.get("status") or ""
        status = " ".join(unicodedata.normalize("NFKD", str(value)).encode(
            "ascii", "ignore").decode("ascii").upper().split())
        if "SINCRONIZACAO DE INSTALADOR NAO CONFIRMADA" in status:
            counts["installer_sync_unconfirmed"] += 1
        elif status.startswith("NAO CONFIRMADA;"):
            counts["presence_unconfirmed"] += 1
        elif "SERVICO NAO ENCONTRADO" in status:
            counts["service_not_found"] += 1
        elif status.startswith("RESULTADO NAO CONFIRMADO"):
            counts["result_unconfirmed"] += 1
    return counts
