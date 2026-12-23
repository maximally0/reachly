"""End-to-end domain checks. No provider calls, including in the live-path tests."""

import os
import secrets
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from engine import demo, providers, sources, worker
from engine.app import app
from engine.campaigns import start_at
from engine.delivery import ingest
from engine.store import Problem, backup, dbpath, initialize, transaction, workspace

BASE = "http://127.0.0.1:7788"
LOGIN = {"slug": "north-star", "password": "cherry plum seed seasons"}


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("REACHLY_DATA", str(tmp_path))
    monkeypatch.setenv("REACHLY_ORIGIN", BASE)
    monkeypatch.setenv("REACHLY_WORKER", "separate")
    for key in ["REACHLY_KEY", "REACHLY_SETUP_CODE", "REACHLY_POSTGRES"]:
        monkeypatch.delenv(key, raising=False)
    if os.getenv("REACHLY_TEST_PG"):
        import psycopg
        from psycopg.conninfo import make_conninfo

        dsn = os.environ["REACHLY_TEST_PG"]
        schema = "test_" + secrets.token_hex(8)
        with psycopg.connect(dsn) as con:
            con.execute(f"CREATE SCHEMA {schema}")
        monkeypatch.setenv("REACHLY_POSTGRES", make_conninfo(dsn, options=f"-csearch_path={schema}"))
    with TestClient(app, base_url=BASE, headers={"X-Reachly": "1"}) as c:
        yield c
    if os.getenv("REACHLY_TEST_PG"):
        with psycopg.connect(dsn) as con:
            con.execute(f"DROP SCHEMA {schema} CASCADE")


def call(c, route, body=None, method="post"):
    response = c.request(method, "/api/" + route, json=body or {})
    assert response.status_code == 200, response.text
    return response.json()


def state(c):
    return c.get("/api/state").json()


def drain():
    for _ in range(200):
        if not worker.run_job(worker.claim()):
            worker.maintain()
            if not worker.run_job(worker.claim()):
                return
    pytest.fail("Queue failed to drain")


def seed(c):
    return call(c, "demo")["id"]


def pending(c, lead_id=None, steps=True):
    data = state(c)
    draft = next(
        d for d in data["draft"] if (not d["approved"] if not lead_id else d["lead_id"] == lead_id)
    )
    call(
        c,
        "drafts/" + draft["id"],
        dict(subject=draft["subject"], body=draft["body"], approve=True, revision=draft["revision"]),
        "put",
    )
    return call(
        c,
        "campaigns",
        {
            "name": "Firms",
            "account_id": data["account"][0]["id"],
            "draft_ids": [draft["id"]],
            "timezone": "America/New_York",
            "steps": [{"delay_days": 1, "body": "Follow-up"}] if steps else [],
        },
    )


def launch(c, item):
    assert item["review"]["ready"], item["review"]
    route = "campaigns/" + item["campaign"]["id"] + "/launch"
    decision = {"confirm": "SIMULATE", "signature": item["review"]["signature"]}
    assert (
        c.post(
            "/api/" + route, json={"confirm": "SEND 1", "signature": decision["signature"]}
        ).status_code
        == 400
    )
    call(c, route, decision)
    assert c.post("/api/" + route, json=decision).status_code == 409


def test_demo_to_campaign_without_network(client, monkeypatch):
    c = client

    def forbidden(*args, **kwargs):
        pytest.fail("Demo reached a live provider")

    for module, names in [
        (providers, ("generate", "send_email", "fetch_inbox", "test_account")),
        (sources, ("discover", "research", "enrich", "verify", "watch")),
    ]:
        for key in names:
            monkeypatch.setattr(module, key, forbidden)
    seed(c)
    call(c, "discover", {"query": demo.ICP, "limit": 20})
    drain()
    search = state(c)["search"][0]
    assert len(search["results"]) >= 10
    lead = call(
        c, "discover/" + search["id"] + "/save", {"ids": ["parkave.example"], "tag": "First list"}
    )["ids"][0]
    for action in ("research", "enrich", "verify", "draft"):
        call(c, "run/" + action, {"ids": [lead]})
        drain()
        assert not any(j["status"] == "failed" for j in state(c)["jobs"])
    row = next(r for r in state(c)["lead"] if r["id"] == lead)
    assert row["verification"] == "confirmed" and row["sources"] and row["contact"] == "Sam Rivers"
    call(
        c,
        "leads/" + lead,
        {"name": row["name"], "domain": row["domain"], "basis": "Sample only"},
        "patch",
    )
    item = pending(c, lead)
    launch(c, item)
    drain()
    data = state(c)
    out = next(m for m in data["message"] if m["lead_id"] == lead)
    assert out["status"] == "sent" and "unsubscribe" in out["body"]
    assert any(j["status"] == "queued" and j["action"] == "send" for j in data["jobs"])
    reply = call(
        c,
        "messages/" + out["id"] + "/record",
        {"body": "Please send an example", "classification": "reply"},
    )
    drain()
    assert not any(j["status"] == "queued" for j in state(c)["jobs"])
    call(c, "threads/" + reply["thread_id"] + "/suggest")
    drain()
    suggestion = next(d for d in state(c)["draft"] if d["thread_id"] == reply["thread_id"])
    call(
        c,
        "threads/" + reply["thread_id"] + "/reply",
        {
            "subject": "Thanks",
            "body": suggestion["body"],
            "message_id": reply["id"],
            "confirm": "SIMULATE",
        },
    )
    drain()
    assert sum(m["lead_id"] == lead for m in state(c)["message"]) == 3
    assert c.put("/api/providers/groq", json={"model": "x", "api_key": "private"}).status_code == 403


def test_stop_at_dispatch_and_draft_change(client):
    seed(client)
    item = pending(client)
    launch(client, item)
    call(client, "suppressions", {"email": item["review"]["items"][0]["email"]})
    drain()
    assert next(j for j in state(client)["jobs"] if j["action"] == "send")["status"] == "skipped"
    seed(client)
    item = pending(client)
    launch(client, item)
    draft_id = item["review"]["items"][0]["draft_id"]
    call(
        client,
        "drafts/" + draft_id,
        {"revision": 2, "subject": "Replaced", "body": "Changed", "approve": True},
        "put",
    )
    drain()
    assert not any(m["campaign_id"] == item["campaign"]["id"] for m in state(client)["message"])


def test_pause_and_resume_and_no_duplicates(client):
    seed(client)
    item = pending(client, steps=False)
    launch(client, item)
    route = "campaigns/" + item["campaign"]["id"]
    call(client, route + "/pause")
    drain()
    assert not any(m["campaign_id"] == item["campaign"]["id"] for m in state(client)["message"])
    call(client, route + "/resume", {"confirm": "SIMULATE", "signature": item["review"]["signature"]})
    with ThreadPoolExecutor(max_workers=4) as pool:
        flags = list(pool.map(lambda _: worker.run_job(worker.claim()), range(4)))
    assert sum(flags) == 1
    drain()
    assert sum(m["campaign_id"] == item["campaign"]["id"] for m in state(client)["message"]) == 1


def test_review_barrier_and_branch(client):
    seed(client)
    data = state(client)
    ids = [
        next(r["id"] for r in data["lead"] if r["verification"] == key) for key in ["confirmed", "risky"]
    ]
    flow = call(
        client,
        "flows",
        {
            "name": "Review",
            "nodes": [
                {"op": "condition", "field": "confirmed", "otherwise": 4},
                {"op": "draft"},
                {"op": "review"},
                {"op": "tag", "text": "Ready"},
            ],
        },
    )
    preview = call(client, "flows/" + flow["id"] + "/run", {"ids": ids, "preview": True})
    assert preview["estimated_usd"] == 0 and not state(client)["jobs"]
    call(client, "flows/" + flow["id"] + "/run", {"ids": ids})
    drain()
    data = state(client)
    assert sum("Ready" in r["tags"] for r in data["lead"]) == 1
    wait = next(r for r in data["log"] if r["status"] == "waiting")
    call(
        client,
        "drafts/" + wait["draft_id"],
        {"revision": 1, "subject": "Approved", "body": "Hi", "approve": True},
        "put",
    )
    drain()
    assert sum("Ready" in r["tags"] for r in state(client)["lead"]) == 2
    assert (
        client.post("/api/flows", json={"name": "invalid", "nodes": [{"op": "send"}]}).status_code == 422
    )


def test_login_permissions_and_encryption(client, tmp_path):
    c = client
    assert c.get("/api/state").status_code == 401
    assert c.get("/api/state", headers={"host": "other.invalid"}).status_code == 421
    assert c.post("/api/demo", headers={"Origin": "https://other.invalid"}).status_code == 403
    call(c, "register", {**LOGIN, "name": "North Star"})
    call(c, "providers/openai", {"api_key": "should-never-appear", "model": "owned-model"}, "put")
    assert "should-never-appear" not in c.get("/api/export").text
    if not os.getenv("REACHLY_TEST_PG"):
        assert b"should-never-appear" not in dbpath().read_bytes()
    key = call(c, "keys", {"label": "Analyst", "scope": "read"})["token"]
    h = {"Authorization": "Bearer " + key}
    assert c.get("/api/leads", headers=h).status_code == 200
    assert (
        c.post("/api/leads", headers=h, json={"name": "Forged", "domain": "example.org"}).status_code
        == 403
    )
    assert c.get("/api/export", headers=h).status_code == 403
    call(c, "logout")
    assert c.get("/api/state").status_code == 401
    assert c.post("/api/login", json={**LOGIN, "password": "another-password"}).status_code == 401
    call(c, "login", LOGIN)
    assert state(c)["providers"][0]["model"] == "owned-model"
    call(c, "keys/" + state(c)["keys"][0]["id"], method="delete")
    assert c.get("/api/leads", headers=h).status_code == 401
    call(c, "delete", {"confirm": LOGIN["slug"], "password": LOGIN["password"]})
    assert c.get("/api/state").status_code == 401


def test_isolation_csv_and_recovery(client, tmp_path):
    c = client
    seed(c)
    prior = state(c)["lead"][0]
    call(c, "register", {**LOGIN, "name": "North"})
    assert not state(c)["lead"]
    assert c.post("/api/run/draft", json={"ids": [prior["id"]]}).status_code == 404
    assert (
        c.post("/api/import", json={"csv": "name,domain\nFirst,first.com\nBad,url"}).status_code == 400
    )
    assert not state(c)["lead"]
    res = call(c, "import", {"csv": "name,domain\n=Formula,www.first.com\nSecond,FIRST.com\n"})
    assert res == {"added": 1, "duplicates": 1}
    assert "'=Formula" in c.get("/api/export/leads.csv").text
    initialize()
    if not os.getenv("REACHLY_TEST_PG"):
        backup(tmp_path / "safe.db")
        with closing(sqlite3.connect(tmp_path / "safe.db")) as con:
            assert con.execute("SELECT count(*) FROM workspaces").fetchone()[0] == 2
        with pytest.raises(Problem):
            backup(tmp_path / "safe.db")
        (tmp_path / "vault.key").write_bytes(b"wrong")
        with pytest.raises(RuntimeError):
            initialize()


def test_interrupted_worker_never_replays_smtp(client):
    seed(client)
    item = pending(client)
    launch(client, item)
    claimed = worker.claim()
    with transaction() as db:
        db.execute("UPDATE jobs SET status='sending',lease=1 WHERE id=?", (claimed["id"],))
    worker.maintain()
    assert not worker.claim()
    assert state(client)["jobs"][0]["status"] == "uncertain"


def test_ignore_unrelated_inbox_messages(client):
    wid = seed(client)
    with workspace(wid) as s:
        m = next(m for m in s.all("message") if m["direction"] == "out")
        msg = {
            "email": m["email"],
            "body": "Unrelated",
            "subject": "Personal matter",
            "classification": "reply",
            "date": "",
        }
        assert ingest(s, m["account_id"], msg) is None
        assert (
            ingest(
                s,
                m["account_id"],
                {**msg, "subject": m["subject"], "references": ["<other@example.net>"]},
            )
            is None
        )


def test_zone_conversion():
    with pytest.raises(Problem):
        start_at("2026-03-08T02:30", "America/New_York")
    assert start_at("2026-06-04T12:00", "Asia/Kolkata") == start_at("2026-06-04T06:30", "UTC")


def test_flow_pauses_through_delivery_and_finishes_once(client):
    seed(client)
    initial = state(client)
    lead = next(r for r in initial["lead"] if r["name"] == "Amara Law Group")
    flow = call(
        client,
        "flows",
        {
            "name": "Human handoff",
            "nodes": [
                {"op": "draft"},
                {"op": "review"},
                {"op": "send"},
                {"op": "analyze"},
                {"op": "tag", "text": "Sent from flow"},
            ],
        },
    )
    run = call(client, "flows/" + flow["id"] + "/run", {"ids": [lead["id"]]})
    drain()

    def logs():
        return [entry for entry in state(client)["log"] if entry["run_id"] == run["run_id"]]

    wait = next(entry for entry in logs() if entry["status"] == "waiting")
    assert wait["position"] == 1
    draft = next(d for d in state(client)["draft"] if d["id"] == wait["draft_id"])
    patch = {k: draft[k] for k in ("subject", "body", "revision")}
    call(client, "drafts/" + draft["id"], dict(**patch, approve=True), "put")
    drain()
    assert [entry["position"] for entry in logs() if entry["status"] == "waiting"] == [2]
    assert len(state(client)["message"]) == len(initial["message"])
    candidate = call(
        client,
        "campaigns",
        {
            "name": "Hand off",
            "account_id": initial["account"][0]["id"],
            "draft_ids": [draft["id"]],
            "timezone": "UTC",
        },
    )
    drain()
    assert not any(entry["position"] == 3 for entry in logs())
    launch(client, candidate)
    drain()
    drain()
    assert len([m for m in state(client)["message"] if m.get("draft_id") == draft["id"]]) == 1
    assert not any(entry["status"] == "waiting" for entry in logs())
    assert sum(entry["detail"] == "Delivery recorded" for entry in logs()) == 1
    assert sum(entry["detail"] == "Complete" for entry in logs()) == 1
    assert "Sent from flow" in next(r["tags"] for r in state(client)["lead"] if r["id"] == lead["id"])


def test_recipient_change_does_not_inherit_basis_or_approval(client):
    seed(client)
    item = pending(client)
    recipient = item["review"]["items"][0]
    lead = next(r for r in state(client)["lead"] if r["email"] == recipient["email"])
    assert lead["basis"]
    row = call(
        client,
        "leads/" + lead["id"],
        {
            "name": lead["name"],
            "domain": lead["domain"],
            "email": "new@changed.example",
            "basis": lead["basis"],
        },
        "patch",
    )
    assert row["basis"] == "" and row["verification"] == "unchecked" and not row["verified_at"]
    assert not any(d["approved"] for d in state(client)["draft"] if d["lead_id"] == row["id"])


def test_owner_passphrase_rotation_and_conflicting_tab(client):
    from engine.auth import cookie

    res = call(client, "register", {**LOGIN, "name": "Vault"})
    old = client.cookies.get(cookie())
    key = call(client, "keys", {"label": "test", "scope": "read"})["token"]
    request = {"current": LOGIN["password"], "new": "a different private phrase", "revoke_keys": True}
    assert client.post("/api/passphrase", json={**request, "current": "wrong"}).status_code == 403
    assert (
        client.post(
            "/api/leads",
            headers={"X-Reachly-Workspace": "another"},
            json={"name": "Example", "domain": "other.example"},
        ).status_code
        == 409
    )
    assert not state(client)["lead"]
    assert call(client, "passphrase", request)["id"] == res["id"]
    assert client.cookies.get(cookie()) != old
    assert state(client)["keys"] == []
    assert client.get("/api/state", headers={"Authorization": "Bearer " + key}).status_code == 401
    assert client.get("/api/state", headers={"Cookie": cookie() + "=" + old}).status_code == 401
    call(client, "logout")
    assert client.post("/api/login", json=LOGIN).status_code == 401
    assert call(client, "login", {**LOGIN, "password": request["new"]})["id"] == res["id"]


def test_manual_review_requires_current_sync_and_warning(client):
    from engine.store import now

    wid = call(client, "register", {**LOGIN, "name": "Inbox"})["id"]
    with workspace(wid) as s:
        box = s.save(
            "account",
            {"email": "owner@box.example", "review_id": "current", "review_inbox": True, "last_sync": 0},
        )
    route = "accounts/" + box["id"] + "/acknowledge"
    decision = {"confirm": box["email"], "review_id": "current"}
    assert client.post("/api/" + route, json=decision).status_code == 400
    with workspace(wid) as s:
        s.save("account", {**box, "last_sync": now()})
    assert client.post("/api/" + route, json={**decision, "review_id": "old"}).status_code == 409
    assert (
        client.post("/api/" + route, json={**decision, "confirm": "wrong@example.org"}).status_code
        == 400
    )
    call(client, route, decision)
    assert not state(client)["account"][0]["review_inbox"]
    assert client.post("/api/" + route, json=decision).status_code == 409


def test_static_script_policy_only_trusts_exported_pages(tmp_path):
    import base64
    import hashlib

    from engine.assets import policy

    (tmp_path / "index.html").write_text("<script>boot()</script><script src='/shell.js'></script>")
    (tmp_path / "other.html").write_text("<script>example()</script>")
    header = policy(tmp_path)
    scripts = header.split("script-src ", 1)[1].split(";")[0]
    expected = base64.b64encode(hashlib.sha256(b"boot()").digest()).decode()
    assert scripts == "'self' 'sha256-" + expected + "'"
    assert "script-src-attr 'none'" in header


def test_schedule_preview_edit_and_stop_are_consistent(client):
    seed(client)
    item = pending(client)
    c = item["campaign"]
    body = {
        k: c[k]
        for k in ("name", "account_id", "draft_ids", "timezone", "steps", "limit", "allow_unknown")
    }
    body.update(name="Updated", schedule="2099-01-10T10:00")
    route = "campaigns/" + c["id"]
    updated = call(client, route, body, "put")
    assert updated["campaign"]["name"] == "Updated"
    assert item["review"]["signature"] != updated["review"]["signature"]
    assert (
        client.post(
            "/api/" + route + "/launch",
            json={"confirm": "SIMULATE", "signature": item["review"]["signature"]},
        ).status_code
        == 409
    )
    launch(client, updated)
    assert client.put("/api/" + route, json=body).status_code == 409
    queue = state(client)["upcoming"]
    assert len(queue) == 1 and queue[0]["due"] == updated["campaign"]["start"]
    assert set(queue[0]) == {"id", "due", "status", "lead_id", "campaign_id", "step"}
    call(client, route + "/stop", {"confirm": "STOP"})
    assert state(client)["upcoming"] == []
    assert any(job["status"] == "skipped" for job in state(client)["jobs"])


def test_saving_placeholder_is_allowed_but_approval_requires_real_text(client):
    seed(client)
    item = next(d for d in state(client)["draft"] if not d["approved"])
    route = "drafts/" + item["id"]
    payload = {"revision": item["revision"], "subject": "A question", "body": "Regards, [Your Name]"}
    saved = call(client, route, payload, "put")
    assert not saved["approved"]
    payload.update(revision=saved["revision"], approve=True)
    for body in ["Regards, [Your Name]", "Hi {{firstName}}", "Hi {company}", "[insert your signature]"]:
        res = client.put("/api/" + route, json={**payload, "body": body})
        assert res.status_code == 400 and "template fields" in res.text
    assert call(client, route, {**payload, "body": "Could I share a checklist? [O-1]"}, "put")[
        "approved"
    ]


def test_csv_joins_by_domain_and_email_keep_original_contact(client):
    call(client, "register", {**LOGIN, "name": "Directory"})
    original = call(
        client,
        "leads",
        {
            "name": "Maple",
            "domain": "maple.example",
            "email": "first@maple.example",
            "basis": "Fictional record",
            "tags": ["Clients"],
        },
    )["lead"]
    result = call(
        client,
        "import",
        {
            "csv": "COMPANY,domain,email,tags,basis\n"
            "Alias,other.example,FIRST@maple.example,January,New claim\n"
            "Duplicate,WWW.MAPLE.EXAMPLE,second@maple.example,May,New claim\n"
            "New company,solo.example,new@solo.example,North,\n"
            "Alias 2,second.example,NEW@solo.example,East,\n"
            "Alias 3,third.example,new@solo.example,South,\n"
        },
    )
    assert result == {"added": 1, "duplicates": 4}
    saved = {r["domain"]: r for r in state(client)["lead"]}
    assert len(saved) == 2
    assert saved["solo.example"]["tags"] == ["North", "East", "South"]
    assert saved["maple.example"]["tags"] == ["Clients", "January", "May"]
    assert all(saved["maple.example"][k] == original[k] for k in ("id", "name", "email", "basis"))


@pytest.mark.parametrize(
    "text",
    [
        "name,domain,Name\nOne,first.example,Unexpected",
        "name,domain,company\nOne,first.example,Ambiguous",
        "name,domain\nGood,good.example\nUnexpected,second.example,third",
        "name,domain,email\nGood,good.example,\nShort,short.example",
        'name,domain\nGood,good.example\n"Missing quote,no.example',
    ],
)
def test_ambiguous_csv_rolls_back(client, text):
    call(client, "register", {**LOGIN, "name": "North"})
    response = client.post("/api/import", json={"csv": text})
    assert response.status_code == 400
    assert not state(client)["lead"]


def test_owner_snapshot_uses_server_clock_independent_of_the_client(client, monkeypatch):
    import importlib

    api = importlib.import_module("engine.app")
    seed(client)
    monkeypatch.setattr(api, "now", lambda: 1_991_234_567)
    assert state(client)["server_time"] == 1_991_234_567
    exported = client.get("/api/export").json()
    assert "server_time" not in exported
