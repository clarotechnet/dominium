import copy
import unittest
from unittest.mock import Mock
from integrations.import_bridge.fortaleza_improductive_relay import RelayError, close_one, dispatch, verify_operator
from tests.test_fortaleza_improductive import FortalezaImproductiveTests
from scripts.install_fortaleza_improductive_relay import patch_relay

class RelayTests(unittest.TestCase):
    def setUp(self):
        f = FortalezaImproductiveTests()
        f.setUp()
        self.body, self.capture, self.today = f.body, f.payload, f.today
        self.body["manual_scope"].update(status="EM CAMPO", project_id="dominium", source="imperium_cache_v1", city_scope=["FORTALEZA"], id_service=1, service="ADESAO", cache_generation=1)
        self.capture["profile"] = "fortaleza"
        self.row = {"id_os":9, "contract":self.body["contract"], "num_os":self.body["num_os"], "city":"FORTALEZA", "status":"EM CAMPO", "operation_source":"imperium_cache", "operation_blockers":[], "manual_scope":copy.deepcopy(self.body["manual_scope"]), "approved_state_hash":"b"*64}
        self.row["manual_scope"].update(state_hash="b"*64, cache_generation=2)
        self.capture["results"][0]["imperium_matches"] = [self.row]
        self.sent, self.closed = [], False

    def call(self, path, body=None, **kwargs):
        if path.startswith("/api/close-report?"):
            return {"records":[{"num_os":self.body["num_os"],"state":"confirmed","close_code":self.body["code"],"transport":"datasnap"}] if self.closed else []}
        if path.startswith("/api/toa-live/lookup?"):
            return self.capture
        if path.startswith("/api/orders?"):
            return {"orders":[] if self.closed else [self.row],"stale":False}
        if path == "/api/orders/9/close?profile=fortaleza":
            self.sent.append(body)
            self.closed = True
            return {"ok":True}
        raise AssertionError(path)

    def run_one(self):
        return close_one(self.body,9,"Operador",call=self.call,today=self.today)

    def test_one_exact_write_then_no_duplicate(self):
        self.assertTrue(self.run_one()["confirmed"])
        self.assertEqual(len(self.sent),1)
        self.assertEqual(self.sent[0]["approved_state_hash"],"b"*64)
        self.assertEqual(self.sent[0]["materials"],[])
        self.assertEqual(self.sent[0]["transport"],"datasnap")
        self.assertNotIn("toa_activity_id",self.sent[0])
        with self.assertRaises(RelayError):
            self.run_one()
        self.assertEqual(len(self.sent),1)

    def test_captured_code_retains_validated_scope_and_never_retries(self):
        self.body["code"] = "211"
        self.capture["results"][0]["tasks"][0]["close_code"] = "211"
        self.assertEqual(self.run_one()["code"],"211")
        self.assertEqual(len(self.sent),1)
        self.assertEqual(self.sent[0]["fortaleza_improductive"],True)
        self.assertEqual(self.sent[0]["toa_activity_id"],self.body["toa_activity_id"])
        self.assertEqual(self.sent[0]["approved_state_hash"],"b"*64)
        self.assertEqual(self.sent[0]["manual_scope"]["state_hash"],"b"*64)
        for field in ("materials","installed_equipment","removed_equipment"):
            self.assertEqual(self.sent[0][field],[])
        with self.assertRaises(RelayError):
            self.run_one()
        self.assertEqual(len(self.sent),1)

    def test_unhomologated_209_never_reaches_runtime(self):
        self.body["code"] = "209"
        self.capture["results"][0]["tasks"][0]["close_code"] = "209"
        with self.assertRaises(ValueError):
            self.run_one()
        self.assertEqual(self.sent,[])

    def test_wrong_task_or_stock_no_write(self):
        for field,value in [("materials",[{}]),("tasks",[]),("imperium_matches",[])]:
            original=self.capture["results"][0][field]
            self.capture["results"][0][field]=value
            with self.subTest(field=field), self.assertRaises((RelayError,ValueError)):
                self.run_one()
            self.capture["results"][0][field]=original
        self.assertFalse(self.sent)

    def test_changed_scope_no_write(self):
        self.row["manual_scope"]["id_service"]=2
        with self.assertRaises(RelayError):
            self.run_one()
        self.assertFalse(self.sent)

    def test_lost_reply_never_retries(self):
        def lost(path,body=None,**kw):
            if "/close?" in path:
                self.sent.append(body)
                raise TimeoutError
            return self.call(path,body,**kw)
        with self.assertRaises(RelayError) as err:
            close_one(self.body,9,"Operador",call=lost,today=self.today)
        self.assertTrue(err.exception.uncertain)
        self.assertEqual(len(self.sent),1)

    def test_operator_and_route(self):
        h={"X-Dominium-Role":"controller","X-Dominium-Operator-Id":"5","X-Dominium-Controller-Id":"90321","X-Dominium-Actor":"Operador"}
        self.assertEqual(verify_operator(h),("Operador","5"))
        for key,value in [("X-Dominium-Role","viewer"),("X-Dominium-Controller-Id","362032"),("X-Dominium-Operator-Id","")]:
            with self.assertRaises(RelayError):
                verify_operator({**h,key:value})
        handler=Mock()
        handler.path="/api/disconnection/reports"
        self.assertFalse(dispatch(handler))
        handler.path="/api/fortaleza-improductive/orders/9/close?profile=natal"
        handler.command="POST"
        self.assertTrue(dispatch(handler))
        handler._read_json.assert_not_called()

    def test_patch_after_auth(self):
        original=("class Handler:\n    def _dispatch(self):\n        if not hmac.compare_digest(supplied,self.server.relay_token):\n            return\n        if not actor:\n            return\n        route = urlsplit(self.path)\n        return route\n")
        changed=patch_relay(original)
        self.assertEqual(patch_relay(changed),changed)
        self.assertLess(changed.index("if not actor:"),changed.index("dispatch_ftz_improductive"))
        self.assertTrue(changed.endswith("        return route\n"))


class ReadContentionTests(unittest.TestCase):
    def test_stale_and_409_then_success(self):
        from integrations.import_bridge.fortaleza_improductive_relay import read_fresh_orders
        values=iter([{"stale":True,"orders":[]},RelayError(409,"busy"),{"orders":[{"num_os":"123"}]}])
        clock=[0]
        calls=[]
        def read(path,**kwargs):
            calls.append(path)
            result=next(values)
            if isinstance(result,Exception):raise result
            return result
        result=read_fresh_orders(read,"/api/orders?profile=fortaleza",budget=15,now=lambda:clock[0],wait=lambda n:clock.__setitem__(0,clock[0]+n))
        self.assertEqual(len(calls),3)
        self.assertEqual(result["orders"][0]["num_os"],"123")

    def test_busy_deadline_no_write(self):
        from integrations.import_bridge.fortaleza_improductive_relay import read_fresh_orders
        clock=[0]
        calls=[]
        def read(path,**kwargs):
            calls.append(path)
            raise RelayError(409,"busy")
        with self.assertRaises(RelayError) as error:
            read_fresh_orders(read,"/api/orders?profile=fortaleza",budget=5,now=lambda:clock[0],wait=lambda n:clock.__setitem__(0,clock[0]+n))
        self.assertEqual(error.exception.status,409)
        self.assertFalse(error.exception.uncertain)
        self.assertTrue(all(x.startswith("/api/orders?") for x in calls))

    def test_nonbusy_failure_not_retried(self):
        from integrations.import_bridge.fortaleza_improductive_relay import read_fresh_orders
        calls=[]
        def read(path,**kwargs):
            calls.append(path)
            raise RelayError(502,"unavailable")
        with self.assertRaises(RelayError):
            read_fresh_orders(read,"/api/orders?profile=fortaleza")
        self.assertEqual(len(calls),1)
