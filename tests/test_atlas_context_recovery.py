import unittest
from unittest.mock import Mock
from integrations.serial_consult import atlas_context_recovery as mod

def tab(id="test", path="/nethome/"):
    return {"id":id,"type":"page","url":"https://atlas.netservicos.com.br"+path}

class RecoveryTests(unittest.TestCase):
    def check(self, probes, *, targets=None, statuses=None, previous=None):
        reload=Mock()
        persist=Mock()
        result=mod.recover(previous or {},target_fn=Mock(side_effect=targets or [tab()]*5),
            probe_fn=Mock(side_effect=probes),status_fn=Mock(side_effect=statuses or [(False,50000)]*2),
            reload_fn=reload,save_fn=persist,sleep_fn=lambda _:None,now_fn=lambda:2000)
        return result,reload,persist

    def test_healthy_no_reload(self):
        r,load,_=self.check(["healthy"])
        self.assertEqual(r["state"],"healthy");load.assert_not_called()

    def test_invalidation_recovery(self):
        r,load,save=self.check(["invalidated","invalidated","healthy"])
        self.assertEqual(r["state"],"recovered");load.assert_called_once_with(tab())
        self.assertEqual(save.call_args_list[0].args[0]["state"],"reload_requested")
        self.assertEqual(r["last_reload_at"],2000)

    def test_pending_or_timeout_no_reload(self):
        for state in ["action_pending","bridge_unavailable","probe_timeout","not_eligible","not_injected","unknown"]:
            r,load,_=self.check([state])
            self.assertEqual(r["state"],state);load.assert_not_called()

    def test_bot_healthy_or_unreachable(self):
        for status in [(True,100),(False,100),None]:
            r,load,_=self.check(["invalidated"],statuses=[status])
            self.assertEqual(r["state"],"deferred_bot_not_stale");load.assert_not_called()

    def test_no_unique_target(self):
        r,load,_=self.check([],targets=[None])
        self.assertEqual(r["state"],"no_unique_nethome");load.assert_not_called()

    def test_cooldown(self):
        r,load,_=self.check(["invalidated"],previous={"last_reload_at":1800})
        self.assertEqual(r["state"],"cooldown");load.assert_not_called()

    def test_pending_at_second_probe(self):
        r,load,_=self.check(["invalidated","action_pending"])
        self.assertEqual(r["state"],"invalidation_not_confirmed");load.assert_not_called()

    def test_changed_target_no_reload(self):
        r,load,_=self.check(["invalidated","invalidated"],targets=[tab(),tab(),tab("another")])
        self.assertEqual(r["state"],"target_changed");load.assert_not_called()

    def test_recovery_without_health_not_success(self):
        r,load,_=self.check(["invalidated","invalidated","probe_timeout"])
        self.assertEqual(r["state"],"reloaded_unconfirmed");load.assert_called_once()

    def test_other_paths_hosts_and_types(self):
        self.assertTrue(mod.eligible_target(tab()))
        for t in (tab(path="/nethome/other.do"), {"type":"page","url":"https://clarobrasil.etadirect.com/"},{"type":"service_worker","url":tab()["url"]},tab(path="/nethome/?x=1")):
            self.assertFalse(mod.eligible_target(t))

if __name__=="__main__": unittest.main()
