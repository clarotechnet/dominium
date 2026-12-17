"""Durable, explicitly authorized adhesion queue (no automatic contract discovery).

The transport adapter must use the existing Imperium close endpoint and its
durable confirmation report. A write intent is committed *before* invoking it.
An interrupted/ambiguous write is reconciled by reading the report, never
replayed. No authentication/session tokens or full TOA snapshots are stored.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import json
import logging
import re
import sqlite3
import threading
import time
import uuid
from pathlib import Path

PROFILES = frozenset({"natal", "recife", "fortaleza"})
LEASE_SECONDS = 60
CONFIRMATION_SECONDS = 30 * 60
MAX_ATTEMPTS = 4
LOG = logging.getLogger(__name__)


class QueueError(ValueError):
    """Invalid, conflicting or unauthorized queue operation."""


class RetryRead(RuntimeError):
    """A read may be retried; never use for a transport submission."""


class ReviewRequired(RuntimeError):
    """The evidence is insufficient for an automatic write."""


class ClaimLost(QueueError):
    """The worker no longer owns the current claim."""


def _id(value, label):
    if isinstance(value, bool) or not re.fullmatch(r"[1-9][0-9]{0,16}", str(value or "")):
        raise QueueError(f"{label} invalido")
    return int(value)


def _contracts(values):
    if isinstance(values, str):
        values = re.split(r"[\s,;]+", values.strip())
    if not isinstance(values, list) or not 1 <= len(values) <= 1200:
        raise QueueError("Informe de 1 a 300 contratos")
    result = []
    for value in values:
        if not isinstance(value, str) or not re.fullmatch(r"\d{5,18}", value):
            raise QueueError("Contrato invalido")
        if value not in result:
            result.append(value)
    if len(result) > 300:
        raise QueueError("Informe de 1 a 300 contratos distintos")
    return result


def _text(value):
    return str(value or "")[:600]


def _fingerprint(body):
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False,
                                    separators=(",", ":")).encode()).hexdigest()


class AdhesionQueue:
    def __init__(self, path: Path, *, clock=time.time, today=dt.date.today):
        self.path = Path(path)
        self.clock = clock
        self.today = today
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS batches (
                    id TEXT PRIMARY KEY, profile TEXT NOT NULL, day TEXT NOT NULL,
                    actor_id INTEGER NOT NULL, desired TEXT NOT NULL, created REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS contracts (
                    batch_id TEXT NOT NULL REFERENCES batches(id),
                    profile TEXT NOT NULL, day TEXT NOT NULL, contract TEXT NOT NULL,
                    position INTEGER NOT NULL, state TEXT NOT NULL,
                    read_attempts INTEGER NOT NULL DEFAULT 0, due REAL NOT NULL,
                    token TEXT, lease REAL, detail TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY(batch_id, contract)
                );
                CREATE UNIQUE INDEX IF NOT EXISTS active_adhesion_contract
                    ON contracts(profile, day, contract)
                    WHERE state IN ('queued','preparing','waiting','reconciling','uncertain');
                CREATE TABLE IF NOT EXISTS sends (
                    batch_id TEXT NOT NULL, contract TEXT NOT NULL, profile TEXT NOT NULL,
                    day TEXT NOT NULL, id_os INTEGER NOT NULL, num_os TEXT NOT NULL,
                    code TEXT NOT NULL, fingerprint TEXT NOT NULL, state TEXT NOT NULL,
                    started REAL NOT NULL, request_id TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY(profile, day, id_os),
                    FOREIGN KEY(batch_id, contract) REFERENCES contracts(batch_id, contract)
                );
                CREATE UNIQUE INDEX IF NOT EXISTS unresolved_adhesion_os
                    ON sends(profile, id_os) WHERE state IN ('sending','pending');
            """)
            if "mode" not in {row["name"] for row in db.execute("PRAGMA table_info(batches)")}:
                # Existing experimental queues are never silently promoted to writes.
                db.execute("ALTER TABLE batches ADD COLUMN mode TEXT NOT NULL DEFAULT 'legacy'")

    @contextlib.contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=15, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def create(self, profile, day, actor_id, contracts, *, mode="live"):
        if mode not in {"live", "shadow"}:
            raise QueueError("Modo de fila invalido")
        if profile not in PROFILES or day != self.today().isoformat():
            raise QueueError("Cidade de adesao ou data operacional invalida")
        actor_id = _id(actor_id, "Operador")
        values = _contracts(contracts)
        batch_id, now = uuid.uuid4().hex, self.clock()
        try:
            with self._db() as db:
                placeholders = ",".join("?" for _ in values)
                if db.execute("SELECT 1 FROM sends WHERE profile=? AND contract IN (" +
                              placeholders + ") AND state IN ('sending','pending') LIMIT 1",
                              [profile, *values]).fetchone():
                    raise QueueError("Contrato possui envio nao conciliado, inclusive de data anterior")
                db.execute("INSERT INTO batches(id,profile,day,actor_id,desired,created,mode) "
                           "VALUES (?, ?, ?, ?, 'running', ?, ?)",
                           (batch_id, profile, day, actor_id, now, mode))
                db.executemany(
                    "INSERT INTO contracts(batch_id,profile,day,contract,position,state,due) "
                    "VALUES (?,?,?,?,?,'queued',?)",
                    [(batch_id, profile, day, c, i, now) for i, c in enumerate(values)])
        except sqlite3.IntegrityError as exc:
            raise QueueError("Contrato ja possui fila ativa ou baixa incerta nesta cidade/data") from exc
        return self.get(batch_id, actor_id)

    @staticmethod
    def _batch(db, batch_id, actor_id, admin=False):
        row = db.execute("SELECT * FROM batches WHERE id=?", (batch_id,)).fetchone()
        if row is None or (not admin and row["actor_id"] != actor_id):
            raise QueueError("Fila nao localizada")
        return row

    def get(self, batch_id, actor_id, admin=False):
        with self._db() as db:
            row = dict(self._batch(db, batch_id, actor_id, admin))
            row["contracts"] = [
                dict(r) for r in db.execute(
                    "SELECT contract,position,state,detail,read_attempts FROM contracts "
                    "WHERE batch_id=? ORDER BY position", (batch_id,))]
            row["sends"] = [
                dict(r) for r in db.execute(
                    "SELECT contract,id_os,num_os,code,state,request_id FROM sends "
                    "WHERE batch_id=? ORDER BY started", (batch_id,))]
            return row

    def list(self, actor_id, *, admin=False, profile=None):
        with self._db() as db:
            where = ["1=1"]
            params = []
            if not admin:
                where.append("actor_id=?")
                params.append(actor_id)
            if profile is not None:
                where.append("profile=?")
                params.append(profile)
            ids = [r["id"] for r in db.execute(
                "SELECT id FROM batches WHERE " + " AND ".join(where)
                + " ORDER BY created DESC LIMIT 30", params)]
        return [self.get(i, actor_id, admin) for i in ids]

    def protects(self, profile, day, contract, id_os, *, include_queued=True):
        """Keep manual routes from racing an active or uncertain motor contract."""
        with self._db() as db:
            return bool(db.execute(
                "SELECT 1 FROM contracts WHERE profile=? AND contract=? AND "
                 "((?=1 AND day=? AND state IN ('queued','preparing')) OR "
                "state IN ('waiting','reconciling','uncertain')) "
                "UNION ALL SELECT 1 FROM sends WHERE profile=? AND id_os=? "
                "AND state IN ('sending','pending') LIMIT 1",
                (profile, contract, int(include_queued), day, profile, id_os)).fetchone())

    def action(self, batch_id, actor_id, action, *, admin=False):
        if action not in {"pause", "resume", "cancel", "recheck"}:
            raise QueueError("Acao invalida")
        with self._db() as db:
            row = self._batch(db, batch_id, actor_id, admin)
            if action == "recheck":
                db.execute("UPDATE contracts SET state='waiting',due=? "
                           "WHERE batch_id=? AND state='uncertain'",
                           (self.clock(), batch_id))
            else:
                desired = {"pause": "paused", "resume": "running", "cancel": "canceled"}[action]
                if action == "resume" and (row["desired"] == "canceled" or
                                           row["day"] != self.today().isoformat()):
                    raise QueueError("Fila cancelada ou fora da data operacional")
                if row["desired"] == "canceled" and action != "cancel":
                    raise QueueError("Fila cancelada")
                db.execute("UPDATE batches SET desired=? WHERE id=?", (desired, batch_id))
                if desired == "canceled":
                    db.execute("UPDATE contracts SET state='canceled',detail='Cancelada antes do envio' "
                               "WHERE batch_id=? AND state='queued'", (batch_id,))
        return self.get(batch_id, actor_id, admin)

    def _unresolved(self, db, claim):
        return db.execute(
            "SELECT * FROM sends WHERE batch_id=? AND contract=? "
            "AND state IN ('sending','pending') ORDER BY started",
            (claim["batch_id"], claim["contract"])).fetchall()

    def _owned(self, db, claim):
        row = db.execute("SELECT c.*,b.desired,b.actor_id,b.mode FROM contracts c "
                         "JOIN batches b ON b.id=c.batch_id WHERE c.batch_id=? AND c.contract=?",
                         (claim["batch_id"], claim["contract"])).fetchone()
        if (row is None or row["token"] != claim["token"] or
                row["state"] not in {"preparing", "reconciling"} or
                row["lease"] < self.clock()):
            raise ClaimLost("Lease da fila expirado")
        return row

    def claim(self):
        now = self.clock()
        with self._db() as db:
            expired = db.execute("SELECT c.*,b.desired FROM contracts c JOIN batches b "
                                 "ON b.id=c.batch_id WHERE state IN ('preparing','reconciling') "
                                 "AND lease<?", (now,)).fetchall()
            for row in expired:
                state = ("waiting" if self._unresolved(db, row) else
                         "canceled" if row["desired"] == "canceled" else "queued")
                db.execute("UPDATE contracts SET state=?,token=NULL,lease=NULL,due=?,"
                           "detail='Recuperada apos interrupcao; envio anterior nunca repetido' "
                           "WHERE batch_id=? AND contract=?",
                           (state, now, row["batch_id"], row["contract"]))
            if db.execute("SELECT 1 FROM contracts WHERE state IN "
                          "('preparing','reconciling') LIMIT 1").fetchone():
                return None
            db.execute("UPDATE contracts SET state='review',detail='Data operacional encerrada' "
                       "WHERE state='queued' AND day<>?", (self.today().isoformat(),))
            row = db.execute(
                "SELECT c.*,b.desired,b.actor_id,b.mode FROM contracts c JOIN batches b ON b.id=c.batch_id "
                "WHERE c.due<=? AND (c.state='waiting' OR "
                "(c.state='queued' AND b.desired='running')) "
                "ORDER BY CASE WHEN c.state='waiting' THEN 0 ELSE 1 END,b.created,c.position LIMIT 1",
                (now,)).fetchone()
            if row is None:
                return None
            result = dict(row)
            result["token"] = uuid.uuid4().hex
            result["state"] = "reconciling" if row["state"] == "waiting" else "preparing"
            db.execute("UPDATE contracts SET state=?,token=?,lease=? WHERE batch_id=? AND contract=?",
                       (result["state"], result["token"], now+LEASE_SECONDS,
                        row["batch_id"], row["contract"]))
            return result

    def heartbeat(self, claim):
        with self._db() as db:
            self._owned(db, claim)
            db.execute("UPDATE contracts SET lease=? WHERE batch_id=? AND contract=?",
                       (self.clock()+LEASE_SECONDS, claim["batch_id"], claim["contract"]))

    def active(self, claim):
        with self._db() as db:
            row = self._owned(db, claim)
            return row["desired"] == "running" and row["day"] == self.today().isoformat()

    def attempts(self, claim):
        with self._db() as db:
            self._owned(db, claim)
            return [dict(r) for r in self._unresolved(db, claim)]

    def begin_send(self, claim, prepared):
        # This is the only path from a planner to transport. Validate scope and
        # durably reserve the OS independently of job/contract retries.
        body = prepared["body"]
        id_os = _id(prepared["id_os"], "IdOS")
        num_os, code = str(body.get("num_os") or ""), str(body.get("code") or "")
        if (not re.fullmatch(r"\d{5,18}", num_os) or not re.fullmatch(r"\d{3}", code)
                or code in {"410", "430"} or body.get("transport") != "official_http"
                or body.get("adhesion_batch") is not True or body.get("profile") != claim["profile"]
                or prepared.get("contract") != claim["contract"]):
            raise ReviewRequired("Escopo do envio divergente")
        with self._db() as db:
            row = self._owned(db, claim)
            if (row["mode"] != "live" or row["desired"] != "running"
                    or row["day"] != self.today().isoformat() or self._unresolved(db, claim)):
                raise ReviewRequired("Fila pausada, fora da data ou com baixa nao conciliada")
            try:
                db.execute("INSERT INTO sends(batch_id,contract,profile,day,id_os,num_os,code,"
                           "fingerprint,state,started) VALUES (?,?,?,?,?,?,?,?,'sending',?)",
                           (claim["batch_id"], claim["contract"], claim["profile"],
                            claim["day"], id_os, num_os, code, _fingerprint(body), self.clock()))
            except sqlite3.IntegrityError as exc:
                raise ReviewRequired("IdOS ja possui tentativa permanente no motor; nao reenviar") from exc

    def save_request(self, claim, id_os, request_id):
        with self._db() as db:
            self._owned(db, claim)
            db.execute("UPDATE sends SET state='pending',request_id=? WHERE batch_id=? "
                       "AND contract=? AND id_os=? AND state='sending'",
                       (_text(request_id), claim["batch_id"], claim["contract"], id_os))

    def settle(self, claim, id_os, state):
        if state not in {"confirmed", "review"}:
            raise QueueError("Estado de conciliacao invalido")
        with self._db() as db:
            self._owned(db, claim)
            db.execute("UPDATE sends SET state=? WHERE batch_id=? AND contract=? "
                       "AND id_os=? AND state IN ('sending','pending')",
                       (state, claim["batch_id"], claim["contract"], id_os))

    def finish(self, claim, state, detail="", *, delay=0, read_retry=False):
        with self._db() as db:
            row = self._owned(db, claim)
            if self._unresolved(db, claim) and state != "uncertain":
                state = "waiting"
            if state == "queued" and row["desired"] == "canceled":
                state = "canceled"
            tries = row["read_attempts"] + int(read_retry)
            if state == "queued" and read_retry and tries >= MAX_ATTEMPTS:
                state = "review"
            db.execute("UPDATE contracts SET state=?,detail=?,due=?,token=NULL,lease=NULL,"
                       "read_attempts=? WHERE batch_id=? AND contract=?",
                       (state, _text(detail), self.clock()+delay, tries,
                        claim["batch_id"], claim["contract"]))


def _report_records(report, claim):
    if (not isinstance(report, dict) or report.get("ok") is not True
            or report.get("date") != claim["day"] or not isinstance(report.get("records"), list)):
        raise RetryRead("Relatorio de baixas indisponivel")
    return [r for r in report["records"] if isinstance(r, dict)
            and r.get("profile") == claim["profile"]
            and r.get("report_date") == claim["day"]
            and str(r.get("contract")) == claim["contract"]]


def _matching(records, id_os, num_os):
    return [r for r in records if str(r.get("id_os")) == str(id_os)
            and str(r.get("num_os")) == str(num_os)]


def _is_confirmed(record):
    if record.get("state") != "confirmed" or record.get("safe_to_retry") is not False:
        return False
    try:
        value = dt.datetime.fromisoformat(str(record.get("confirmed_at") or "").replace("Z", "+00:00"))
        return value.tzinfo is not None
    except (TypeError, ValueError):
        return False


def _confirmation(records, attempt):
    matches = _matching(records, attempt["id_os"], attempt["num_os"])
    if attempt.get("request_id"):
        matches = [r for r in matches if r.get("request_id") == attempt["request_id"]]
    else:
        def recent(r):
            try:
                created = dt.datetime.fromisoformat(str(r.get("created_at", "")).replace("Z", "+00:00"))
                return created.timestamp() >= attempt["started"] - 2
            except (TypeError, ValueError, OSError):
                return False
        matches = [r for r in matches if recent(r)]
    if len(matches) != 1:
        return "waiting"
    record = matches[0]
    if str(record.get("close_code")) != attempt["code"]:
        return "uncertain"
    if _is_confirmed(record):
        return "confirmed"
    if record.get("state") == "failed" and record.get("safe_to_retry") is True:
        return "review"
    # Including uncertain/failed with unknown effect: never release the guard.
    return "waiting"


class AdhesionEngine:
    """Adapter protocol: authorize, report, plan, prepare_send, send.

    The engine deliberately does not discover contracts or retry a transport call.
    """
    def __init__(self, queue: AdhesionQueue, adapter, *, poll_seconds=5, confirmation_wait_seconds=120):
        self.queue = queue
        self.adapter = adapter
        self.poll_seconds = poll_seconds
        self.confirmation_wait_seconds = confirmation_wait_seconds
        self.stop_event = threading.Event()
        self.thread = None

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.stop_event.clear()
        self.thread = threading.Thread(target=self._loop, name="adhesion-backend", daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()

    def _loop(self):
        while not self.stop_event.is_set():
            try:
                self.run_once()
            except Exception:
                LOG.exception("Falha no motor de adesao; lease preservado")
            self.stop_event.wait(self.poll_seconds)

    def _read(self, claim):
        return _report_records(self.adapter.report(claim), claim)

    def _reconcile(self, claim, hold_seconds=0):
        # Preserve the validated multi-OS plan while the normal confirmation
        # window is open, like the current browser flow. After that window,
        # recover from durable evidence rather than replaying the old payload.
        deadline = time.monotonic() + hold_seconds
        while True:
            attempts = self.queue.attempts(claim)
            if not attempts:
                return True
            try:
                records = self._read(claim)
            except RetryRead:
                records = []
            pending = None
            for attempt in attempts:
                outcome = _confirmation(records, attempt)
                if outcome == "confirmed":
                    self.queue.settle(claim, attempt["id_os"], "confirmed")
                elif outcome == "uncertain":
                    self.queue.finish(claim, "uncertain", "Codigo do Imperium diverge; reenvio proibido")
                    return False
                elif outcome == "review":
                    self.queue.settle(claim, attempt["id_os"], "review")
                    self.queue.finish(claim, "review", "Rejeicao comprovada; nao reenviar")
                    return False
                else:
                    pending = attempt
                    break
            if pending is None:
                return True
            expired = self.queue.clock() - pending["started"] >= CONFIRMATION_SECONDS
            remaining = deadline - time.monotonic()
            if not expired and remaining > 0 and not self.stop_event.is_set():
                self.stop_event.wait(min(10, remaining))
                continue
            self.queue.finish(claim, "uncertain" if expired else "waiting",
                              "Aguardando comprovacao do Imperium; reenvio proibido", delay=10)
            return False

    def run_once(self):
        claim = self.queue.claim()
        if not claim:
            return False
        heartbeat_stop = threading.Event()

        def pulse():
            while not heartbeat_stop.wait(LEASE_SECONDS / 3):
                try:
                    self.queue.heartbeat(claim)
                except ClaimLost:
                    return
                except Exception:
                    LOG.exception("Falha ao renovar lease de adesao")
                    return

        heartbeat = threading.Thread(target=pulse, daemon=True)
        heartbeat.start()
        try:
            if claim["state"] == "reconciling":
                if self._reconcile(claim):
                    self.queue.finish(claim, "queued", "Confirmada; replanejar apenas OS restantes")
                return True
            if self.stop_event.is_set() or not self.queue.active(claim):
                self.queue.finish(claim, "queued", "Pausada antes de envio")
                return True
            self.adapter.authorize(claim)
            records = self._read(claim)
            if any(r.get("state") in {"sending", "pending", "uncertain"} for r in records):
                self.queue.finish(claim, "review", "Tentativa anterior sem conciliacao; nao reenviar")
                return True
            plan = self.adapter.plan(claim, records)
            candidates = plan["candidates"]
            held = bool(plan.get("held"))
            if not candidates:
                outcome = plan.get("outcome") or {}
                self.queue.finish(claim, "done" if outcome.get("label") == "Baixado" else
                                  "review", outcome.get("detail") or "Sem OS nova comprovadamente apta")
                return True
            if claim["mode"] == "shadow":
                # Revalidate each candidate using precisely the same planner and fresh
                # read path, without opening a journal intent or invoking transport.
                preview = []
                for candidate in candidates:
                    if self.stop_event.is_set() or not self.queue.active(claim):
                        self.queue.finish(claim, "queued", "Simulacao pausada")
                        return True
                    self.adapter.authorize(claim)
                    prepared = self.adapter.prepare_send(claim, candidate)
                    body = prepared["body"]
                    preview.append(f"OS {body['num_os']}: {body['code']} / "
                                   f"{len(body.get('installed_equipment') or [])} instalados / "
                                   f"{len(body.get('removed_equipment') or [])} retirados / "
                                   f"{len(body.get('materials') or [])} materiais")
                self.queue.finish(claim, "review" if held else "simulated",
                                  "Simulacao (sem envio): " + "; ".join(preview))
                return True
            if claim["mode"] != "live":
                raise ReviewRequired("Fila de versao anterior; nao promovida automaticamente")
            for candidate in candidates:
                if self.stop_event.is_set() or not self.queue.active(claim):
                    self.queue.finish(claim, "queued", "Pausada entre OS")
                    return True
                self.adapter.authorize(claim)
                prepared = self.adapter.prepare_send(claim, candidate)
                records = self._read(claim)
                body = prepared["body"]
                matches = _matching(records, prepared["id_os"], body["num_os"])
                if any(r.get("state") in {"sending", "pending", "uncertain"} or
                       (r.get("state") == "failed" and r.get("safe_to_retry") is not True)
                       for r in matches):
                    raise ReviewRequired("OS ja possui tentativa nao conciliada")
                confirmed = [r for r in matches if r.get("state") == "confirmed"]
                if confirmed:
                    if all(_is_confirmed(r) and str(r.get("close_code")) == str(body["code"]) for r in confirmed):
                        continue
                    raise ReviewRequired("OS ja confirmada com codigo diferente")
                self.adapter.authorize(claim)
                self.queue.begin_send(claim, prepared)
                # Any exception after this durable checkpoint is ambiguous.
                response = self.adapter.send(claim, prepared)
                self.queue.save_request(claim, prepared["id_os"], response.get("request_id", ""))
                # Only the persistent Imperium readback can settle the write.
                if not self._reconcile(claim, self.confirmation_wait_seconds):
                    return True
            detail = ("OS confirmadas; itens retidos em tratativa" if held else
                      "OS confirmadas no Imperium")
            if plan.get("toaOnly"):
                detail += "; tarefas exclusivamente TOA nao foram enviadas"
            self.queue.finish(claim, "review" if held else "done", detail)
        except ClaimLost:
            LOG.warning("Lease de adesao perdido; nenhum novo envio sera iniciado")
        except RetryRead as exc:
            self.queue.finish(claim, "queued", str(exc),
                              delay=min(120, 10 * (2 ** claim["read_attempts"])), read_retry=True)
        except ReviewRequired as exc:
            self.queue.finish(claim, "review", str(exc))
        except Exception:
            LOG.exception("Falha de adesao; conciliacao obrigatoria se envio iniciado")
            self.queue.finish(claim, "review", "Falha na operacao; consulte o relatorio antes de nova baixa")
        finally:
            heartbeat_stop.set()
            heartbeat.join(timeout=1)
        return True
