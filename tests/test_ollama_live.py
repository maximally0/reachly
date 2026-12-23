"""Opt-in real inference on an installed loopback Ollama model.

Run with REACHLY_OLLAMA_LIVE=1. This test never installs software, downloads
models, starts a model server or connects to an existing Reachly workspace.
"""

from __future__ import annotations

import http.client
import json
import os
import secrets
import time
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import pytest

MODEL = "qwen2.5:1.5b"
DIGEST = "65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b"
ROOT = Path(__file__).resolve().parents[1]
FICTION = {
    "name": "Paper Finch",
    "domain": "paper-finch.example",
    "description": "Paper Finch prints recycled notebooks.",
}
BRIEF = (
    "Ask how the team chooses paper for recycled notebooks. "
    "Use one direct question under twenty-five words. Start with How."
)


def _local(path: str) -> dict[str, Any]:
    with closing(http.client.HTTPConnection("127.0.0.1", 11434, timeout=10)) as connection:
        connection.request("GET", path)
        with connection.getresponse() as response:
            assert response.status == 200, f"Ollama returned HTTP {response.status} for {path}"
            return json.loads(response.read(2 * 1024 * 1024))


@pytest.mark.skipif(
    os.getenv("REACHLY_OLLAMA_LIVE") != "1",
    reason="Set REACHLY_OLLAMA_LIVE=1 for the local Ollama acceptance check.",
)
def test_private_workspace_ollama_draft(monkeypatch):
    from fastapi.testclient import TestClient

    from engine import providers, worker
    from engine.app import app

    # The ASGI client stays in process. Check the adapter's actual HTTP calls and
    # pass them through unchanged. No model response is mocked, retried or replaced.
    observed = []
    request = http.client.HTTPConnection.request

    def local_request(connection, method, url, *args, **kwargs):
        assert (connection.host, connection.port) == ("127.0.0.1", 11434)
        assert (method, url) in {
            ("GET", "/api/version"),
            ("GET", "/api/tags"),
            ("GET", "/api/ps"),
            ("POST", "/api/show"),
            ("POST", "/api/chat"),
        }
        observed.append(url)
        return request(connection, method, url, *args, **kwargs)

    def no_mail(*args, **kwargs):
        pytest.fail("A local draft check must not use an email account.")

    monkeypatch.setattr(http.client.HTTPConnection, "request", local_request)
    for operation in ("send_email", "test_account", "fetch_inbox"):
        monkeypatch.setattr(providers, operation, no_mail)
    for variable in tuple(os.environ):
        if variable.startswith("REACHLY_"):
            monkeypatch.delenv(variable)

    version = _local("/api/version")["version"]
    tags = _local("/api/tags")["models"]
    tag = next((row for row in tags if row["name"] == MODEL), None)
    assert tag and tag["digest"] == DIGEST, "Install the documented local model revision first."
    assert not tag.get("remote_host") and not tag.get("remote_model")

    root = ROOT / ".cache" / "ollama"
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="workspace-", dir=root) as isolated:
        origin = "http://127.0.0.1:7788"
        monkeypatch.setenv("REACHLY_DATA", isolated)
        monkeypatch.setenv("REACHLY_ORIGIN", origin)
        monkeypatch.setenv("REACHLY_WORKER", "separate")
        monkeypatch.setenv("REACHLY_DISABLE_DEMO", "1")
        with TestClient(app, base_url=origin, headers={"X-Reachly": "1"}) as api:
            owner = (
                api.post(
                    "/api/register",
                    json={
                        "slug": "local-ollama-check",
                        "name": "Fictional print studio",
                        "password": secrets.token_urlsafe(24),
                    },
                )
                .raise_for_status()
                .json()["id"]
            )
            access = api.get("/api/scope").raise_for_status().json()
            assert access == {"id": owner, "demo": False, "scope": "owner"}
            api.put("/api/providers/ollama", json={"model": MODEL}).raise_for_status()
            lead = api.post("/api/leads", json=FICTION).raise_for_status().json()["lead"]
            assert not lead["email"]
            queued = api.post("/api/run/draft", json={"ids": [lead["id"]], "prompt": BRIEF})
            (identifier,) = queued.raise_for_status().json()["jobs"]
            task = worker.claim()
            assert (
                task and task["wid"] == owner and task["id"] == identifier and task["action"] == "draft"
            )
            started = time.monotonic()
            assert worker.run_job(task)
            elapsed = round(time.monotonic() - started, 2)
            job = api.get("/api/jobs/" + identifier).raise_for_status().json()
            assert job["status"] == "done", job["error"]
            assert job["attempts"] == 1 and job["progress"] == 100
            state = api.get("/api/state").raise_for_status().json()
            assert not state["account"] and not state["campaign"] and not state["message"]
            assert len(state["jobs"]) == 1 and worker.claim() is None
            (draft,) = state["draft"]
            (usage,) = state["usage"]
            assert draft["id"] == job["result"]["draft_id"] == usage["draft_id"]
            assert draft["lead_id"] == usage["lead_id"] == lead["id"]
            assert draft["provider"] == usage["provider"] == "ollama"
            assert draft["model"] == usage["model"] == MODEL
            assert draft["approved"] is False and not draft["to"]
            assert draft["subject"].strip() and draft["body"].strip()
            body = draft["body"].casefold()
            if not (
                body.startswith("how ")
                and body.endswith("?")
                and body.count("?") == 1
                and "notebook" in body
                and "paper" in body
                and len(body.split()) < 25
            ):
                pytest.fail("The local model missed the request for one short, relevant question.")
            if "from paper finch" in body or "[your" in body or "{{" in body:
                pytest.fail("The local model confused the sender or left a placeholder.")
            excerpt = draft["reason"].rpartition("Source excerpt “")[2].removesuffix("”")
            if not excerpt or not any(excerpt in field for field in FICTION.values()):
                pytest.fail("The draft did not identify a verbatim source excerpt.")
            assert usage["input_tokens"] > 0 and usage["output_tokens"] > 0
            assert usage["estimated"] is False and usage["cost_usd"] == 0
            assert observed == ["/api/version", "/api/tags", "/api/show", "/api/chat"]
            loaded = next((row for row in _local("/api/ps")["models"] if row["digest"] == DIGEST), {})
            print(
                json.dumps(
                    {
                        "ollama": version,
                        "model": MODEL,
                        "digest": DIGEST,
                        "worker_seconds": elapsed,
                        "size_vram": loaded.get("size_vram"),
                        "context_length": loaded.get("context_length"),
                        "provider": draft["provider"],
                        "subject_characters": len(draft["subject"]),
                        "body_words": len(body.split()),
                        "evidence_characters": len(excerpt),
                        "evidence_matched": True,
                        "approved": draft["approved"],
                        "sent": len(state["message"]),
                        "input_tokens": usage["input_tokens"],
                        "output_tokens": usage["output_tokens"],
                        "estimated": usage["estimated"],
                        "cost_usd": usage["cost_usd"],
                    }
                )
            )
