"""Exercise the real HTTP service, worker, CLI subprocess and MCP stdio protocol.

All records live in an isolated temporary demo. No model, third-party data
provider or email account is configured. There is no external network traffic.
"""

from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import httpx
import pytest
import uvicorn
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import AnyUrl

from engine.app import app
from engine.sdk import Reachly, ReachlyError

ROOT = Path(__file__).resolve().parents[1]
QUERY = "US immigration law firms handling O-1 visa cases"


@dataclass(repr=False)
class Service:
    url: str
    owner: httpx.Client
    read: str
    prepare: str

    def env(self, scope: str) -> dict[str, str]:
        return {"REACHLY_URL": self.url, "REACHLY_TOKEN": getattr(self, scope)}

    def api(self, scope="read") -> Reachly:
        return Reachly(self.url, getattr(self, scope))

    def key(self, label: str, scope: str) -> str:
        return (
            self.owner.post("/api/keys", json={"label": label, "scope": scope})
            .raise_for_status()
            .json()["token"]
        )


@pytest.fixture(scope="module")
def service(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch, socket.socket() as sock:
        for name in tuple(os.environ):
            if name.startswith("REACHLY_"):
                patch.delenv(name)
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        origin = f"http://127.0.0.1:{port}"
        patch.setenv("REACHLY_ORIGIN", origin)
        patch.setenv("REACHLY_DATA", str(tmp_path_factory.mktemp("interface-demo")))
        server = uvicorn.Server(
            uvicorn.Config(
                app,
                host="127.0.0.1",
                port=port,
                access_log=False,
                log_config=None,
                proxy_headers=False,
                ws="none",
                lifespan="on",
            )
        )
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            until = time.monotonic() + 15
            while thread.is_alive() and not server.started and time.monotonic() < until:
                time.sleep(0.05)
            assert server.started
            with httpx.Client(base_url=origin, headers={"X-Reachly": "1"}, trust_env=False) as owner:
                owner.post("/api/demo", json={}).raise_for_status()
                fixture = Service(origin, owner, "", "")
                fixture.read = fixture.key("Interface test reader", "read")
                fixture.prepare = fixture.key("Interface test editor", "prepare")
                yield fixture
        finally:
            server.should_exit = True
            thread.join(timeout=12)
            assert not thread.is_alive()


def command(service, *args, scope="read", module="engine.cli", text=None, ok=True):
    process = subprocess.run(
        [sys.executable, "-m", module, *args],
        cwd=ROOT,
        env={**os.environ, **service.env(scope), "PYTHONUTF8": "1"},
        input=text,
        capture_output=True,
        encoding="utf-8",
        timeout=45,
        check=False,
    )
    for secret in (service.read, service.prepare):
        assert secret not in process.stdout and secret not in process.stderr
    if ok:
        assert process.returncode == 0, process.stderr
        assert not process.stderr
    else:
        assert process.returncode != 0
    return process


def test_read_scope_sdk_and_projected_schema(service):
    reader = service.api()
    assert reader.scope()["scope"] == "read"
    assert reader.scope()["demo"] is True
    assert reader.health()["status"] == "ok"
    assert reader.summary()["prospects"] >= 8
    (lead,) = reader.leads(query="amara-law.example")
    assert reader.get("lead", lead["id"])["name"] == "Amara Law Group"
    assert reader.page("lead", limit=1)["matched"] >= 8
    assert reader.page("lead", offset=10000)["items"] == []
    spec = reader.schema(read_only=True)
    assert "/api/jobs/{identifier}" in spec["paths"]
    assert not any("post" in operation for operation in spec["paths"].values())
    spec = reader.schema()
    assert spec["paths"]["/api/leads"].keys() == {"post"}
    assert spec["components"]["schemas"]["Lead"]["required"] == ["name", "domain"]
    assert not {"basis", "stage"}.intersection(spec["components"]["schemas"]["Lead"]["properties"])
    job = spec["paths"]["/api/jobs/{identifier}"]["get"]["responses"]["200"]["content"]
    assert {"status", "result", "progress"} <= job["application/json"]["schema"]["properties"].keys()
    run = spec["paths"]["/api/run/{action}"]["post"]
    assert any(p["name"] == "X-Reachly" and p["required"] for p in run["parameters"])
    assert next(p for p in run["parameters"] if p["name"] == "action")["schema"]["enum"] == [
        "research",
        "enrich",
        "verify",
        "draft",
    ]
    assert not any(
        any(word in path for word in ("keys", "settings", "accounts", "campaigns", "reply"))
        for path in spec["paths"]
    )
    with pytest.raises(ReachlyError) as error:
        reader.discover(QUERY)
    assert error.value.status == 403


def test_bearer_never_gets_owner_session(service):
    for scope in ("read", "prepare"):
        with httpx.Client(
            base_url=service.url,
            headers={"Authorization": "Bearer " + getattr(service, scope), "X-Reachly": "1"},
            trust_env=False,
        ) as raw:
            state = raw.get("/api/state").json()
            assert state == {"workspace": service.api(scope).scope()}
            assert raw.get("/api/records/account").status_code == 404
            assert raw.get("/api/export").status_code == 403
            assert raw.get("/api/export/messages.csv").status_code == 403
            for restricted in ({"basis": "guessed"}, {"stage": "Won"}):
                denied = raw.post(
                    "/api/leads", json={"name": "Example", "domain": "denied.example", **restricted}
                )
                assert denied.status_code == 403
            assert (
                raw.post("/api/keys", json={"scope": "prepare", "label": "not granted"}).status_code
                == 403
            )
            assert (
                raw.post("/api/campaigns/test/launch", json={"confirm": "SIMULATE"}).status_code == 403
            )
            assert (
                raw.put(
                    "/api/drafts/test",
                    json={"subject": "test", "body": "test", "revision": 1, "approve": True},
                ).status_code
                == 403
            )


def test_sdk_import_validates_entire_csv_before_submission(service):
    api = service.api("prepare")
    with pytest.raises(ReachlyError, match="row 3"):
        api.import_csv("name,domain\nSkipped,skipped.example\nBroken,without-domain\n")
    assert not api.leads("skipped.example")
    csv = "\ufeffCompany,domain,tags,employees\nQuail Studio,quail.example,Agency|Design,7\n"
    first = api.import_csv(csv, tag="From SDK")
    second = api.import_csv(csv, tag="Another list")
    assert first["ids"] == second["ids"] and first["added"] == second["duplicates"] == 1
    row = api.get("lead", first["ids"][0])
    assert row["employees"] == 7 and set(row["tags"]) == {"Agency", "Design", "From SDK", "Another list"}
    with pytest.raises(ReachlyError, match="basis"):
        api.import_csv("name,domain,basis\nTest,example.org,permission\n")


def test_sdk_discovery_to_unapproved_draft(service):
    api = service.api("prepare")
    settings = service.owner.get("/api/state").json()["workspace"]["settings"]
    queued = api.discover(QUERY, provider="sample", limit=20)
    job = api.wait(queued["job"], timeout=20)
    assert job["status"] == "done"
    assert service.owner.get("/api/state").json()["workspace"]["settings"] == settings
    search = api.get("search", job["result"]["search_id"])
    assert search["provider"] == "sample"
    saved = api.save_results(search["id"], ["parkave.example"], tag="Prepared in demo")
    lead = saved["ids"][0]
    for action in ("research", "enrich", "verify", "draft"):
        pending = api.run(action, [lead, lead])
        assert len(pending["jobs"]) == 1
        result = api.wait(pending["jobs"][0], timeout=20)
        assert result["status"] == "done", result
    draft = api.get("draft", result["result"]["draft_id"])
    assert draft["approved"] is False and draft["lead_id"] == lead
    assert api.get("lead", lead)["verification"] == "confirmed"
    assert api.job(result["id"])["status"] == "done"
    assert service.api().page("draft", lead_id=lead)["matched"] >= 1


def test_cli_real_subprocess_and_csv(service, tmp_path):
    scope = json.loads(command(service, "scope").stdout)
    assert scope["scope"] == "read" and scope["demo"]
    failed = command(service, "add", "Denied", "denied.example", ok=False)
    assert "403" in failed.stderr
    page = json.loads(command(service, "leads", "--query", "amara-law.example", "--limit", "1").stdout)
    assert page["matched"] == 1 and page["items"][0]["name"] == "Amara Law Group"
    added = json.loads(
        command(
            service,
            "import",
            "-",
            "--tag",
            "CLI",
            scope="prepare",
            text="name,domain\nCafé,coffee.example\n",
        ).stdout
    )
    lead = added["ids"][0]
    assert service.api().get("lead", lead)["name"] == "Café"
    result = json.loads(command(service, "run", "draft", lead, "--wait", "15", scope="prepare").stdout)
    assert result["jobs"][0]["status"] == "done"
    assert json.loads(command(service, "job", result["jobs"][0]["id"]).stdout)["progress"] == 100
    output = tmp_path / "sample.csv"
    command(service, "export", "leads", str(output))
    original = output.read_bytes()
    assert "Café" in original.decode("utf-8-sig")
    duplicate = command(service, "export", "leads", str(output), ok=False)
    assert "exists" in duplicate.stderr and output.read_bytes() == original


def test_example_prepares_only_in_demo(service):
    read = command(service, scope="read", module="examples.client")
    assert "draft_id" not in read.stdout
    written = command(service, scope="prepare", module="examples.client")
    assert '"approved": false' in written.stdout


def test_cli_discover_inspect_and_save(service):
    result = json.loads(
        command(
            service,
            "discover",
            QUERY,
            "--provider",
            "sample",
            "--limit",
            "3",
            "--wait",
            "15",
            scope="prepare",
        ).stdout
    )
    search_id = result["result"]["search_id"]
    found = json.loads(command(service, "search", search_id).stdout)
    assert found["provider"] == "sample" and 1 <= len(found["results"]) <= 3
    domain = found["results"][0]["domain"]
    saved = json.loads(
        command(service, "save", search_id, domain, "--tag", "CLI selected", scope="prepare").stdout
    )
    assert service.api().leads(domain, tag="CLI selected")[0]["id"] == saved["ids"][0]


def test_revocation_and_key_redaction(service):
    token = service.key("revoke this test key", "read")
    api = Reachly(service.url, token)
    assert api.scope()["scope"] == "read"
    row = next(
        row
        for row in service.owner.get("/api/state").json()["keys"]
        if row["label"] == "revoke this test key"
    )
    service.owner.delete("/api/keys/" + row["id"]).raise_for_status()
    with pytest.raises(ReachlyError) as exc:
        api.scope()
    assert exc.value.status == 401 and token not in str(exc.value) and token not in repr(api)


@pytest.mark.parametrize("scope", ["read", "prepare"])
def test_mcp_real_stdio(service, scope):
    async def exercise():
        host_env = service.env(scope)
        if scope == "read":
            host_env["REACHLY_TOKEN"] = service.key("MCP session reader", "read")
        target = StdioServerParameters(
            command=sys.executable,
            args=["-m", "engine.mcp_server"],
            env=host_env,
            cwd=ROOT,
        )
        async with (
            asyncio.timeout(45),
            stdio_client(target) as (read, write),
            ClientSession(read, write) as session,
        ):
            init = await session.initialize()
            assert init.serverInfo.name == "Reachly" and "untrusted" in init.instructions
            tools = {t.name: t for t in (await session.list_tools()).tools}
            assert "reachly_prepare" in tools if scope == "prepare" else "reachly_prepare" not in tools
            assert all(
                "send" not in key and "approve" not in key and "settings" not in key for key in tools
            )
            assert tools["reachly_leads"].annotations.readOnlyHint
            assert tools["reachly_leads"].outputSchema["type"] == "object"
            assert tools["reachly_leads"].outputSchema["properties"].keys() == {
                "items",
                "matched",
                "offset",
            }
            assert tools["reachly_leads"].inputSchema["properties"]["limit"]["maximum"] == 25
            resources = await session.list_resources()
            assert len(resources.resources) == 1
            schema = await session.read_resource(AnyUrl("reachly://schema"))
            paths = json.loads(schema.contents[0].text)["paths"]
            assert ("/api/run/{action}" in paths) == (scope == "prepare")

            async def call(tool, **arguments):
                result = await session.call_tool("reachly_" + tool, arguments)
                assert not result.isError, result.content
                assert (
                    service.read not in result.model_dump_json()
                    and service.prepare not in result.model_dump_json()
                    and host_env["REACHLY_TOKEN"] not in result.model_dump_json()
                )
                return result.structuredContent

            assert (await call("status"))["scope"] == scope
            assert (await call("summary"))["prospects"] >= 8
            lead = (await call("leads", query="amara-law.example"))["items"][0]
            assert "email" not in lead
            single = await call("lead", lead_id=lead["id"])
            assert single["name"] == "Amara Law Group" and "email" not in single
            assert (await call("lead", lead_id=lead["id"], include_contact=True))["email"].endswith(
                ".example"
            )
            if scope == "read":
                assert all(t.annotations.readOnlyHint for t in tools.values())
                key = next(
                    row
                    for row in service.owner.get("/api/state").json()["keys"]
                    if row["label"] == "MCP session reader"
                )
                service.owner.delete("/api/keys/" + key["id"]).raise_for_status()
                denied = await session.call_tool("reachly_leads", {})
                assert denied.isError
                assert host_env["REACHLY_TOKEN"] not in denied.model_dump_json()
                return
            assert not tools["reachly_prepare"].annotations.readOnlyHint
            assert tools["reachly_prepare"].annotations.openWorldHint
            assert tools["reachly_prepare"].outputSchema["properties"]["jobs"]["type"] == "array"
            bad = await session.call_tool(
                "reachly_prepare", {"action": "send", "lead_ids": [lead["id"]]}
            )
            assert bad.isError
            created = await call("add_lead", name="Blue Orchid", domain="orchid.example", tag="MCP demo")
            assert created["lead"]["domain"] == "orchid.example"
            queued = await call("discover", query=QUERY, provider="sample", limit=5)

            async def until_done(identifier):
                for _ in range(50):
                    job = await call("job", job_id=identifier)
                    if job["status"] == "done":
                        return job["result"]
                    assert job["status"] in ("queued", "running")
                    await asyncio.sleep(0.25)
                pytest.fail("MCP job did not complete")

            search_id = (await until_done(queued["job"]))["search_id"]
            search = await call("search", search_id=search_id)
            saved = await call(
                "save_results",
                search_id=search_id,
                domains=[search["results"][0]["domain"]],
                tag="MCP demo",
            )
            prepared = await call("prepare", action="draft", lead_ids=saved["ids"])
            draft_id = (await until_done(prepared["jobs"][0]))["draft_id"]
            drafts = await call("drafts", lead_id=saved["ids"][0])
            assert any(item["id"] == draft_id and not item["approved"] for item in drafts["items"])
            assert (await call("activity", kind="jobs"))["matched"] >= 1

    asyncio.run(exercise())


@pytest.mark.parametrize(
    "url",
    [
        "http://server.example",
        "http://localhost.example",
        "http://[::1]evil",
        "ftp://127.0.0.1",
        "http://127.0.0.1:80/admin",
        "http://127.0.0.1:1234?token=private",
        "https://owner:password@server.example",
        "https://server.example/#frag",
        "https://server.example\\@private",
        "https://server.example:99999",
        "http://127.0.0.1\r\nAuthorization",
    ],
)
def test_rejects_insecure_or_ambiguous_origins(url):
    with pytest.raises(ReachlyError) as exc:
        Reachly(url, "sample")
    assert "password" not in str(exc.value) and "private" not in str(exc.value)


def test_redirects_proxies_and_key_leaks_blocked(monkeypatch):
    token = "rl_" + "secret" * 8
    calls = []

    @contextmanager
    def redirect(method, url, **kwargs):
        calls.append(url)
        assert kwargs["headers"]["Authorization"] == "Bearer " + token
        assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False
        yield httpx.Response(307, headers={"location": "https://other.example/"}, json={"detail": token})

    monkeypatch.setattr(httpx, "stream", redirect)
    with pytest.raises(ReachlyError) as exc:
        Reachly("https://workspace.example", token).scope()
    assert exc.value.status == 307 and token not in str(exc.value)
    assert calls == ["https://workspace.example/api/scope"]


def test_no_interface_to_settings_approval_or_delivery(monkeypatch):
    monkeypatch.setattr(httpx, "stream", lambda *a, **k: pytest.fail("unexpected request"))
    api = Reachly("http://127.0.0.1:7788", "rl_" + "x" * 48)
    for action in ("send", "approve", "launch", "../settings", "draft/../../campaigns"):
        with pytest.raises(ReachlyError):
            api.run(action, ["a" * 24])
    for method in (
        lambda: api._request("/api/keys"),
        lambda: api._request("/api/settings", {}),
        lambda: api._request("/api/health", {}, public=True),
        lambda: api._request("/api/campaigns/" + "a" * 24 + "/launch", {}),
        lambda: api.records("account"),
        lambda: api.get("lead", "../settings"),
        lambda: api.export_csv("messages"),
        lambda: api.job("../../keys"),
        lambda: api.add_lead("A", "a.example", basis="guessed"),
        lambda: api.add_lead("A", "a.example", stage="Won"),
        lambda: api.run("draft", ["a" * 24], refresh=True),
        lambda: api.run("research", ["a" * 24], prompt="unexpected"),
    ):
        with pytest.raises(ReachlyError):
            method()


def test_partial_csv_interruption_counts_confirmed_rows(monkeypatch):
    api = Reachly("http://127.0.0.1:7788")
    confirmed = []

    def add(name, domain, **kwargs):
        if domain == "second.example":
            raise ReachlyError("Check key scope.", status=403)
        confirmed.append(domain)
        return {"lead": {"id": "a" * 24}, "added": True}

    monkeypatch.setattr(api, "add_lead", add)
    with pytest.raises(ReachlyError, match="after 1 confirmed row") as error:
        api.import_csv("name,domain\nFirst,first.example\nSecond,second.example\nThird,third.example\n")
    assert error.value.status == 403
    assert confirmed == ["first.example"]


def test_public_health_never_sends_token_and_checks_response(monkeypatch):
    token = "rl_" + "s" * 48

    @contextmanager
    def invalid(method, url, **kwargs):
        assert method == "GET" and url == "http://127.0.0.1:7788/api/health"
        assert "Authorization" not in kwargs["headers"]
        assert kwargs["headers"]["Host"] == "localhost:7788"
        yield httpx.Response(200, json={"status": "ok", "worker": token})

    monkeypatch.setattr(httpx, "stream", invalid)
    with pytest.raises(ReachlyError) as exc:
        Reachly("http://localhost:7788", token).health()
    assert token not in str(exc.value)


def test_sdk_rejects_oversized_download_and_wrong_content_types(monkeypatch):
    token = "rl_" + "x" * 48
    rows = iter(
        [
            httpx.Response(200, text="wrong content type"),
            httpx.Response(200, headers={"Content-Type": "text/csv", "Content-Encoding": "unexpected"}),
            httpx.Response(200, headers={"Content-Type": "text/csv"}, content=b"12345"),
        ]
    )

    @contextmanager
    def export(*args, **kwargs):
        yield next(rows)

    monkeypatch.setattr(httpx, "stream", export)
    monkeypatch.setattr("engine.sdk.MAX_RESPONSE", 4)
    api = Reachly("https://workspace.example", token)
    for message in ("Expected a CSV", "Accept-Encoding", "client limit"):
        with pytest.raises(ReachlyError, match=message):
            api.export_csv("leads")


def test_wait_timeout_does_not_requeue_or_cancel(monkeypatch):
    identifier = "a" * 24
    api = Reachly("http://localhost:7788", "")
    requests = []

    def pending(path, **kwargs):
        requests.append(path)
        assert 0 < kwargs["timeout"] <= 0.05
        return dict(
            id=identifier,
            action="research",
            status="running",
            progress=10,
            attempts=1,
            created=1,
            updated=2,
            due=1,
            error="",
            result={},
        )

    monkeypatch.setattr(api, "_object", pending)
    with pytest.raises(ReachlyError, match="still pending"):
        api.wait(identifier, timeout=0.05)
    assert requests == ["/api/jobs/" + identifier]
