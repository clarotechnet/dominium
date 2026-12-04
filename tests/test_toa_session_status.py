import unittest
from pathlib import Path
from unittest.mock import patch

from toa_secondary_session import TOASecondarySession
from toa_session_status import normalize_probe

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

    def test_absent_page(self):
        with patch("toa_secondary_session._toa_page", return_value=None), patch("toa_secondary_session.probe_page") as probe:
            state = TOASecondarySession(Path(".")).public_state()
            self.assertFalse(state["authenticated"])
            self.assertFalse(state["connected"])
            probe.assert_not_called()

if __name__ == "__main__":
    unittest.main()
