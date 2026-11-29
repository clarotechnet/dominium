import copy
import datetime as dt
import unittest
from types import SimpleNamespace

from fortaleza_improductive import verify_capture, validate_body


class FortalezaImproductiveTests(unittest.TestCase):
    def setUp(self):
        self.today = dt.date(2026, 11, 29)
        self.order = SimpleNamespace(id_os=9, num_os="2668212768", contract="5507751")
        self.body = {
            "fortaleza_improductive": True, "contract": "5507751", "num_os": self.order.num_os,
            "toa_activity_id": "206609914", "code": "106", "transport": "datasnap",
            "operation_source": "imperium_cache", "scheduled_date": "2026-11-28",
            "city": "FORTALEZA", "materials": [], "installed_equipment": [], "removed_equipment": [],
            "approved_state_hash": "a"*64, "manual_scope": {
                "profile_key": "fortaleza", "id_os": 9, "num_os": self.order.num_os,
                "contract": "5507751", "cache_date": "2026-11-29", "state_hash": "a"*64,
            },
        }
        self.payload = {"ok": True, "results": [{
            "found": True, "contract": "5507751", "aid": "206609914", "city": "FORTALEZA",
            "scheduled_date": "2026-11-28", "activity_status": "complete", "route_name": "FTZ-DMV_01",
            "validation_errors": [], "operation_blockers": [], "installed_equipment": [],
            "removed_equipment": [], "materials": [], "tasks": [
                {"os_number": self.order.num_os, "status": "N", "close_code": "106"},
            ],
        }]}

    def test_historical_exact_code_only(self):
        self.assertTrue(verify_capture(self.body, "fortaleza", self.order, self.today, self.payload))

    def test_wrong_profile_or_productive_or_extra_fields_blocked(self):
        for profile, update in [("natal", {}), ("fortaleza", {"code": "409"}),
                                ("fortaleza", {"materials": [{"code": "123"}]}),
                                ("fortaleza", {"retry_of_request_id": "unsafe"})]:
            with self.subTest(update=update, profile=profile), self.assertRaises(ValueError):
                validate_body({**self.body, **update}, profile, 9, self.today)

    def test_divergence_and_missing_evidence_blocked(self):
        for field, value in [("aid", "123456"), ("city", "NATAL"), ("scheduled_date", "2026-11-29"),
                             ("route_name", "NTL-DMV"), ("activity_status", "started"),
                             ("validation_errors", ["error"]), ("materials", [{}]),
                             ("installed_equipment", [{}]), ("removed_equipment", [{}]),
                             ("tasks", []), ("found", False)]:
            payload = copy.deepcopy(self.payload)
            payload["results"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify_capture(self.body, "fortaleza", self.order, self.today, payload)

    def test_explicit_task_only_and_duplicate_blocked(self):
        for replacement in [
            {"os_number": self.order.num_os, "status": "E", "close_code": "106"},
            {"os_number": self.order.num_os, "status": "N", "close_code": "409"},
            {"os_number": self.order.num_os, "status": "N", "close_code": "106", "imperium_only": True},
        ]:
            payload = copy.deepcopy(self.payload)
            payload["results"][0]["tasks"] = [replacement]
            with self.assertRaises(ValueError):
                verify_capture(self.body, "fortaleza", self.order, self.today, payload)
        payload = copy.deepcopy(self.payload)
        payload["results"][0]["tasks"] *= 2
        with self.assertRaises(ValueError):
            verify_capture(self.body, "fortaleza", self.order, self.today, payload)
