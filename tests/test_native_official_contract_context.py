"""Native manual creation: strict official contract history, no live writes."""
import datetime as dt
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from bulk_orders import build_bulk_preview
from imperium_api import ImperiumAPI
from native_orders import NativeOrderProtocol

CONTRACT = "1234567"
TODAY = dt.date.today().isoformat()
ROW = dict(idos=123, contrato=CONTRACT, numos="7654321", idpessoacliente=4,
           cliente="CLIENTE TESTE", endereco="RUA TESTE", numero="100", complemento=None,
           bairro="CENTRO", cidade="FORTALEZA", uf="CE", cep="60000000", casaapto="C",
           tipolocal="CASA", data="2026-12-25", servico="RETIRADA FORA TOA", idservico=42,
           idinstalador=44, statusdescricao="CONCLUIDA")

class NativeOfficialContractContextTests(unittest.TestCase):
    def test_context_preserves_real_identity_and_newest_address(self):
        context = NativeOrderProtocol.context_from_official(
            [ROW, dict(ROW, idos=124, numos="7654322", endereco="RUA ANTIGA")], CONTRACT, "fortaleza")
        self.assertEqual((context.person_id, context.address, context.address_type), (4, "RUA TESTE", "CASA"))
        self.assertEqual(context.os_numbers, ("7654321", "7654322"))
        self.assertEqual(context.complement, "")
        apt = NativeOrderProtocol.context_from_official([dict(ROW, casaapto="A", tipolocal="APARTAMENTO")], CONTRACT, "fortaleza")
        self.assertEqual(apt.address_type, "APTO")

    def test_bad_scope_incomplete_latest_and_ambiguous_identity_fail_closed(self):
        invalid = [[], [dict(ROW, contrato="7654321")], [dict(ROW, uf="RN")],
                   [dict(ROW, endereco=None), ROW], [dict(ROW, idpessoacliente=0)],
                   [dict(ROW, cep="1234")], [dict(ROW, casaapto="", tipolocal="")],
                   [ROW, dict(ROW, idpessoacliente=99)]]
        for rows in invalid:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                NativeOrderProtocol.context_from_official(rows, CONTRACT, "fortaleza")

    def setup_api(self):
        reader = Mock()
        reader.by_contract.return_value = [ROW]
        reader.all_orders.return_value = []
        api = object.__new__(ImperiumAPI)
        api.profile_key = "fortaleza"
        api.flow_reader = lambda: reader
        api._operation_lock = threading.Lock()
        api.native_order_protocol = Mock(enabled=True)
        api.native_order_protocol.contains_os.return_value = False
        api.native_order_protocol.build_packet.side_effect = ValueError("INTERROMPER ANTES DA ESCRITA")
        api._native_contract_payload = Mock(side_effect=AssertionError("DataSnap lookup proibido"))
        api._client = Mock(side_effect=AssertionError("Nenhuma escrita permitida"))
        api.list_orders = Mock(side_effect=AssertionError("DataSnap listagem proibida"))
        preview = build_bulk_preview(CONTRACT, "TECNICO TESTE DESC", "fortaleza", service="RETIRADA FORA TOA")
        return api, reader, preview

    def test_registered_creation_builds_packet_from_official_history(self):
        api, reader, preview = self.setup_api()
        result = api.create_native_orders(preview, 44, "TECNICO TESTE DESC")
        self.assertEqual(result["not_imported"], 1)
        self.assertIn("INTERROMPER ANTES DA ESCRITA", result["orders"][0]["import_status"])
        context = api.native_order_protocol.build_packet.call_args.args[0]
        self.assertEqual((context.person_id, context.address), (4, "RUA TESTE"))
        reader.by_contract.assert_called_once_with(CONTRACT)
        api._client.assert_not_called()

    def test_missing_history_and_failed_api_never_fall_back_or_send(self):
        for action in ("empty", "error"):
            api, reader, preview = self.setup_api()
            if action == "empty":
                reader.by_contract.return_value = []
            else:
                reader.by_contract.side_effect = TimeoutError()
            result = api.create_native_orders(preview, 44, "TECNICO TESTE DESC")
            self.assertEqual(result["not_imported"], 1)
            api._native_contract_payload.assert_not_called()
            api.native_order_protocol.build_packet.assert_not_called()
            api._client.assert_not_called()

    def test_existing_today_and_old_duplicate_never_write(self):
        api, reader, preview = self.setup_api()
        number = preview.orders[0].os_number
        reader.all_orders.return_value = [dict(ROW, numos=number, data=TODAY, statusdescricao="EM CAMPO")]
        result = api.create_native_orders(preview, 44, "TECNICO TESTE DESC")
        self.assertEqual(result["already_existing"], 1)
        api._client.assert_not_called()
        api, reader, preview = self.setup_api()
        reader.by_contract.return_value = [dict(ROW, numos=number)]
        result = api.create_native_orders(preview, 44, "TECNICO TESTE DESC")
        self.assertIn("HISTORICO", result["orders"][0]["import_status"])
        api.native_order_protocol.build_packet.assert_not_called()
        api._client.assert_not_called()

if __name__ == "__main__":
    unittest.main()
