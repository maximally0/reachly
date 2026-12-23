"""Database-backed scheduler. Run separately with python -m engine worker."""

from __future__ import annotations

import json
import logging
import threading
import time

from . import delivery, flows, operations, providers, sources
from .store import Problem, Space, dump, now, transaction, workspace

OUTBOUND = {"send", "test_send", "reply"}
logger = logging.getLogger("reachly")


def claim():
    with transaction() as db:
        row = db.one(
            """SELECT * FROM jobs WHERE status='queued' AND due<=?
                      ORDER BY due,created,id LIMIT 1""",
            (now(),),
        )
        if row:
            return db.one(
                """UPDATE jobs SET status='running',lease=?,attempts=attempts+1,
                        progress=10,updated=?,error='' WHERE id=? AND status='queued' RETURNING *""",
                (now() + 600, now(), row["id"]),
            )


def maintain():
    stamp = now()
    with transaction() as db:
        db.execute("DELETE FROM access_keys WHERE expires<=?", (stamp,))
        db.execute("DELETE FROM guard WHERE expires<=?", (stamp,))
        db.execute("DELETE FROM oauth WHERE expires<=?", (stamp,))
        db.execute("DELETE FROM workspaces WHERE demo=1 AND created<?", (stamp - 43200,))
        for job in db.rows(
            "SELECT * FROM jobs WHERE status IN ('running','sending') AND lease<=?", (stamp,)
        ):
            s = Space(db, job["wid"])
            status = "queued" if job["attempts"] < 3 else "failed"
            message = "Worker interrupted"
            if job["status"] == "sending":
                status = "uncertain"
                message = "Check sent mail before taking further action. No automatic retry."
                out = s.find("message", job["id"])
                if out and out["status"] == "pending":
                    s.save("message", {**out, "status": status})
            db.execute(
                "UPDATE jobs SET status=?,lease=0,error=?,updated=? WHERE id=?",
                (status, message, stamp, job["id"]),
            )
        ids = db.rows(
            "SELECT DISTINCT wid FROM records WHERE kind IN ('flow','watch','campaign','log','account')"
        )
        db.execute(
            "INSERT INTO guard VALUES ('heartbeat',1,?) ON CONFLICT(bucket) DO UPDATE SET expires=excluded.expires",
            (stamp + 120,),
        )
    for row in ids:
        try:
            with workspace(row["wid"]) as s:
                schedule(s, stamp)
        except Problem as exc:
            if exc.status != 401:
                logger.warning("Scheduler skipped workspace (%s)", type(exc).__name__)


def schedule(s, stamp):
    for item in s.all("watch"):
        if item["next"] <= stamp:
            s.enqueue("watch", {"watch_id": item["id"]})
            s.save("watch", {**item, "next": stamp + item["interval"] * 3600})
    for item in s.all("flow"):
        if item["interval"] and item["next"] <= stamp:
            try:
                flows.start(s, item, [])
            except Problem as exc:
                s.audit("Workflow skipped", exc.message, "worker")
            s.save("flow", {**item, "next": stamp + item["interval"] * 3600})
    for acc in s.all("account"):
        if not s.demo and acc["tested"] and acc["imap"] and stamp - acc.get("last_poll", 0) >= 180:
            s.enqueue("sync", {"account_id": acc["id"]}, dedup=f"sync:{acc['id']}:{stamp // 180}")
            s.save("account", {**acc, "last_poll": stamp})
    flows.resume_waiting(s)
    for c in s.all("campaign"):
        if c["status"] == "running":
            pending = s.db.one(
                """SELECT id FROM jobs WHERE wid=? AND action='send' AND dedup LIKE ?
                               AND status IN ('running','queued','sending') LIMIT 1""",
                (s.id, c["id"] + ":%"),
            )
            if not pending:
                s.save("campaign", {**c, "status": "completed"})


def run_job(job):
    if not job:
        return False
    p = json.loads(job["payload"])
    action = job["action"]
    error = ""
    result = {}
    status = "done"
    due = job["due"]
    try:
        if action in OUTBOUND:
            result = delivery.dispatch(job, p)
        elif action in ("test_account", "sync"):
            result = delivery.connect(job, p)
        elif action == "node":
            result = flows.run_node(job["wid"], p)
        else:
            result = operations.HANDLERS[action](job["wid"], p)
    except delivery.Defer as exc:
        due, status, error = exc.due, "queued", exc.reason
    except delivery.Skip as exc:
        status, error = "skipped", str(exc)
    except (sources.SourceError, providers.ProviderError, Problem) as exc:
        status, error = "failed", str(exc)[:400]
        if getattr(exc, "uncertain", False):
            status = "uncertain"
        elif getattr(exc, "retryable", False) and job["attempts"] < 3 and action not in OUTBOUND:
            status = "queued"
            due = now() + max(5 ** job["attempts"], int(getattr(exc, "retry_after", 0) or 0))
    except Exception as exc:
        logger.error("Unhandled worker error for %s (%s)", action, type(exc).__name__)
        status, error = "failed", "Operation failed. Check configuration and try again."
        if action in OUTBOUND:
            status, error = "uncertain", "Check sent mail manually. No automatic retry."
    with transaction() as db:
        existing = db.one("SELECT status,attempts FROM jobs WHERE id=?", (job["id"],))
        if not existing or existing["attempts"] != job["attempts"]:
            return True
        if existing["status"] not in ("running", "sending") and not (
            action in OUTBOUND and existing["status"] == "done"
        ):
            return True
        s = Space(db, job["wid"])
        if action == "node" and status == "failed":
            flows.on_failure(s, p, error)
        if status in ("failed", "uncertain"):
            s.audit(action + " " + status, error, "worker")
            if status == "uncertain":
                msg = s.find("message", job["id"])
                if msg and msg["status"] == "pending":
                    s.save("message", {**msg, "status": "uncertain"})
        db.execute(
            """UPDATE jobs SET status=?,error=?,result=?,due=?,lease=0,progress=?,updated=?,attempts=attempts-?
                      WHERE id=?""",
            (
                status,
                error,
                dump(result),
                due,
                0 if status == "queued" else 100,
                now(),
                int(status == "queued" and action in OUTBOUND),
                job["id"],
            ),
        )
    return True


def loop(stop: threading.Event):
    timer = 0
    while not stop.is_set():
        try:
            if time.monotonic() >= timer:
                maintain()
                timer = time.monotonic() + 4
            if not run_job(claim()):
                stop.wait(0.5)
        except Exception as exc:
            logger.error("Worker waiting after %s", type(exc).__name__)
            stop.wait(3)
