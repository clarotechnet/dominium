"""Regression tests for live Fortaleza adhesion scope, without opening a TOA session."""
import ast
import copy
from pathlib import Path
import unittest

APP = Path(__file__).resolve().parents[1] / "app.py"
TREE = ast.parse(APP.read_text(encoding="utf-8-sig"))
FUNCTIONS = {"_validate_fortaleza_batch_lookup", "_validate_recife_batch_lookup"}
NS = {}
exec(compile(ast.Module(body=[
    n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name in FUNCTIONS
], type_ignores=[]), str(APP), "exec"), NS)

DAY = "2026-12-16"
CONTRACT = "1234567"


def fixture():
    return {"source": "toa_secondary_chrome_cdp", "results": [{
        "contract": CONTRACT, "scheduled_date": DAY, "route_name": "FTZ-DMV_01",
        "city": "FORTALEZA", "aid": "1234", "activity_status": "complete",
        "current_toa_provider_confirmed": True,
    }]}


class FortalezaBatchScopeTests(unittest.TestCase):
    def validate(self, result):
        return NS["_validate_fortaleza_batch_lookup"](result, CONTRACT, DAY)

    def test_exact_scope(self):
        result = fixture()
        self.assertIs(self.validate(result), result)

    def test_reject_other_routes(self):
        for route in ("FTZ-DMV_ADM", "FTZ-DMV_01_VT", "FTZ-DMV_02", "JCR-DMV", "NTL-DMV", "PWM-DMV"):
            with self.subTest(route=route):
                result = fixture()
                result["results"][0]["route_name"] = route
                with self.assertRaises(ValueError):
                    self.validate(result)

    def test_reject_city(self):
        result = fixture()
        result["results"][0]["city"] = "NATAL"
        with self.assertRaises(ValueError):
            self.validate(result)

    def test_reject_date_contract_and_activity(self):
        for key, bad in (("scheduled_date", "2026-12-15"), ("contract", "99999"), ("aid", "")):
            result = fixture()
            result["results"][0][key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.validate(result)

    def test_reject_unconfirmed_executor_on_completed_activity(self):
        result = fixture()
        result["results"][0]["current_toa_provider_confirmed"] = False
        with self.assertRaises(ValueError):
            self.validate(result)

    def test_reject_cached_and_multiple_results(self):
        for result in (
            {"source": "cache", "results": fixture()["results"]},
            {"source": "toa_secondary_chrome_cdp", "results": fixture()["results"] * 2},
            {"source": "toa_secondary_chrome_cdp", "results": []},
        ):
            with self.assertRaises(ValueError):
                self.validate(result)

    def test_recife_still_uses_its_own_scope(self):
        result = fixture()
        with self.assertRaises(ValueError):
            NS["_validate_recife_batch_lookup"](result, CONTRACT, DAY)
        result["results"][0]["route_name"] = "JCR-DMV"
        result["results"][0]["city"] = "RECIFE"
        self.assertIs(NS["_validate_recife_batch_lookup"](result, CONTRACT, DAY), result)
