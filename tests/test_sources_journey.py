"""Run the source pipeline inside a disposable workspace. Public reads require an explicit opt-in."""

import json
import os
import secrets
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

from engine import providers, worker
from engine.app import app
from engine.sources import pages, transport, verification

ORIGIN = "http://127.0.0.1:7788"
ALLOWED_ACTIONS = {"discover", "research", "enrich", "verify", "draft"}


def _fixtures(monkeypatch):
    def offline(url, **kwargs):
        parts = urlsplit(url)
        if parts.netloc == "www.wikidata.org" and parts.path == "/w/api.php":
            action = parse_qs(parts.query)["action"]
            if action == ["query"]:
                data = {"query": {"search": [{"title": "Q100"}]}}
            else:
                assert action == ["wbgetentities"]
                data = {
                    "entities": {
                        "Q100": {
                            "labels": {"en": {"value": "Example Software Foundation"}},
                            "claims": {
                                "P856": [{"mainsnak": {"datavalue": {"value": "https://example.org/"}}}]
                            },
                        }
                    }
                }
            return transport.Response(
                url, 200, {"content-type": "application/json"}, json.dumps(data).encode()
            )
        if url == "https://example.org/robots.txt":
            return transport.Response(url, 404, {}, b"")
        if url == "https://example.org/":
            document = b"""<h1>Example Software Foundation</h1>
                            <p>We build software for small research teams working with open data.</p>
                            <a href="mailto:alex@example.org">Email</a>"""
            return transport.Response(url, 200, {"content-type": "text/html"}, document)
        pytest.fail("Unexpected network request in offline source journey")

    def mx(domain, record, **kwargs):
        assert domain == "example.org" and record == "MX"
        return [SimpleNamespace(exchange="mx.example.org.")]

    monkeypatch.setattr(transport, "fetch", offline)
    monkeypatch.setattr(pages, "fetch", offline)
    monkeypatch.setattr(verification.dns.resolver, "resolve", mx)


def _run(client, action, payload, *, live):
    response = client.post(f"/api/{action}", json=payload)
    assert response.status_code == 200
    deadline = time.monotonic() + 55
    while True:
        job = worker.claim()
        if job:
            assert job["action"] in ALLOWED_ACTIONS
            worker.run_job(job)
        state = client.get("/api/state").json()
        latest = next(j for j in state["jobs"] if j["action"] == action.removeprefix("run/"))
        if latest["status"] == "done":
            return state
        if not live or latest["status"] != "queued" or time.monotonic() >= deadline:
            pytest.fail(f"{action} did not complete. {latest['error']}")
        retry_in = max(0, latest["due"] - int(time.time()))
        if time.monotonic() + retry_in > deadline:
            pytest.fail("The public provider requested a longer cooldown. Check again later.")
        time.sleep(retry_in + 0.1)


def test_search_to_unapproved_local_draft(monkeypatch, tmp_path):
    """Set REACHLY_PUBLIC_READS=1 only for a permitted public smoke test."""

    def forbidden(*args, **kwargs):
        pytest.fail("Source validation must not use a model, mailbox or send path")

    for operation in ("generate", "send_email", "fetch_inbox", "test_account"):
        monkeypatch.setattr(providers, operation, forbidden)
    for key in ("REACHLY_KEY", "REACHLY_SETUP_CODE", "REACHLY_POSTGRES"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("REACHLY_ORIGIN", ORIGIN)
    monkeypatch.setenv("REACHLY_WORKER", "separate")
    live = os.getenv("REACHLY_PUBLIC_READS") == "1"
    if not live:
        _fixtures(monkeypatch)
    query, target = (
        ("Python Software Foundation", "python.org")
        if live
        else ("Example Software Foundation", "example.org")
    )
    with tempfile.TemporaryDirectory(dir=tmp_path, prefix="source-check-") as directory:
        monkeypatch.setenv("REACHLY_DATA", directory)
        with TestClient(app, base_url=ORIGIN, headers={"X-Reachly": "1"}) as client:
            setup = client.post(
                "/api/register",
                json={
                    "name": "Source check",
                    "slug": "source-check",
                    "password": secrets.token_urlsafe(24),
                },
            )
            assert setup.status_code == 200
            state = _run(client, "discover", {"query": query, "provider": "wikidata"}, live=live)
            result = state["search"][0]
            assert not state["workspace"]["demo"]
            assert target in [row["domain"] for row in result["results"]]
            saved = client.post(
                "/api/discover/" + result["id"] + "/save", json={"ids": [target], "tag": "Source test"}
            )
            assert saved.status_code == 200 and saved.json()["added"] == 1
            ids = saved.json()["ids"]
            for action in ("research", "enrich", "verify", "draft"):
                state = _run(client, "run/" + action, {"ids": ids}, live=live)
            lead = state["lead"][0]
            assert lead["domain"] == target and lead["email"].endswith("@" + target)
            assert lead["sources"] and lead["contacts"] and lead["researched"]
            assert lead["verification"] in {"unknown", "risky"}
            assert state["enrichment"][0]["provider"] == "website"
            assert state["verification"][0]["provider"] == "Local"
            assert len(state["draft"]) == 1 and state["draft"][0]["lead_id"] == ids[0]
            assert not state["draft"][0]["approved"] and state["draft"][0]["provider"] == "template"
            assert not state["account"] and not state["message"] and not state["campaign"]
    assert not Path(directory).exists()
