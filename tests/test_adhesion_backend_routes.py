import datetime as dt
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from adhesion_batch_engine import AdhesionQueue
from app import PanelHandler, _adhesion_worker_lookup, _adhesion_worker_close, _adhesion_mode, _adhesion_route


class AdhesionBackendRouteTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.queue = AdhesionQueue(Path(tmp.name)/"queue.sqlite3")
        self.adapter = Mock()
        self.engine = SimpleNamespace(queue=self.queue, adapter=self.adapter)
        self.actor = {"id": 8, "role": "controller", "status": "active"}
        self.day = dt.date.today().isoformat()

    def request(self, method, route, body=None, actor=None, enabled=True, profile="natal", write=True):
        response = []
        handler = PanelHandler.__new__(PanelHandler)
        handler.path = route + "?profile=" + profile
        handler.server = SimpleNamespace(adhesion_engine=self.engine)
        handler._security_preflight = Mock(return_value=True)
        handler._current_user = lambda: self.actor if actor is None else actor
        handler._body = lambda **kw: body or {}
        handler._auth_audit = Mock()
        handler._json = lambda status, payload: response.append((int(status), payload))
        with patch.dict(os.environ, {"DOMINIUM_ADHESION_BACKEND_ENABLED": "1" if enabled else "0",
                                "DOMINIUM_ADHESION_BACKEND_PROFILES": "natal,recife",
                                "DOMINIUM_ADHESION_BACKEND_WRITE_PROFILES": "natal" if write else ""}):
            (handler.do_POST if method == "POST" else handler.do_GET)()
        handler._security_preflight.assert_called_once()
        return response[0]

    def test_disabled_and_viewer_cannot_submit_or_list(self):
        self.assertEqual(self.request("GET", "/api/adhesion-jobs", enabled=False)[1]["mode"], "legacy")
        self.assertEqual(self.request("POST", "/api/adhesion-jobs", enabled=False)[0], 503)
        for method in ["GET", "POST"]:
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
        self.assertEqual(self.request("GET", path, profile="recife")[0], 409)
        self.assertEqual(self.request("POST", path+"/cancel", profile="recife")[0], 409)
        self.assertEqual(self.request("POST", path+"/cancel", {"contract":"1234567"})[0], 409)
        self.assertEqual(self.request("GET", path,
                         actor={"id": 10, "role": "controller", "status": "active"})[0], 409)
        self.assertEqual(self.request("POST", path+"/pause")[1]["job"]["desired"], "paused")
        self.assertEqual(self.request("POST", path+"/resume")[1]["job"]["desired"], "running")
        self.assertEqual(self.request("POST", path+"/cancel")[1]["job"]["desired"], "canceled")

    def test_profile_mode_is_server_owned_and_shadow_never_automatically_promotes(self):
        body = {"profile": "natal", "date": self.day, "contracts": ["1234567"]}
        code, payload = self.request("POST", "/api/adhesion-jobs", body, write=False)
        self.assertEqual(code, 202)
        self.assertEqual(payload["job"]["mode"], "shadow")
        self.assertEqual(self.request("GET", "/api/adhesion-jobs")[1]["max_contracts"], 1)
        self.assertEqual(self.request("POST", "/api/adhesion-jobs", {**body, "contracts":["1234568","1234569"]})[0], 409)
        self.assertEqual(self.request("GET", "/api/adhesion-jobs", profile="fortaleza")[1]["mode"], "legacy")
        self.assertEqual(self.request("POST", "/api/adhesion-jobs", {**body, "mode": "live"}, write=False)[0], 409)
        for query in ("", "profile=natal&profile=recife", "profile=mossoro", "profile=natal&x=1"):
            self.assertFalse(_adhesion_route("GET", "/api/adhesion-jobs", query))
        self.assertTrue(_adhesion_route("GET", "/api/adhesion-jobs", "profile=natal"))
        with patch.dict(os.environ, {"DOMINIUM_ADHESION_BACKEND_ENABLED":"1",
                                    "DOMINIUM_ADHESION_BACKEND_PROFILES":"",
                                    "DOMINIUM_ADHESION_BACKEND_WRITE_PROFILES":"natal"}):
            self.assertEqual(_adhesion_mode("natal"), "legacy")

    def test_private_bridge_requires_valid_token_active_role_and_loopback(self):
        token = "test_only_" + "ABCxyz0123" * 4
        def check(headers, peer="127.0.0.1", route="/api/adhesion-jobs?profile=natal", actor=None):
            handler = PanelHandler.__new__(PanelHandler)
            handler.path = route
            handler.headers = headers
            handler.client_address = (peer, 1234)
            handler._json = Mock()
            with patch.dict(os.environ, {"DOMINIUM_ADHESION_RELAY_TOKEN": token}), \
                    patch("app.AUTH_STORE.get_user", return_value=actor or self.actor):
                result = handler._security_preflight("GET", route.split("?")[0])
                if result:
                    self.assertEqual(handler._current_user(), self.actor)
                return result
        headers = {"Authorization":"Bearer "+token, "X-Dominium-Operator-Id":"8",
                   "X-Dominium-Role":"controller"}
        self.assertTrue(check(headers))
        for changes in ({"Authorization":"Bearer invalid"}, {"X-Dominium-Operator-Id":"9"},
                        {"X-Dominium-Role":"admin"}, {"X-Dominium-Role":"viewer"}):
            self.assertFalse(check({**headers, **changes}))
        self.assertFalse(check(headers, peer="192.0.2.100"))
        self.assertFalse(check(headers, route="/api/adhesion-jobs?profile=natal&profile=recife"))
        self.assertFalse(check(headers, actor={**self.actor, "status":"disabled"}))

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
