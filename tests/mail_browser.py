"""Opt-in private browser acceptance on an isolated HTTP, SMTP and IMAP lab.

Run with python -m pytest -q -s tests/mail_browser.py after building the UI.
The subprocess can use only the HTTP origin assigned below. The mail fixture
replaces all server-side outbound TCP connections with the local TLS peer.
"""

import os
import secrets
import socket
import subprocess
import threading
import time
from pathlib import Path

import pytest
import test_mail_roundtrip as mail
import uvicorn
from test_mail_roundtrip import local_mail as local_mail

from engine import store, worker
from engine.app import app

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def web_lab(monkeypatch):
    """Start the listener before replacing DNS. The paired TestClient owns app startup."""
    assert (ROOT / "out" / "app" / "index.html").is_file(), "Build the web export first"
    token = secrets.token_hex(24)

    async def gate(scope, receive, send):
        if (b"x-reachly-fixture", token.encode()) not in scope["headers"]:
            await send({"type": "http.response.start", "status": 403, "headers": []})
            await send({"type": "http.response.body", "body": b""})
            return
        await app(scope, receive, send)

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        origin = f"http://127.0.0.1:{listener.getsockname()[1]}"
        monkeypatch.setattr(mail, "ORIGIN", origin)
        config = uvicorn.Config(
            gate,
            lifespan="off",
            access_log=False,
            log_config=None,
            proxy_headers=False,
            ws="none",
            loop="asyncio",
        )
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 15
            while not server.started and time.monotonic() < deadline:
                time.sleep(0.05)
            assert server.started
            yield origin, token
        finally:
            server.should_exit = True
            thread.join(10)
            assert not thread.is_alive()


def test_private_browser_transport(web_lab, local_mail):
    origin, token = web_lab
    _, box = local_mail
    assert origin == store.public_origin() == mail.ORIGIN
    environment = {k: v for k, v in os.environ.items() if not k.startswith("REACHLY_")}
    environment.update(FIXTURE_ORIGIN=origin, FIXTURE_HEADER=token, FIXTURE_PASSWORD=box.password)
    outcomes = []
    deadline = time.monotonic() + 150
    with subprocess.Popen(["node", "tests/mail_browser.mjs"], cwd=ROOT, env=environment) as browser:
        try:
            while browser.poll() is None:
                assert time.monotonic() < deadline, "Browser stopped responding"
                job = worker.claim()
                if not job:
                    time.sleep(0.13)
                    continue
                action = job["action"]
                assert action in {"test_account", "verify", "draft", "test_send", "send", "sync"}
                worker.run_job(job)
                with store.transaction(False) as db:
                    row = db.one("SELECT status, error, due FROM jobs WHERE id=?", (job["id"],))
                status = row["status"]
                outcomes.append((action, status))
                print(action, status, flush=True)
                if outcomes == [("test_account", "failed")]:
                    assert "TLS" in row["error"] and not box.messages
                    box.trust_ca()
                elif (action, status) == ("send", "queued"):
                    assert row["error"] == "Spacing mailbox deliveries" and len(box.messages) == 1
                    box.now = row["due"]
                else:
                    assert status == "done", (action, status)
                    if action == "test_send":
                        assert len(box.messages) == 1 and box.messages[0]["To"] == mail.OWNER
                    if action == "send":
                        assert len(box.messages) == 2 and box.messages[1]["To"] == mail.RECIPIENT
                        content = box.messages[1].get_content()
                        assert "example for the team" in content and "1 Example Lane" in content
                        assert "unsubscribe" in content
                        box.reply = mail._reply(box.messages[1], box.now)
            assert browser.returncode == 0
        finally:
            if browser.poll() is None:
                browser.terminate()
                browser.wait(timeout=15)

    assert outcomes == [
        ("test_account", "failed"),
        ("test_account", "done"),
        ("verify", "done"),
        ("draft", "done"),
        ("test_send", "done"),
        ("send", "queued"),
        ("send", "done"),
        ("sync", "done"),
    ]
    with store.transaction(False) as db:
        stopped = db.one("SELECT error,due FROM jobs WHERE status='skipped' AND action='send'")
    assert stopped and stopped["error"] == "Stopped after incoming mail"
    box.now = stopped["due"]
    assert worker.claim() is None and len(box.messages) == 2
    assert box.sni == [mail.SMTP, mail.SMTP, mail.IMAP, mail.SMTP, mail.SMTP, mail.IMAP]
