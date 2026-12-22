"""Official serial history contracts: no production data, requests or credentials."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integrations" / "serial_consult"))
from serial_official import normalize_history, read_official, verified_stock, SOURCE
from serial_service import consult_web_serials

SERIAL = "TEST00000001"
EMPTY = "TEST00000002"
MOVE = {"Id": 0, "Data": "2026-10-22T12:48:10", "Movimento": "PENDENTE DE ACEITE",
        "IdEstoqueDestino": 12, "EstDestino": "TESTE", "Equipamento": "DECODER"}
def provider(profile="natal", tipo="A", rows=None):
    return {"ok":True,"profile":profile,"tipo":tipo,"data":{"data": rows if rows is not None else [
        {"Serial": EMPTY, "Smart": None, "Movimentos": []},
        {"Serial": SERIAL, "Smart": "", "Movimentos": [MOVE]}]}}

class OfficialSerialTests(unittest.TestCase):
    def test_pending_and_empty_map_by_serial_not_position(self):
        for base in ("natal", "fortaleza", "recife", "mossoro"):
            for mode,tipo in (("analitico","A"),("sintetico","S")):
                result=normalize_history(provider(base,tipo),[SERIAL,EMPTY],mode,base)
                self.assertEqual(result[SERIAL]["movements"][0]["Id"],0)
                self.assertEqual(result[EMPTY]["count"],0)
                self.assertFalse(result[SERIAL]["boxes_available"])
                self.assertEqual(result[SERIAL]["source"],SOURCE)
    def test_wrong_city_or_missing_or_wrong_serial_fails(self):
        with self.assertRaises(ValueError):
            normalize_history(provider("recife"),[SERIAL,EMPTY],"analitico","natal")
        with self.assertRaises(ValueError):
            normalize_history(provider(rows=[{"Serial":SERIAL,"Movimentos":[]}]),[SERIAL,EMPTY],"analitico","natal")
        with self.assertRaises(ValueError):
            normalize_history(provider(rows=[{"Serial":"OTHER0000001","Movimentos":[]}]),[SERIAL],"analitico","natal")
    def test_stock_exact_serial_only(self):
        result={"ok":True,"profile":"natal","data":{"data":[{"Grupo":"DECODERS","Equipamentos":[
            {"CodigoEquipamento":"000123","Equipamento":"MODELO","Serializados":[{"SerialNumber":SERIAL,"Smart":""}]}]}]}}
        self.assertTrue(verified_stock(result,SERIAL,12,"TESTE","natal")["verified"])
        self.assertFalse(verified_stock(result,EMPTY,12,"TESTE","natal")["verified"])
    def test_stock_failure_does_not_discard_official_history(self):
        api=Mock()
        api.serial_movements.return_value=provider()
        api.stock_balance.side_effect=TimeoutError()
        result=read_official(api,[SERIAL,EMPTY],"analitico","natal")
        self.assertEqual(result[SERIAL]["history"]["count"],1)
        self.assertFalse(result[SERIAL]["live"]["verified"])
        self.assertEqual(result[SERIAL]["live"]["failed_stocks"],1)
        api.serial_movements.assert_called_once_with({"tipo":"A","seriais":[SERIAL,EMPTY]})
    def test_official_failure_does_not_fall_back(self):
        with patch("serial_official.enabled_profiles",return_value={"natal"}), patch(
            "serial_official.query_official",side_effect=TimeoutError()
        ), patch("serial_service.consult_serials") as legacy, patch("serial_service.local_references",return_value=[]):
            result=consult_web_serials(([SERIAL],"analitico","natal"))
        legacy.assert_not_called()
        self.assertEqual(result["failed_queries"],1)
        self.assertEqual(result["source"],SOURCE)
        self.assertIn("API oficial",result["results"][0]["history_error"])
    def test_unhomologated_city_keeps_legacy(self):
        with patch("serial_official.enabled_profiles",return_value={"natal"}), patch(
            "serial_service.consult_serials",return_value={"source":"legacy"}
        ) as legacy:
            self.assertEqual(consult_web_serials(([SERIAL],"analitico","recife"))["source"],"legacy")
        legacy.assert_called_once()
    def test_official_history_return_shape(self):
        hist=normalize_history(provider(),[SERIAL,EMPTY],"analitico","natal")
        data={s:{"history":v,"live":{"verified":False}} for s,v in hist.items()}
        with patch("serial_official.enabled_profiles",return_value={"natal"}), patch(
            "serial_official.query_official",return_value=data
        ), patch("serial_service.local_references",return_value=[]):
            result=consult_web_serials(([SERIAL,EMPTY],"analitico","natal"))
        self.assertEqual(result["failed_queries"],0)
        self.assertEqual(result["results"][0]["last_destination"]["movement"],"PENDENTE DE ACEITE")
        self.assertEqual(result["results"][1]["imperium"]["movements"],[])
        self.assertEqual(result["results"][0]["source"],SOURCE)

if __name__=="__main__":
    unittest.main()
