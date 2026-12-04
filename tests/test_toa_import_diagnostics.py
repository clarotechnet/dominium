import json
from pathlib import Path
import tempfile
import unittest

from toa_automation import TOAAutomation
from toa_import_diagnostics import import_issue_counts


class ImportDiagnosticTests(unittest.TestCase):
    def test_distinct_failure_categories(self):
        rows = [
            {"import_status": "NAO CONFIRMADA; NAO FOI REENVIADA"},
            {"import_status": "SERVI\u00c7O N\u00c3O ENCONTRADO"},
            {"status": "OS PREEXISTENTE; RESPOSTA INCOMPLETA; SINCRONIZACAO DE INSTALADOR NAO CONFIRMADA"},
            {"import_status": "RESULTADO NAO CONFIRMADO"},
            {"status": "DATA/INSTALADOR ATUALIZADO"},
            {"status": "IMPORTADA COM SUCESSO"}, None, {},
        ]
        self.assertEqual(import_issue_counts(rows), {
            "presence_unconfirmed":1, "service_not_found":1,
            "installer_sync_unconfirmed":1, "result_unconfirmed":1,
        })

    def test_restart_recovers_displayed_history_without_replaying_slot(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            old = TOAAutomation(root, lambda *_: {})
            entry = {"started_at":"2026-12-04T09:00:00","completed_at":"2026-12-04T09:12:06",
                     "source":"agendada","slot":"2026-12-04T09:00","ok":False,
                     "routes":[{"status":"parcial","not_imported":24}]}
            old._append_history(entry)
            new = TOAAutomation(root, lambda *_: self.fail("must not replay"))
            self.assertEqual(new.public_state()["last_run"], entry)
            self.assertIsNone(new.last_run)
            self.assertFalse(new.running)
            self.assertEqual(new.public_state()["history"][0],entry)

if __name__ == "__main__":
    unittest.main()
