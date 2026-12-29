import datetime as dt
import unittest
from unittest.mock import Mock, patch

from integrations.serial_consult import order_reports as report
from integrations.serial_consult.official_orders_read import Reader
from desc_order_verifier import ContractReader, OrderCheckError, validate_order_check


class ReadTests(unittest.TestCase):
    def test_pagination_and_drift(self):
        api = Reader.__new__(Reader)
        day = "2026-12-28"
        first = [dict(idos=i+1, data=day) for i in range(500)]
        def page(n, rows):
            return rows, dict(pagina=n, totalpaginas=2, tamanhopagina=500, totalregistros=501)
        for tail in ([dict(idos=501, data=day)], [first[0]], [], [dict(idos=501, data="2026-12-27")]):
            api._get = Mock(side_effect=[page(1, first), page(2, tail)])
            if tail and tail[0] == dict(idos=501, data=day):
                self.assertEqual(len(api.list_range(day, day)), 501)
            else:
                with self.assertRaises(ValueError):
                    api.list_range(day, day)

    def test_grid_order_and_maintenance(self):
        def pair(i):
            native = {f:None for _,f,_ in report.COLUMNS}
            native.update(IdOs=i, NumOs=str(i), ObservacaoBaixa="preservar")
            row = {k:native[f] for f,k in report._BULK.items()}
            row["idos"] = i
            return native,row
        a,x = pair(1)
        b,y = pair(2)
        raw = {1:x,2:y}
        self.assertEqual(report.merge_official_rows([b,a],raw,"all"),[b,a])
        self.assertEqual(report.merge_official_rows([b],raw,"maintenance"),[b])
        with self.assertRaises(ValueError):
            report.merge_official_rows([b],raw,"all")
        x["numos"] = "9"
        with self.assertRaises(ValueError):
            report.merge_official_rows([b,a],raw,"all")

    def test_native_fallback_never_mixes_bad_page(self):
        with patch.object(report,"fetch_rows",return_value=[{"IdOs":7}]), \
             patch("integrations.serial_consult.official_orders_read.Reader",side_effect=TimeoutError):
            self.assertEqual(report.read_report("natal","2026-12-01","2026-12-01","all"),[{"IdOs":7}])

    def test_contract_reader_checks_installer_and_date(self):
        day = dt.date(2026,12,28)
        row = dict(contrato="123456789", numos="11", idos=11, data=day.isoformat(),
                   status=1, servico="TEST", instalador="A", idinstalador=2)
        payload = dict(profile_key="recife", contract=row["contrato"], os_numbers=["11"])
        self.assertEqual(validate_order_check(payload)[1],row["contrato"])
        api = Mock()
        api.contract.return_value = [row,dict(row,idos=12,status=2),dict(row,idos=13,data="2026-12-27")]
        reader = ContractReader(api,day,row["contrato"])
        orders = reader.list_orders(day,status="field",service_type="all")
        self.assertEqual(len(orders),1)
        self.assertEqual(reader.order_installer(orders[0])["installer_id"],2)
        row["codigobaixa"] = "430"
        with self.assertRaises(OrderCheckError):
            ContractReader(api,day,row["contrato"]).list_orders(day,status="field",service_type="all")

    def test_invalid_contract_metadata(self):
        api = Reader.__new__(Reader)
        api._get = Mock(return_value=([],{"contrato":"1234567","totalos":1}))
        with self.assertRaises(ValueError):
            api.contract("1234567")
        with self.assertRaises(ValueError):
            api.contract("invalid/value")
