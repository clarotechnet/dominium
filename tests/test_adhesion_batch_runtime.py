import datetime as dt
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from adhesion_batch_engine import ReviewRequired, RetryRead
from adhesion_batch_runtime import AdhesionRuntimeAdapter


class RuntimeAdapterTests(unittest.TestCase):
    def setUp(self):
        self.day = dt.date.today().isoformat()
        self.claim = {"profile": "natal", "actor_id": 8, "day": self.day, "contract": "1234567"}
        self.actor = {"id": 8, "status": "active", "role": "controller"}
        self.profile = SimpleNamespace(close_enabled=True, official_close_enabled=True,
                                       close_report=Mock())
        self.user = Mock(return_value=self.actor)
        self.lookup = Mock()
        self.orders = Mock()
        self.close = Mock(return_value=(202, {"request_id": "r-1"}))
        self.enabled = Mock(return_value=True)
        self.adapter = AdhesionRuntimeAdapter(
            profile=lambda key: self.profile, user=self.user,
            codes=lambda profile: [{"code": "409", "productive": True}],
            lookup=self.lookup, orders=self.orders, close=self.close, enabled=self.enabled,
            planner=Path(__file__).resolve().parents[1] / "integrations/adhesion_batch/planner.cjs",
        )

    def test_revalidates_active_identity_and_gates_before_transport(self):
        self.enabled.return_value = False
        with self.assertRaises(ReviewRequired):
            self.adapter.authorize(self.claim)
        self.enabled.return_value = True
        self.profile.official_close_enabled = False
        with self.assertRaises(ReviewRequired):
            self.adapter.authorize(self.claim)
        self.profile.official_close_enabled = True
        for actor in [{"id": 8, "status": "disabled", "role": "controller"},
                      {"id": 8, "status": "active", "role": "viewer"},
                      {"id": 99, "status": "active", "role": "admin"}]:
            self.user.return_value = actor
            with self.assertRaises(ReviewRequired):
                self.adapter.authorize(self.claim)
        self.close.assert_not_called()

    def test_shadow_cannot_send_and_mode_change_requires_new_batch(self):
        self.adapter.mode = lambda profile: "shadow"
        self.adapter.authorize({**self.claim, "mode":"shadow"})
        with self.assertRaises(ReviewRequired):
            self.adapter.send({**self.claim, "mode":"shadow"}, {})
        self.adapter.mode = lambda profile: "live"
        with self.assertRaises(ReviewRequired):
            self.adapter.authorize({**self.claim, "mode":"shadow"})
        self.close.assert_not_called()

    def test_read_retry_does_not_touch_write(self):
        self.lookup.return_value = (502, {"ok": False})
        with self.assertRaises(RetryRead):
            self.adapter.plan(self.claim, [])
        self.close.assert_not_called()
        self.orders.assert_not_called()

    def test_actual_node_planner_and_authorized_transport_adapter(self):
        date = dt.date.fromisoformat(self.day)
        source = f"Atividades-NTL-DMV_{date:%d_%m_%y}.csv"
        order = {
            "id_os": 1, "num_os": "2600000001", "contract": self.claim["contract"],
            "status": "EM CAMPO", "service": "ADESAO - INSTALACAO DE ASSINATURA",
            "city": "NATAL", "operation_source": "toa_import", "approved_state_hash": "a"*64,
            "operation_identity": {"profile_key": "natal", "contract": self.claim["contract"],
                                   "activity_id": "100", "project_id": "test", "city": "NATAL"},
            "import_scope": {"expected_profile_key": "natal", "source_hash": "b"*64,
                             "source_file": source},
        }
        capture = {
            "aid": "100", "contract": self.claim["contract"], "route": "NTL-DMV",
            "scheduled_date": self.day, "activity_status": "completed",
            "decision": "candidate_after_validation", "materials_complete": True,
            "tasks": [{"os_number": order["num_os"], "status": "E", "close_code": "409"}],
            "imperium_matches": [order], "installed_equipment": [], "removed_equipment": [],
            "materials": [], "validation_errors": [], "operation_blockers": [],
        }
        self.lookup.return_value = (200, {"profile": "natal", "query_type": "contract",
                                         "resolved_contract": self.claim["contract"],
                                         "results": [capture]})
        self.orders.return_value = (200, {"orders": [order]})
        result = self.adapter.plan(self.claim, [])
        self.close.assert_not_called()
        prepared = self.adapter.prepare_send(self.claim, result["candidates"][0])
        self.assertEqual(prepared["body"]["operation_identity"], order["operation_identity"])
        self.assertEqual(prepared["body"]["materials"], [])
        self.assertEqual(self.adapter.send(self.claim, prepared)["request_id"], "r-1")
        self.close.assert_called_once_with("natal", 1, prepared["body"], self.actor)
        self.close.side_effect = OSError("uncertain network")
        with self.assertRaises(OSError):
            self.adapter.send(self.claim, prepared)
        self.assertEqual(self.close.call_count, 2)  # one call per explicit engine invocation


if __name__ == "__main__":
    unittest.main()
