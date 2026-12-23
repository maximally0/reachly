"""Exercise a new local Compose project end to end. No provider or real mail calls.

Run from a checkout with Docker Desktop or a local Linux engine:
    python tests/docker_smoke.py
    python tests/docker_smoke.py --postgres --https

--https checks real TLS over loopback with an ephemeral Caddy CA. Only the
test client trusts that certificate. No host trust settings are changed.
--api-only skips the web stage, for faster backend iteration.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import http.client
import json
import os
import re
import runpy
import secrets
import socket
import ssl
import subprocess
import tempfile
import time
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
ICP = "US immigration law firms with 5–30 employees focused on O-1 and EB-1A visas"


def check(condition, message):
    if not condition:
        raise AssertionError(message)


class Stack:
    """Keep test resources separate from existing deployments, including the image tag."""

    def __init__(self, args, folder):
        self.args = args
        self.temp = folder
        self.name = "reachly-smoke-" + secrets.token_hex(8)
        self.image = self.name + "-app:local"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("REACHLY_", "COMPOSE_"))}
        with socket.socket() as sock, socket.socket() as tls:
            sock.bind(("127.0.0.1", 0))
            tls.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
            self.tls_port = tls.getsockname()[1]
        self.env.update(COMPOSE_DISABLE_ENV_FILE="1", REACHLY_PORT=str(self.port))
        self.files = ["-f", "compose.yaml"]
        self.origin = f"http://127.0.0.1:{self.port}"
        self.password = secrets.token_urlsafe(32)
        self.canary = "synthetic-" + secrets.token_urlsafe(32)
        self.hidden = {self.password, self.canary}
        if args.postgres or args.https_config:
            folder = folder / "secrets"
            runpy.run_path(str(ROOT / "docker" / "init_secrets.py"))["create"](folder)
            self.env["REACHLY_SECRETS_DIR"] = str(folder)
            if args.postgres:
                self.files += ["-f", "compose.postgres.yaml"]
                # Exercise URL encoding of the app password.
                password = folder / "db-password"
                if os.name == "posix":
                    password.chmod(0o600)
                with password.open("ab") as stream:
                    stream.write(b"@:/?#%")
                if os.name == "posix":
                    password.chmod(0o444)
            if args.https_config:
                self.files += ["-f", "docker/compose.https.yaml"]
                self.files += ["-f", "docker/compose.tls-test.yaml"]
                self.origin = f"https://127.0.0.1:{self.tls_port}"
                self.env["REACHLY_TLS_TEST_PORT"] = str(self.tls_port)
                self.env["REACHLY_ORIGIN"] = self.origin
                self.setup = (folder / "setup-code").read_text()
            for path in folder.iterdir():
                self.hidden.add(path.read_text())
            self.hidden |= {quote(value, safe="") for value in self.hidden}
        if args.api_only:
            self.files += ["-f", "docker/compose.runtime.yaml"]

    def redact(self, text):
        for value in self.hidden:
            text = text.replace(value, "<redacted>")
        return text

    def docker(self, *args):
        result = subprocess.run(
            ["docker", *args],
            cwd=ROOT,
            env=self.env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=1200,
        )
        if result.returncode:
            raise RuntimeError(self.redact(result.stdout + result.stderr)[-2400:])
        return result.stdout.strip()

    def compose(self, *args):
        return self.docker("compose", "--progress", "quiet", "-p", self.name, *self.files, *args)

    def preflight(self):
        host = self.env.get("DOCKER_HOST") or ""
        current = self.docker("context", "inspect", "--format", "{{.Endpoints.docker.Host}}")
        for endpoint in (current, host or current):
            check(endpoint.startswith(("unix:///", "npipe:////./pipe/")), "Use a local Docker engine.")
        selector = f"label=com.docker.compose.project={self.name}"
        for resource in ("container", "network", "volume"):
            opts = ["--all"] if resource == "container" else []
            check(
                not self.docker(resource, "ls", *opts, "-q", "--filter", selector), "Project collision"
            )
        check(not self.docker("image", "ls", "-q", self.image), "Image tag already exists")
        config = json.loads(self.compose("config", "--format", "json"))
        check(config["name"] == self.name, "Unexpected Compose project")
        for name, service in config["services"].items():
            check(not service.get("privileged"), "Privileged service")
            check(not service.get("network_mode"), "Unexpected network mode")
            if name in ("api", "worker"):
                check(service["image"] == self.image, "Unexpected application image")
            for port in service.get("ports", []):
                check(
                    name in ("api", "caddy") and port["host_ip"] == "127.0.0.1",
                    "Published non-loopback port",
                )
        for volume in config["volumes"].values():
            check(
                not volume.get("external") and volume["name"].startswith(self.name + "_"), "Shared data"
            )

    def up(self, *options):
        self.compose("up", *options, "--wait", "--wait-timeout", "90")
        if self.args.https_config:
            pem = self.compose(
                "exec", "-T", "caddy", "cat", "/data/caddy/pki/authorities/local/root.crt"
            )
            self.context = ssl.create_default_context(cadata=pem)

    def cleanup(self):
        self.compose("down", "--volumes")
        if self.docker("image", "ls", "-q", self.image):
            labels = json.loads(
                self.docker("image", "inspect", self.image, "--format", "{{json .Config.Labels}}")
            )
            check(labels.get("com.docker.compose.project") == self.name, "Unexpected image owner")
            self.docker("image", "rm", self.image)

    def inspect(self):
        ids = self.compose("ps", "--all", "--quiet").splitlines()
        check(len(ids) == 2 + self.args.postgres + self.args.https_config, "Missing services")
        info = self.docker("inspect", *ids)
        check(self.redact(info) == info, "Plaintext secret in Docker metadata")
        for record in json.loads(info):
            config = record["HostConfig"]
            check(config["ReadonlyRootfs"] and "ALL" in config["CapDrop"], "Unrestricted service")
            check("no-new-privileges:true" in config["SecurityOpt"], "Missing no-new-privileges")
            check(record["Config"]["User"] in ("10001:10001", "70:70"), "Unexpected UID")
            check(record["State"]["Health"]["Status"] == "healthy", "Failed health check")
        modes = self.compose(
            "exec",
            "-T",
            "api",
            "python",
            "-c",
            """
from pathlib import Path
import os
print(os.getuid(), oct(Path('/var/lib/reachly').stat().st_mode & 0o777))
""",
        )
        check(modes == "10001 0o700", "Unsafe volume permissions")

    def restore(self):
        """Open the restored database on a separate path, never on a running database."""
        if self.args.postgres:
            pg = ["exec", "-T", "postgres"]
            restricted = self.compose(
                *pg,
                "psql",
                "-U",
                "postgres",
                "-d",
                "reachly",
                "-Atc",
                "SELECT NOT (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication) FROM pg_roles WHERE rolname='reachly'",
            )
            check(restricted == "t", "Application role has elevated privileges")

        backup = runpy.run_path(str(ROOT / "docker" / "backup.py"))["Backup"]
        folder = self.temp / "archive"
        vault = None if self.args.https_config else self.temp / "stored-key"
        settings = {
            **self.env,
            "COMPOSE_FILE": os.pathsep.join(self.files[1::2]),
            "COMPOSE_PROJECT_NAME": self.name,
            "COMPOSE_PROGRESS": "quiet",
        }
        archive = backup(folder, vault, env=settings)
        archive.create()
        check(self.canary.encode() not in archive.data.read_bytes(), "Plaintext API key in snapshot")
        recovery = copy.copy(self)
        recovery.name = self.name + "-recovery"
        recovery.image = recovery.name + "-app:local"
        recovery.preflight()
        settings["COMPOSE_PROJECT_NAME"] = recovery.name
        saved = backup(folder, vault, env=settings)
        check(saved.config["name"] == recovery.name, "Recovery project conflict")
        target = saved.config["services"]["api"]["build"]["target"]
        check(target == ("runtime" if self.args.api_only else "release"), "Unexpected restore target")
        try:
            original_key = saved.key
            saved.key = self.temp / "wrong-key"
            saved.key.write_text(secrets.token_urlsafe(32))
            try:
                saved.restore()
            except SystemExit as exc:
                check("does not match" in str(exc), "Wrong vault rejection")
            else:
                raise AssertionError("Accepted a different vault")
            saved.key = original_key
            saved.restore()
            try:
                saved.restore()
            except SystemExit as exc:
                check("COMPOSE_PROJECT_NAME" in str(exc), "Expected existing-project guard")
            else:
                raise AssertionError("Restored over an existing project")
            running = recovery.compose("ps", "--services", "--status", "running").splitlines()
            check(not {"api", "worker"}.intersection(running), "Restore started live work")
            result = recovery.compose(
                "run",
                "--rm",
                "--no-deps",
                "-T",
                "api",
                "python",
                "-c",
                """
import hashlib
import os
from engine import store
key = store.home() / "vault.key"
assert key.exists() != bool(os.environ.get("REACHLY_KEY"))
if key.exists():
    assert key.stat().st_mode & 0o777 == 0o600
assert store.dbpath().exists() != bool(os.environ.get("REACHLY_POSTGRES"))
with store.transaction(False) as db:
    row = db.one("SELECT id FROM workspaces WHERE slug='round-trip'")
    space = store.Space(db, row["id"])
    assert space.all("lead")[0]["domain"] == "isolated.example"
    print(hashlib.sha256(space.config("openai", True)["api_key"].encode()).hexdigest())
""",
            )
            check(result == hashlib.sha256(self.canary.encode()).hexdigest(), "Restored vault mismatch")
        finally:
            recovery.cleanup()


class Client:
    def __init__(self, stack):
        self.stack = stack
        self.host = urlsplit(stack.origin).netloc
        self.cookie = ""

    def request(self, path, data=None, *, method=None, expected=200, **headers):
        if self.stack.args.https_config and "Host" not in headers:
            conn = http.client.HTTPSConnection(
                "127.0.0.1", self.stack.tls_port, timeout=10, context=self.stack.context
            )
        else:
            conn = http.client.HTTPConnection("127.0.0.1", self.stack.port, timeout=10)
        try:
            options = {
                "Host": self.host,
                "Origin": self.stack.origin,
                "X-Reachly": "1",
                "Content-Type": "application/json",
                "Cookie": self.cookie,
                **headers,
            }
            method = method or ("POST" if data is not None else "GET")
            body = json.dumps(data) if data is not None else None
            conn.request(method, path, body=body, headers=options)
            response = conn.getresponse()
            raw = response.read().decode()
            check(
                response.status == expected,
                f"{method} {path} expected {expected}, received {response.status}",
            )
            check(self.stack.redact(raw) == raw, f"Exposed secret at {path}")
            if expected == 307:
                check(
                    response.getheader("Location") == self.stack.origin + path + "/", "Unsafe redirect"
                )
            if expected != 200:
                return None
            if self.stack.args.https_config:
                check(response.getheader("Strict-Transport-Security"), "Missing HSTS")
            if value := response.getheader("Set-Cookie"):
                cookies = SimpleCookie(value)
                key = "__Host-reachly" if self.stack.args.https_config else f"reachly_{self.stack.port}"
                item = cookies[key]
                check(item["httponly"] and item["samesite"].lower() == "lax", "Unsafe session cookie")
                check(
                    bool(item["secure"]) == self.stack.args.https_config,
                    "Incorrect secure cookie policy",
                )
                self.cookie = f"{key}={item.value}"
                self.stack.hidden.add(item.value)
            if path.startswith("/api/"):
                check(response.getheader("Cache-Control") == "no-store", "Cacheable API response")
                return json.loads(raw)
            return raw
        finally:
            conn.close()

    def check_boundary(self):
        check(self.request("/api/health")["worker"], "Missing worker heartbeat")
        self.request("/api/state", expected=401)
        self.request("/api/health", expected=421, Host="another.invalid")
        self.request("/api/demo", {}, expected=403, Origin="https://another.invalid")
        self.request("/api/demo", {}, expected=403, **{"X-Reachly": "0"})
        for path in ("/.env", "/engine/store.py", "/vault.key", "/reachly.sqlite3"):
            self.request(path, expected=404)
        if self.stack.args.api_only:
            self.request("/", expected=404)
        else:
            self.request("/app", expected=307)
            for path in ("/", "/app/", "/docs/", "/gallery/"):
                html = self.request(path)
                check("reachly" in html.lower(), f"Missing web page at {path}")
                js = re.search(r'src="(/_next/static/[^"]+\.js)"', html)
                check(js and len(self.request(js[1])) > 50, "Missing JavaScript chunk")
                css = re.search(r'href="(/_next/static/[^"]+\.css)"', html)
                check(css and len(self.request(css[1])) > 50, "Missing stylesheet")
            template = json.loads(self.request("/templates/immigration.json"))
            check(template.get("nodes") and template.get("query"), "Missing workflow template")

    def owner(self):
        public = self.request("/api/session")
        check(public["setup_required"] == self.stack.args.https_config, "Incorrect setup policy")
        check(public["demo_enabled"] != self.stack.args.https_config, "Incorrect demo default")
        payload = {"name": "Round trip", "slug": "round-trip", "password": self.stack.password}
        if self.stack.args.https_config:
            self.request("/api/demo", {}, expected=403)
            self.request("/api/register", payload, expected=403)
            payload["setup_code"] = self.stack.setup
        self.request("/api/register", payload)
        self.request("/api/leads", {"name": "Isolation", "domain": "isolated.example"})
        self.request(
            "/api/providers/openai", {"api_key": self.stack.canary, "model": "offline"}, method="PUT"
        )
        report = self.request("/api/export")
        check("keys" not in report and len(report["lead"]) == 1, "Invalid export")

    def job(self, identifier):
        for _ in range(40):
            status = self.request("/api/jobs/" + identifier)["status"]
            if status == "done":
                return
            check(status in ("queued", "running"), f"Job failed with status {status}")
            time.sleep(0.5)
        raise AssertionError("Timed out waiting for queued work")

    def resume_demo(self):
        self.request("/api/demo", {})
        check(self.request("/api/state")["workspace"]["demo"], "Expected an isolated demo")
        self.request(
            "/api/providers/openai", {"api_key": "fake", "model": "test"}, method="PUT", expected=403
        )
        self.stack.compose("stop", "worker")
        job = self.request("/api/discover", {"query": ICP, "limit": 20})["job"]
        check(self.request("/api/jobs/" + job)["status"] == "queued", "Work ran without worker")
        self.stack.up("--force-recreate", "--no-build")
        self.job(job)

    def campaign(self):
        call = self.request
        state = call("/api/state")
        check(state["workspace"]["demo"], "Refusing to run outside demo")
        search = state["search"][0]
        lead = call(
            "/api/discover/" + search["id"] + "/save", {"ids": ["parkave.example"], "tag": "Example"}
        )["ids"][0]
        for action in ("research", "enrich", "verify", "draft"):
            self.job(call("/api/run/" + action, {"ids": [lead]})["jobs"][0])
        state = call("/api/state")
        row = next(r for r in state["lead"] if r["id"] == lead)
        check(
            row["domain"] == "parkave.example" and row["verification"] == "confirmed",
            "Invalid sample lead",
        )
        call(
            "/api/leads/" + lead,
            {"name": row["name"], "domain": row["domain"], "basis": "Sample only"},
            method="PATCH",
        )
        draft = next(d for d in state["draft"] if d["lead_id"] == lead)
        content = {k: draft[k] for k in ("subject", "body", "revision")}
        call("/api/drafts/" + draft["id"], {**content, "approve": True}, method="PUT")
        campaign = call(
            "/api/campaigns",
            {
                "name": "Simulation",
                "account_id": state["account"][0]["id"],
                "draft_ids": [draft["id"]],
                "timezone": "America/New_York",
                "steps": [],
            },
        )
        review = campaign["review"]
        check(review["ready"] and review["items"][0]["email"].endswith(".example"), "Invalid simulation")
        route = "/api/campaigns/" + campaign["campaign"]["id"] + "/launch"
        decision = {"confirm": "SIMULATE", "signature": review["signature"]}
        call(route, decision)
        call(route, decision, expected=409)
        for _ in range(40):
            messages = [
                m
                for m in call("/api/state")["message"]
                if m["lead_id"] == lead and m["status"] == "sent"
            ]
            if messages:
                check(len(messages) == 1 and "unsubscribe" in messages[0]["body"], "Invalid message")
                call(
                    "/api/messages/" + messages[0]["id"] + "/record",
                    {"body": "Send an example", "classification": "reply"},
                )
                return
            time.sleep(0.5)
        raise AssertionError("No simulated message arrived")


def exercise(stack):
    print(f"{stack.name}: building and starting local services", flush=True)
    stack.up("--build")
    stack.inspect()
    owner = Client(stack)
    owner.check_boundary()
    owner.owner()
    if stack.args.https_config:
        # The isolated test explicitly opts in after checking the secure default.
        stack.env["REACHLY_DISABLE_DEMO"] = "0"
        stack.up("--no-build")
    print("Registration and isolation passed. Testing worker restart with queued discovery.", flush=True)
    demo = Client(stack)
    demo.resume_demo()
    state = owner.request("/api/state")
    check(
        len(state["lead"]) == 1 and state["lead"][0]["domain"] == "isolated.example",
        "Workspace isolation failed",
    )
    check(state["providers"][0]["model"] == "offline", "Encrypted provider did not survive")
    demo.campaign()
    print("Simulated campaign passed. Restoring a backup to a separate database.", flush=True)
    stack.restore()
    logs = stack.compose("logs", "--no-color")
    check(stack.redact(logs) == logs, "Secret in application logs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-only", action="store_true")
    parser.add_argument("--postgres", action="store_true")
    parser.add_argument("--https", dest="https_config", action="store_true")
    args = parser.parse_args()
    cache = ROOT / ".cache"
    cache.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="docker-smoke-", dir=cache) as folder:
        stack = Stack(args, Path(folder))
        stack.preflight()
        try:
            exercise(stack)
        except Exception:
            print(stack.redact(stack.compose("logs", "--tail", "15", "--no-color"))[-2500:])
            raise
        finally:
            stack.cleanup()
    print("PASS. Service, persistence and restore checks succeeded. Removed generated project.")


if __name__ == "__main__":
    main()
