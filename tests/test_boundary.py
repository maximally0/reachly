"""A browser can cancel a response before its first byte, especially during navigation."""

import asyncio

import pytest

from engine.auth import Boundary


def run_request(monkeypatch, application, method="GET", path="/app/"):
    monkeypatch.setenv("REACHLY_ORIGIN", "http://127.0.0.1:7788")
    scope = {
        "type": "http",
        "scheme": "http",
        "method": method,
        "path": path,
        "headers": [(b"host", b"127.0.0.1:7788")],
        "query_string": b"",
    }
    sent = []

    async def disconnected():
        return {"type": "http.disconnect"}

    async def collect(message):
        sent.append(message)

    asyncio.run(Boundary(application)(scope, disconnected, collect))
    return sent


def test_disconnect_before_headers(monkeypatch):
    async def interrupted(scope, receive, send):
        assert (await receive())["type"] == "http.disconnect"

    assert run_request(monkeypatch, interrupted) == []


def test_no_exception_masking(monkeypatch):
    async def broken(scope, receive, send):
        raise RuntimeError("failed during send")

    with pytest.raises(RuntimeError, match="failed during send"):
        run_request(monkeypatch, broken)


def test_duplicate_headers_and_chunks_retained(monkeypatch):
    async def stream(scope, receive, send):
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"set-cookie", b"a=1"), (b"set-cookie", b"b=2")],
            }
        )
        await send({"type": "http.response.body", "body": b"start", "more_body": True})
        await send({"type": "http.response.body", "body": b"finish"})

    head, first, last = run_request(monkeypatch, stream, path="/api/state")
    fields = head["headers"]
    assert [value for name, value in fields if name == b"set-cookie"] == [b"a=1", b"b=2"]
    assert (b"cache-control", b"no-store") in fields
    assert (b"x-frame-options", b"DENY") in fields
    assert first["more_body"] and first["body"] + last["body"] == b"startfinish"


def test_rejections_get_response_policy(monkeypatch):
    async def private(scope, receive, send):
        pytest.fail("Must reject a write without the request header")

    head, _ = run_request(monkeypatch, private, method="POST", path="/api/login")
    assert head["status"] == 403
    assert (b"cache-control", b"no-store") in head["headers"]
    assert (b"x-content-type-options", b"nosniff") in head["headers"]
