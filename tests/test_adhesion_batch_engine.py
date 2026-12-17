import datetime as dt
import tempfile
import unittest
from pathlib import Path

from adhesion_batch_engine import (
    AdhesionEngine, AdhesionQueue, ClaimLost, QueueError, ReviewRequired,
    RetryRead, CONFIRMATION_SECONDS, LEASE_SECONDS,
)

DAY = "2026-12-17"
CONTRACT = "1234567"


class Clock:
    def __init__(self):
        self.now = dt.datetime(2026, 12, 17, 12, tzinfo=dt.timezone.utc).timestamp()
        self.day = dt.date.fromisoformat(DAY)

    def __call__(self):
        return self.now

    def today(self):
        return self.day

    def advance(self, seconds):
        self.now += seconds


class FakeAdapter:
    def __init__(self, clock):
        self.clock = clock
        self.records = []
        self.calls = []
        self.allowed = True
        self.send_state = "confirmed"
        self.plan_error = None
        self.fail_send = False
        self.ids = [10]

    def authorize(self, claim):
        if not self.allowed:
            raise ReviewRequired("Operador desativado")

    def report(self, claim):
        return {"ok": True, "date": claim["day"], "records": self.records}

    def plan(self, claim, records):
        if self.plan_error:
            raise self.plan_error
        confirmed = {r["id_os"] for r in records if r["state"] == "confirmed"}
        return {"candidates": [i for i in self.ids if i not in confirmed],
                "outcome": {"label": "Baixado", "detail": "Confirmacoes exatas"}}

    def prepare_send(self, claim, candidate):
        return {"id_os": candidate, "contract": claim["contract"],
                "body": {"num_os": str(2600000000+candidate), "code": "409",
                         "profile": claim["profile"], "transport": "official_http",
                         "adhesion_batch": True}}

    def send(self, claim, prepared):
        self.calls.append(prepared["id_os"])
        if self.fail_send:
            raise RuntimeError("disconnected after send")
        body = prepared["body"]
        request_id = "req-" + str(prepared["id_os"])
        stamp = dt.datetime.fromtimestamp(self.clock(), tz=dt.timezone.utc).isoformat()
        self.records.append({
            "id_os": prepared["id_os"], "num_os": body["num_os"],
            "contract": claim["contract"], "profile": claim["profile"],
            "report_date": claim["day"], "close_code": body["code"],
            "state": self.send_state, "safe_to_retry": False, "created_at": stamp, "request_id": request_id,
            "confirmed_at": stamp if self.send_state == "confirmed" else "",
        })
        return {"request_id": request_id}


class AdhesionEngineTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.TemporaryDirectory()
        self.addCleanup(self.root.cleanup)
        self.clock = Clock()
        self.path = Path(self.root.name) / "queue.sqlite3"
        self.queue = AdhesionQueue(self.path, clock=self.clock, today=self.clock.today)
        self.adapter = FakeAdapter(self.clock)
        self.engine = AdhesionEngine(self.queue, self.adapter, confirmation_wait_seconds=0)
        self.job = self.queue.create("natal", DAY, 9, [CONTRACT])

    def state(self, index=0):
        return self.queue.get(self.job["id"], 9)["contracts"][index]["state"]

    def restart(self):
        self.queue = AdhesionQueue(self.path, clock=self.clock, today=self.clock.today)
        self.engine = AdhesionEngine(self.queue, self.adapter, confirmation_wait_seconds=0)

    def test_explicit_list_city_date_and_owner(self):
        with self.assertRaises(QueueError):
            self.queue.create("mossoro", DAY, 9, [CONTRACT])
        with self.assertRaises(QueueError):
            self.queue.create("recife", "2026-12-16", 9, [CONTRACT])
        with self.assertRaises(QueueError):
            self.queue.create("natal", DAY, 10, [CONTRACT])
        with self.assertRaises(QueueError):
            self.queue.get(self.job["id"], 10)
        other = self.queue.create("recife", DAY, 10, [CONTRACT, CONTRACT])
        self.assertEqual(len(other["contracts"]), 1)
        self.assertEqual(self.queue.list(9)[0]["id"], self.job["id"])
        self.assertEqual(len(self.queue.list(9, admin=True)), 2)

    def test_shadow_uses_planner_but_never_opens_intent_or_sends(self):
        self.queue.action(self.job["id"], 9, "cancel")
        shadow = self.queue.create("natal", DAY, 9, [CONTRACT], mode="shadow")
        claim = self.queue.claim()
        prepared = self.adapter.prepare_send(claim, 10)
        with self.assertRaises(ReviewRequired):
            self.queue.begin_send(claim, prepared)
        self.queue.finish(claim, "queued")
        self.engine.run_once()
        got = self.queue.get(shadow["id"], 9)
        self.assertEqual(got["contracts"][0]["state"], "simulated")
        self.assertIn("409", got["contracts"][0]["detail"])
        self.assertEqual(got["sends"], [])
        self.assertEqual(self.adapter.calls, [])

    def test_confirmed_requires_report_and_multiple_orders_continue(self):
        self.adapter.ids = [10, 11]
        self.engine.run_once()
        self.assertEqual(self.state(), "done")
        self.assertEqual(self.adapter.calls, [10, 11])
        self.assertEqual([r["state"] for r in self.queue.get(self.job["id"], 9)["sends"]],
                         ["confirmed", "confirmed"])

    def test_pending_survives_restart_and_is_not_sent_twice(self):
        self.adapter.send_state = "pending"
        self.engine.run_once()
        self.assertEqual(self.state(), "waiting")
        self.assertTrue(self.queue.protects("natal", DAY, CONTRACT, 10))
        self.restart()
        self.clock.advance(11)
        self.engine.run_once()
        self.assertEqual(self.state(), "waiting")
        self.adapter.records[0].update(state="confirmed", confirmed_at="2026-12-17T12:00:30+00:00")
        self.clock.advance(11)
        self.engine.run_once()
        self.assertEqual(self.state(), "queued")
        self.engine.run_once()
        self.assertEqual(self.state(), "done")
        self.assertEqual(self.adapter.calls, [10])
        self.assertFalse(self.queue.protects("natal", DAY, CONTRACT, 10))

    def test_crash_before_intent_is_recovered_but_old_lease_cannot_write(self):
        old = self.queue.claim()
        self.assertIsNone(self.queue.claim())
        self.clock.advance(LEASE_SECONDS+1)
        self.restart()
        self.engine.run_once()
        self.assertEqual(self.adapter.calls, [10])
        with self.assertRaises(ClaimLost):
            self.queue.begin_send(old, self.adapter.prepare_send(old, 10))

    def test_crash_after_intent_without_receipt_never_replays(self):
        claim = self.queue.claim()
        self.queue.begin_send(claim, self.adapter.prepare_send(claim, 10))
        self.clock.advance(LEASE_SECONDS+1)
        self.restart()
        self.engine.run_once()
        self.assertEqual(self.state(), "waiting")
        self.clock.advance(CONFIRMATION_SECONDS+1)
        self.engine.run_once()
        self.assertEqual(self.state(), "uncertain")
        self.assertEqual(self.adapter.calls, [])
        with self.assertRaises(QueueError):
            self.queue.create("natal", DAY, 9, [CONTRACT])

    def test_disabling_motor_preserves_unknown_write_protection_not_queued_work(self):
        self.assertTrue(self.queue.protects("natal", DAY, CONTRACT, 10))
        self.assertFalse(self.queue.protects("natal", DAY, CONTRACT, 10, include_queued=False))
        self.adapter.send_state = "pending"
        self.engine.run_once()
        self.assertTrue(self.queue.protects("natal", DAY, CONTRACT, 10, include_queued=False))

    def test_uncertain_send_is_protected_across_operational_day_rollover(self):
        self.adapter.send_state = "pending"
        self.engine.run_once()
        self.clock.day += dt.timedelta(days=1)
        tomorrow = self.clock.day.isoformat()
        self.assertTrue(self.queue.protects("natal", tomorrow, CONTRACT, 10))
        with self.assertRaises(QueueError):
            self.queue.create("natal", tomorrow, 9, [CONTRACT])
        other = self.queue.create("natal", tomorrow, 9, ["2345678"])
        self.engine.run_once()
        self.assertEqual(self.queue.get(other["id"], 9)["contracts"][0]["state"], "review")
        self.assertEqual(self.adapter.calls, [10])

    def test_exception_after_intent_preserves_block(self):
        self.adapter.fail_send = True
        self.engine.run_once()
        self.assertEqual(self.state(), "waiting")
        self.clock.advance(11)
        self.engine.run_once()
        self.assertEqual(self.adapter.calls, [10])

    def test_different_city_or_date_cannot_confirm(self):
        self.adapter.send_state = "pending"
        self.engine.run_once()
        self.adapter.records[0].update(state="confirmed", profile="recife",
                                       confirmed_at="2026-12-17T12:00:05+00:00")
        self.clock.advance(11)
        self.engine.run_once()
        self.assertEqual(self.state(), "waiting")
        self.assertEqual(self.adapter.calls, [10])

    def test_contradictory_report_cannot_confirm_send(self):
        self.adapter.send_state = "pending"
        self.engine.run_once()
        self.adapter.records[0].update(state="confirmed", safe_to_retry=True,
                                       confirmed_at="not-a-timestamp")
        self.clock.advance(11)
        self.engine.run_once()
        self.assertEqual(self.state(), "waiting")
        self.assertEqual(self.adapter.calls, [10])

    def test_wrong_close_code_is_not_confirmed(self):
        self.adapter.send_state = "pending"
        self.engine.run_once()
        self.adapter.records[0].update(state="confirmed", close_code="533",
                                       confirmed_at="2026-12-17T12:00:05+00:00")
        self.clock.advance(11)
        self.engine.run_once()
        self.assertEqual(self.state(), "uncertain")
        self.assertTrue(self.queue.protects("natal", DAY, CONTRACT, 10))
        self.assertEqual(self.adapter.calls, [10])

    def test_pause_resume_and_cancel(self):
        self.queue.action(self.job["id"], 9, "pause")
        self.assertFalse(self.engine.run_once())
        self.queue.action(self.job["id"], 9, "resume")
        self.adapter.send_state = "pending"
        self.engine.run_once()
        self.queue.action(self.job["id"], 9, "cancel")
        self.assertEqual(self.state(), "waiting")
        self.adapter.records[0].update(state="confirmed", confirmed_at="2026-12-17T12:00:05+00:00")
        self.clock.advance(11)
        self.engine.run_once()
        self.assertEqual(self.state(), "canceled")
        self.assertEqual(self.adapter.calls, [10])

    def test_disabled_actor_and_date_rollover_never_send(self):
        self.adapter.allowed = False
        self.engine.run_once()
        self.assertEqual(self.state(), "review")
        self.assertEqual(self.adapter.calls, [])
        another = self.queue.create("natal", DAY, 9, ["2345678"])
        self.clock.day += dt.timedelta(days=1)
        self.assertFalse(self.engine.run_once())
        self.assertEqual(self.queue.get(another["id"], 9)["contracts"][0]["state"], "review")

    def test_retry_only_read_then_review(self):
        self.adapter.plan_error = RetryRead("Imperium ocupado")
        for _ in range(4):
            self.engine.run_once()
            self.clock.advance(150)
        self.assertEqual(self.state(), "review")
        self.assertEqual(self.adapter.calls, [])

    def test_wrong_transport_and_code_are_blocked_before_intent(self):
        claim = self.queue.claim()
        for key, value in [("transport", "datasnap"), ("code", "430"), ("profile", "recife"),
                           ("adhesion_batch", False)]:
            prepared = self.adapter.prepare_send(claim, 10)
            prepared["body"][key] = value
            with self.assertRaises(ReviewRequired):
                self.queue.begin_send(claim, prepared)
        self.assertEqual(self.queue.attempts(claim), [])

    def test_send_intent_is_unique_across_jobs(self):
        self.engine.run_once()
        self.adapter.records.clear()  # even if report disappears, the journal protects the OS
        again = self.queue.create("natal", DAY, 9, [CONTRACT])
        self.engine.run_once()
        self.assertEqual(self.queue.get(again["id"], 9)["contracts"][0]["state"], "review")
        self.assertEqual(self.adapter.calls, [10])


if __name__ == "__main__":
    unittest.main()
