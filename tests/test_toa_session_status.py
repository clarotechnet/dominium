import unittest
from pathlib import Path
from unittest.mock import patch

from toa_secondary_session import TOASecondarySession
from toa_session_status import normalize_probe, probe_page, probe_managed_state, STATUS_EXPRESSION

class SessionStatusTests(unittest.TestCase):
    def test_requires_actual_authentication(self):
        session = TOASecondarySession(Path("."))
        with patch("toa_secondary_session._toa_page", return_value={"url": "fixture"}):
            with patch("toa_secondary_session.probe_page", return_value=None):
                state = session.public_state()
                self.assertTrue(state["connected"])
                self.assertFalse(state["authenticated"])
                self.assertFalse(state["authentication_verified"])
            with patch("toa_secondary_session.probe_page", return_value={"authenticated":False,"ready":False,"busy":False,"login_required":True}):
                state = session.public_state()
                self.assertFalse(state["authenticated"])
                self.assertTrue(state["authentication_verified"])
                self.assertEqual(state["last_error"],"Login TOA necessario")
            with patch("toa_secondary_session.probe_page", return_value={"authenticated":True,"ready":True,"busy":True,"login_required":False}):
                state = session.public_state()
                self.assertTrue(state["authenticated"])
                self.assertTrue(state["collector_ready"])
                self.assertTrue(state["busy"])

    def test_invalid_probe_is_not_trusted(self):
        self.assertIsNone(normalize_probe({"authenticated":True}))
        self.assertIsNone(normalize_probe({"authenticated":True,"ready":True,"busy":False,"login_required":True}))

    def test_transient_failure_retries_but_observed_logout_does_not(self):
        online = {"authenticated": True, "ready": True, "busy": False, "login_required": False}
        login = {"authenticated": False, "ready": False, "busy": False, "login_required": True}
        with patch("toa_session_status._probe_page_once", side_effect=[None, online]) as attempt, patch("toa_session_status.time.sleep"):
            self.assertEqual(probe_page({"url": "fixture"}), online)
            self.assertEqual(attempt.call_count, 2)
        with patch("toa_session_status._probe_page_once", return_value=login) as attempt:
            self.assertEqual(probe_page({"url": "fixture"}), login)
            attempt.assert_called_once()
        with patch("toa_session_status._probe_page_once", return_value=None) as attempt, patch("toa_session_status.time.sleep"):
            self.assertIsNone(probe_page({"url": "fixture"}))
            self.assertEqual(attempt.call_count, 2)

    def test_dom_probe_is_read_only_and_unknown_is_not_logout(self):
        self.assertIn("!login && (document.readyState === 'loading' || !consolePage)", STATUS_EXPRESSION)
        self.assertNotIn(".value", STATUS_EXPRESSION)
        self.assertNotIn(".click(", STATUS_EXPRESSION)

    def test_managed_state_retry_does_not_reuse_stale_page(self):
        page = {"transport": "local_read_only_toa_session", "url": "https://example.invalid"}
        online = {"authenticated": True, "ready": True, "busy": True, "login_required": False}
        with patch("toa_session_status._managed_state_once", side_effect=[(page, None), (page, online)]) as probe, patch("toa_session_status.time.sleep"):
            self.assertEqual(probe_managed_state(), (page, online))
            self.assertEqual(probe.call_count, 2)
        with patch("toa_session_status._managed_state_once", side_effect=[(page, None), (None, None)]), patch("toa_session_status.time.sleep"):
            self.assertEqual(probe_managed_state(), (None, None))

    def test_absent_page(self):
        with patch("toa_secondary_session._toa_page", return_value=None), patch("toa_secondary_session.probe_page") as probe:
            state = TOASecondarySession(Path(".")).public_state()
            self.assertFalse(state["authenticated"])
            self.assertFalse(state["connected"])
            probe.assert_not_called()

if __name__ == "__main__":
    unittest.main()
