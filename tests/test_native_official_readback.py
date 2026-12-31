"""Official native creation identity validation without a live write."""
import datetime as dt
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from imperium_api import ImperiumAPI, DataSnapError


class NativeOfficialReadbackTests(unittest.TestCase):
    def setUp(self):
        self.day = dt.date(2026, 12, 31)
        self.row = dict(idos=123, numos="1234567 1234567", contrato="1234567",
                        idservico=20, servico="RETIRADA FORA TOA", idinstalador=42,
                        statusdescricao="EM CAMPO", data=self.day.isoformat())
        self.reader = Mock()
        self.mock_api = SimpleNamespace(flow_reader=lambda: self.reader)

    def read(self, rows):
        self.reader.all_orders.return_value = rows
        return ImperiumAPI._native_order_official_match(
            self.mock_api, "1234567", "1234567 1234567", self.day,
            "RETIRADA FORA TOA", 42)

    def test_exact_manual_number_and_installer(self):
        order = self.read([self.row])
        self.assertEqual(order.id_os, 123)
        self.reader.all_orders.assert_called_once_with(
            datainicio=self.day.isoformat(), datafim=self.day.isoformat(),
            tipodata="cadastro", contrato="1234567", tamanhopagina=100)

    def test_not_found_does_not_confirm(self):
        self.assertIsNone(self.read([]))
        self.assertIsNone(self.read([{**self.row, "numos": "12345671"}]))

    def test_duplicate_wrong_contract_date_service_or_installer_never_confirm(self):
        for rows in ([self.row, self.row], *([dict(self.row, **change)] for change in (
            {"contrato": "7654321"}, {"data": "2026-12-30"}, {"idinstalador": 99},
            {"servico": "TROCA DE EQUIPAMENTO"}, {"idos": None}, {"idservico": 0}
        ))):
            with self.subTest(rows=rows), self.assertRaises(DataSnapError):
                self.read(rows)

    def test_incomplete_response_remains_uncertain(self):
        self.reader.all_orders.side_effect = TimeoutError("test")
        with self.assertRaises(DataSnapError):
            self.read([])


if __name__ == "__main__":
    unittest.main()
