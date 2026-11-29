import datetime as dt
import struct
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from fortaleza_datasnap_codes import (
    CAPTURED, definition, request_definition, guard, confirmed, close_captured,
)
from imperium_api import CloseCode
from tests.test_fortaleza_improductive import FortalezaImproductiveTests


class CapturedCodesTests(unittest.TestCase):
    def setUp(self):
        self.api = SimpleNamespace(profile_key="fortaleza", controller_id=90321, port=596)
        self.profile = SimpleNamespace(key="fortaleza", api=self.api)

    def test_exact_captured_suffix(self):
        samples = {
            "107": "08aaaa0aa8aaaa8aaaa8aaaaa8aaaaaaaaaaaaaaaa02080000000331303716454e5452414441204ec34f204155544f52495a4144410400e7bf0000030060601000050200000000c0",
            "206": "08aaaa0aa8aaaa8aaaa8aaaaa8aaaaaaaaaaaaaaaa021600000003323036135052c944494f2053454d204241434b424f4e450400e7bf0000030060601000050200000000c0",
            "211": "08aaaa0aa8aaaa8aaaa8aaaaa8aaaaaaaaaaaaaaaa0242010000033231311446414c5441204e41502f4e4150204c4f544144410300e7bf0000030060601000050200000000c0",
            "305": "08aaaa0aa8aaaa8aaaa8aaaaa8aaaaaaaaaaaaaaaa021d000000033330350f525541204ec34f20434142454144410300e7bf0000030060601000050200000000c0",
        }
        for code, sample in samples.items():
            d = definition(self.api, code, CloseCode)
            expected = bytes.fromhex(sample).replace(bytes.fromhex("e7bf0000"), struct.pack("<I", 90321))
            self.assertEqual(d.suffixes, (expected,))
            self.assertEqual(d.wire_code, code)
            self.assertEqual(d.code, code)
            self.assertFalse(d.productive)
            self.assertEqual(d.description, CAPTURED[code][1])
            self.assertFalse(d.requires_observation)

    def test_reject_unknown_wrong_controller_and_unscoped(self):
        for code in ("209", "409", "430", "106"):
            with self.assertRaises(ValueError):
                definition(self.api, code, CloseCode)
        for api in (
            SimpleNamespace(profile_key="natal", controller_id=90321, port=596),
            SimpleNamespace(profile_key="fortaleza", controller_id=1, port=596),
            SimpleNamespace(profile_key="fortaleza", controller_id=90321, port=212),
        ):
            with self.assertRaises(ValueError):
                definition(api, "107", CloseCode)
        fixture = FortalezaImproductiveTests()
        fixture.setUp()
        body = {**fixture.body, "code":"107", "manual_scope":{**fixture.body["manual_scope"],"status":"EM CAMPO"}}
        self.assertEqual(request_definition(self.profile, body, 9, fixture.today, CloseCode).code,"107")
        for updates in ({"fortaleza_improductive":False}, {"materials":[{}]}, {"installed_equipment":[{}]}, {"transport":"official_http"}, {"retry_of_request_id":"x"}):
            with self.assertRaises(ValueError):
                request_definition(self.profile, {**body,**updates}, 9, fixture.today, CloseCode)

    def test_only_single_code_only_builder_called(self):
        self.api._close_order_with_builder = Mock(return_value={"ok":True})
        self.api._build_apply_blob = Mock(return_value=b"blob")
        order=SimpleNamespace(status="EM CAMPO")
        d=definition(self.api,"211",CloseCode)
        self.assertEqual(close_captured(self.api, order,d),{"ok":True})
        self.api._close_order_with_builder.assert_called_once()
        args=self.api._close_order_with_builder.call_args.args
        self.assertIs(args[0],order)
        self.assertEqual(args[1],d)
        self.assertEqual(args[2](None,b"detail",d.suffixes[0]),b"blob")
        self.api._build_apply_blob.assert_called_once_with(b"detail",d.suffixes[0])

    def test_exact_identity_and_code_required(self):
        order=SimpleNamespace(id_os=9,num_os="2668212768",contract="5507751",id_service=43)
        text=lambda value:bytes([len(value)])+value.encode()
        record=struct.pack("<I",9)+text(order.num_os)+text(order.contract)+struct.pack("<I",43)
        class Api:
            profile_key="fortaleza"
            controller_id=90321
            port=596
            _detail_record=staticmethod(lambda d:record)
            _detail_close_code=staticmethod(lambda d:d.decode())
            _read_short_text=staticmethod(lambda r,p:(r[p+1:p+1+r[p]].decode(),p+1+r[p]))
        api=Api()
        d=definition(api,"107",CloseCode)
        self.assertTrue(confirmed(Api,order,b"107",d))
        self.assertFalse(confirmed(Api,order,b"409",d))
        self.assertFalse(confirmed(Api,SimpleNamespace(**{**vars(order),"id_os":10}),b"107",d))
        self.assertIsNone(guard(api,order,b"",d,ValueError))
        self.assertEqual(guard(api,order,b"107",d,ValueError),d)
        with self.assertRaises(ValueError):
            guard(api,order,b"409",d,ValueError)
