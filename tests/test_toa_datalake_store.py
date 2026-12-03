import tempfile
import unittest
from pathlib import Path

from toa_datalake_store import TOADatalakeStore


class TOADatalakeStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TOADatalakeStore(Path(self.temp.name) / "toa.sqlite3")

    def tearDown(self):
        self.temp.cleanup()

    def test_incremental_detail_and_inventory(self):
        result = self.store.ingest({
            "profile": "natal",
            "activities": [{
                "id": "12345678", "contrato": "4253923", "bucket": "NTL-DMV",
                "tecnico_nome": "TECNICO TESTE", "atividade_data": "2026-08-12",
                "janela": "08:00 - 11:00", "orders": [{"id": "2650000001"}],
            }],
        })
        self.assertEqual(result["activities"], 1)
        self.assertEqual(self.store.detail_queue()["count"], 1)

        self.store.ingest({"details": [{
            "activity_id": "12345678", "contract": "4253923",
            "observation": "Sinal normalizado",
            "orders": [{"id": "2650000001", "codigo_baixa_id": "409"}],
            "installed_equipment": [{"serial": "ABC123", "description": "EMTA"}],
            "removed_equipment": [{"serial": "OLD123", "description": "DECODER"}],
            "materials": [{"code": "22056332", "description": "FITA ISOLANTE", "quantity": 1}],
        }]})
        record = self.store.record("4253923")
        self.assertTrue(record["summary"]["detail_complete"])
        self.assertEqual(record["orders"][0]["close_code"], "409")
        self.assertEqual(record["activities"][0]["observation"], "Sinal normalizado")
        self.assertEqual(record["inventory"]["installed"][0]["serial"], "ABC123")
        self.assertEqual(record["inventory"]["removed"][0]["serial"], "OLD123")
        self.assertEqual(record["inventory"]["material"][0]["code"], "22056332")

    def test_partial_detail_never_marks_complete_or_erases_inventory(self):
        self.store.ingest({"activities": [{"id": "12345678", "contract": "4253923"}]})
        self.store.ingest({"details": [{"activity_id": "12345678", "contract": "4253923",
                                        "observation": "parcial"}]})
        self.assertEqual(self.store.detail_queue()["count"], 1)
        self.store.ingest({"details": [{"activity_id": "12345678", "contract": "4253923",
            "orders": [{"id": "2650000001"}],
            "materials": [{"invid": "1", "code": "M1", "description": "Cabo", "quantity": 4}]}]})
        self.store.ingest({"details": [{"activity_id": "12345678", "contract": "4253923",
            "materials": [{"invid": "1"}], "detail_complete": False}]})
        record = self.store.record("4253923")
        self.assertFalse(record["summary"]["detail_complete"])
        self.assertEqual(record["inventory"]["material"][0]["quantity"], 4)
        self.assertEqual(record["inventory"]["material"][0]["description"], "Cabo")

    def test_only_verified_full_inventory_reconciles_and_foreign_items_block(self):
        self.store.ingest({"activities": [{"id": "12345678", "contract": "4253923"},
                                          {"id": "99999999", "contract": "4253999"}]})
        detail = {"activity_id": "12345678", "contract": "4253923",
                  "orders": [{"id": "2650000001"}], "installed_equipment": [],
                  "removed_equipment": [], "customer_equipment": [],
                  "materials": [{"invid": "1", "code": "M1", "quantity": 2}],
                  "validation": {"valid": True}, "inventory_snapshot_complete": True}
        self.store.ingest({"details": [detail]})
        foreign = {**detail, "materials": [{"invid": "2", "activity_id": "99999999", "code": "M2"}]}
        result = self.store.ingest({"details": [foreign]})
        self.assertIn("detail_inventory_scope_conflict:12345678", result["warnings"])
        self.assertEqual(len(self.store.record("4253923")["inventory"]["material"]), 1)
        self.assertFalse(self.store.record("4253923")["summary"]["detail_complete"])
        malformed = {**detail, "materials": [{"invid": "2", "code": "M2", "quantity": "invalid"}]}
        result = self.store.ingest({"details": [malformed]})
        self.assertIn("detail_inventory_snapshot_incomplete:12345678", result["warnings"])
        self.assertTrue(any(i["inventory_id"] == "1" for i in self.store.record("4253923")["inventory"]["material"]))
        self.store.ingest({"details": [{**detail, "materials": []}]})
        record = self.store.record("4253923")
        self.assertEqual(record["inventory"]["material"], [])
        self.assertTrue(record["summary"]["detail_complete"])

    def test_older_detail_does_not_replace_current_data(self):
        self.store.ingest({"observed_at":"2026-12-03T12:00:00-03:00", "activities":[
            {"id":"12345678","contract":"4253923"}]})
        result = self.store.ingest({"observed_at":"2026-12-03T11:00:00-03:00", "details":[
            {"activity_id":"12345678","contract":"4253923","orders":[],
             "materials":[], "observation":"antiga"}]})
        self.assertIn("detail_older_than_activity:12345678", result["warnings"])
        self.assertFalse(self.store.record("4253923")["summary"]["detail_complete"])

    def test_feed_preserves_profile_and_os(self):
        self.store.ingest({"activities": [{
            "id": "87654321", "contrato": "4253672", "bucket": "FTZ-DMV_01",
            "atividade_data": "2026-08-12", "orders": [{"id": "2650833229"}],
        }]})
        feed = self.store.feed(profile="fortaleza")
        self.assertEqual(feed["order_count"], 1)
        self.assertEqual(feed["orders"][0]["profile"], "fortaleza")
        self.assertEqual(feed["orders"][0]["os_number"], "2650833229")


if __name__ == "__main__":
    unittest.main()
