import datetime as dt
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from adhesion_batch_engine import AdhesionQueue
from app import PanelHandler, _adhesion_worker_lookup, _adhesion_worker_close


class AdhesionBackendRouteTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.queue = AdhesionQueue(Path(tmp.name)/"queue.sqlite3")
        self.adapter = Mock()
        self.engine = SimpleNamespace(queue=self.queue, adapter=self.adapter)
        self.actor = {"id": 8, "role": "controller", "status": "active"}
        self.day = dt.date.today().isoformat()

    def request(self, method, route, body=None, actor=None, enabled=True):
        response = []
        handler = PanelHandler.__new__(PanelHandler)
        handler.path = route
        handler.server = SimpleNamespace(adhesion_engine=self.engine)
        handler._security_preflight = Mock(return_value=True)
        handler._current_user = lambda: self.actor if actor is None else actor
        handler._body = lambda **kw: body or {}
        handler._auth_audit = Mock()
        handler._json = lambda status, payload: response.append((int(status), payload))
        with patch.dict(os.environ, {"DOMINIUM_ADHESION_BACKEND_ENABLED": "1" if enabled else "0"}):
            (handler.do_POST if method == "POST" else handler.do_GET)()
        handler._security_preflight.assert_called_once()
        return response[0]

    def test_disabled_and_viewer_cannot_submit_or_list(self):
        for method in ["GET", "POST"]:
            self.assertEqual(self.request(method, "/api/adhesion-jobs", enabled=False)[0], 503)
            self.assertEqual(self.request(method, "/api/adhesion-jobs",
                              actor={"id": 9, "role": "viewer", "status": "active"})[0], 403)
        self.adapter.authorize.assert_not_called()

    def test_submit_only_explicit_contracts_and_owner_controls_lifecycle(self):
        item = {"profile": "natal", "date": self.day, "contracts": ["1234567"]}
        self.assertEqual(self.request("POST", "/api/adhesion-jobs", {**item, "candidate": {}})[0], 409)
        status, res = self.request("POST", "/api/adhesion-jobs", item)
        self.assertEqual(status, 202)
        path = "/api/adhesion-jobs/" + res["job"]["id"]
        self.assertEqual(self.request("GET", path)[0], 200)
        self.assertEqual(self.request("GET", path,
                         actor={"id": 10, "role": "controller", "status": "active"})[0], 409)
        self.assertEqual(self.request("POST", path+"/pause")[1]["job"]["desired"], "paused")
        self.assertEqual(self.request("POST", path+"/resume")[1]["job"]["desired"], "running")
        self.assertEqual(self.request("POST", path+"/cancel")[1]["job"]["desired"], "canceled")

    def test_worker_uses_same_validated_routes_without_session_token(self):
        def lookup(sink, parsed):
            self.assertEqual(parsed.query, "profile=natal")
            self.assertEqual(sink._body()["adhesion_batch"], True)
            self.assertEqual(sink._current_user(), self.actor)
            sink._json(200, {"ok": True})

        def close(sink, parsed, id_os):
            self.assertEqual(parsed.query, "profile=natal")
            self.assertEqual(id_os, 1)
            self.assertEqual(sink._current_user(), self.actor)
            self.assertEqual(sink._body()["transport"], "official_http")
            sink._json(202, {"request_id": "r-1"})

        with patch.object(PanelHandler, "_toa_live_lookup_request", lookup):
            self.assertEqual(_adhesion_worker_lookup("natal", self.day, "1234567", self.actor),
                             (200, {"ok": True}))
        with patch.object(PanelHandler, "_order_close_request", close):
            self.assertEqual(_adhesion_worker_close("natal", 1, {"transport": "official_http"}, self.actor),
                             (202, {"request_id": "r-1"}))


if __name__ == "__main__":
    unittest.main()
