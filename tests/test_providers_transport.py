"""Network guards and delegated account authorization, with no external connections."""

import base64
import hashlib
import json
import socket
import ssl
from urllib.parse import parse_qs, urlsplit

import pytest

from engine import providers
from engine.providers import _net, mail, oauth

PUBLIC_NAME = "smtp.example.org"
CALLBACK = "https://outbound.example.org/api/oauth/callback"
OAUTH = {
    "provider": "microsoft",
    "client_id": "workspace-app",
    "client_secret": "client-secret-sample",
    "email": "owner@example.org",
    "refresh_token": "old-token-sample",
}


@pytest.mark.parametrize(
    "bad",
    [
        "127.0.0.1",
        "0.0.0.0",
        "0x7f000001",
        "localhost",
        "smtp.local",
        "foo.internal",
        "smtp.example.com:587",
        "https://smtp.example.com",
        "a@b.example",
        "[::1]",
        "foo.invalid.",
        "smtp.example.com\r\nAUTH",
    ],
)
def test_host_rejected_before_resolution(monkeypatch, bad):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: pytest.fail("unexpected DNS query"))
    with pytest.raises(providers.ProviderError):
        _net.connect(bad, 587, 1)


def _target(ip):
    if ":" in ip:
        return socket.AF_INET6, socket.SOCK_STREAM, 6, "", (ip, 587, 0, 0)
    return socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 587)


@pytest.mark.parametrize(
    "bad",
    [
        "127.0.0.1",
        "169.254.169.254",
        "168.63.129.16",
        "100.100.100.200",
        "10.0.0.1",
        "192.168.0.1",
        "224.0.0.1",
        "192.0.2.1",
        "::",
        "::1",
        "fe80::1",
        "ff02::1",
        "::ffff:127.0.0.1",
        "64:ff9b::7f00:1",
        "2002:7f00:1::",
        "2606:4700:4700::1111%2",
    ],
)
def test_mixed_dns_answers_blocked(monkeypatch, bad):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [_target("1.1.1.1"), _target(bad)])
    monkeypatch.setattr(socket, "socket", lambda *a, **k: pytest.fail("no outbound connection expected"))
    with pytest.raises(providers.ProviderError, match="public"):
        _net.connect(PUBLIC_NAME, 587, 2)


def test_dns_resolved_only_once_and_original_socket_address_used(monkeypatch):
    calls = []

    class Endpoint:
        def settimeout(self, timeout):
            assert timeout <= 2

        def connect(self, target):
            calls.append(target)

    def resolve(host, port, **kwargs):
        calls.append((host, port))
        return [_target("1.1.1.1")] if len(calls) == 1 else [_target("127.0.0.1")]

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    monkeypatch.setattr(socket, "socket", lambda *a, **k: Endpoint())
    _net.connect(PUBLIC_NAME, 587, 2)
    assert calls == [(PUBLIC_NAME, 587), ("1.1.1.1", 587)]


class _FixtureHTTP:
    status = 200
    data = b'{"id":"message"}'

    def __init__(self, host, port=443, **kwargs):
        assert host == "api.openai.com" and port == 443
        assert kwargs["context"].verify_mode == ssl.CERT_REQUIRED
        assert kwargs["context"].check_hostname
        self.closed = False

    def request(self, method, path, body, headers):
        assert method == "POST" and path == "/v1/responses"
        assert json.loads(body) == {"input": "sample"}
        assert headers["Authorization"] == "Bearer sample-key"

    def getresponse(self):
        return self

    def read(self, count):
        return self.data[:count]

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


def _post():
    return _net.post(
        "api.openai.com",
        "/v1/responses",
        {"input": "sample"},
        headers={"Authorization": "Bearer sample-key"},
    )


@pytest.mark.parametrize(
    "code,retryable",
    [
        (301, False),
        (401, False),
        (429, True),
        (500, True),
        (408, True),
        (422, False),
    ],
)
def test_no_redirect_credentials_or_remote_error_leaks(monkeypatch, code, retryable):
    monkeypatch.setattr(_net, "_HTTPS", _FixtureHTTP)
    monkeypatch.setattr(_FixtureHTTP, "status", code)
    monkeypatch.setattr(_FixtureHTTP, "data", b'{"error":"sensitive PII"}')
    with pytest.raises(providers.ProviderError) as exc:
        _post()
    assert exc.value.retryable is retryable
    assert not exc.value.uncertain
    assert str(code) in str(exc.value)
    assert "sample-key" not in str(exc.value) and "sensitive" not in str(exc.value)


def test_bounded_json_object_only(monkeypatch):
    monkeypatch.setattr(_net, "_HTTPS", _FixtureHTTP)
    assert _post() == {"id": "message"}
    for bad in (b"[]", b"broken", b" " * (_net._MAX_JSON + 1)):
        monkeypatch.setattr(_FixtureHTTP, "data", bad)
        with pytest.raises(providers.ProviderError):
            _post()


@pytest.mark.parametrize(
    "host,route",
    [
        ("unknown.example", "/v1/responses"),
        ("127.0.0.1", "/admin"),
        ("169.254.169.254", "/api/chat"),
    ],
)
def test_unknown_hosts_and_local_paths_are_not_endpoints(host, route):
    with pytest.raises(providers.ProviderError, match="Unsupported"):
        _net.post(host, route, {})


@pytest.mark.parametrize(
    "provider,auth_host,token_host,scope",
    [
        ("google", "accounts.google.com", "oauth2.googleapis.com", "https://mail.google.com/"),
        (
            "microsoft",
            "login.microsoftonline.com",
            "login.microsoftonline.com",
            "https://outlook.office.com/SMTP.Send",
        ),
    ],
)
def test_pkce_and_oauth_form_exchange(monkeypatch, provider, auth_host, token_host, scope):
    account = {**OAUTH, "provider": provider}
    start = providers.oauth_start(account, CALLBACK)
    uri = urlsplit(start["url"])
    query = parse_qs(uri.query)
    assert uri.scheme == "https" and uri.hostname == auth_host
    assert start["verifier"] not in start["url"]
    assert account["client_secret"] not in start["url"]
    assert account["refresh_token"] not in start["url"]
    assert query["code_challenge_method"] == ["S256"]
    assert query["redirect_uri"] == [CALLBACK]
    assert query["state"] == [start["state"]]
    again = providers.oauth_start(account, CALLBACK)
    assert again["state"] != start["state"] and again["verifier"] != start["verifier"]
    assert query["code_challenge"] == [
        base64.urlsafe_b64encode(hashlib.sha256(start["verifier"].encode()).digest()).decode().strip("=")
    ]
    assert scope in query["scope"][0].split()
    if provider == "google":
        assert query["access_type"] == ["offline"]
    else:
        assert "offline_access" in query["scope"][0]
        assert "IMAP.AccessAsUser.All" in query["scope"][0]

    def exchange(host, path, data, *, form):
        assert form and host == token_host and path.endswith("/token")
        assert data == {
            "code": "test-code",
            "code_verifier": start["verifier"],
            "grant_type": "authorization_code",
            "redirect_uri": CALLBACK,
            "client_id": account["client_id"],
            "client_secret": account["client_secret"],
        }
        return {"refresh_token": "new-token-sample", "access_token": "short-lived-sample"}

    monkeypatch.setattr(oauth, "post", exchange)
    assert providers.oauth_exchange(account, CALLBACK, "test-code", start["verifier"]) == {
        "refresh_token": "new-token-sample"
    }


@pytest.mark.parametrize(
    "url",
    [
        "http://insecure.example.org/callback",
        "javascript:alert(1)",
        "https://user@example.org/path",
        "https://host.example.org/callback?other=https://example.org",
        "http://127.0.0.1:70000/callback",
        "https://bad.example.org/path#fragment",
        "http://localhost.evil.example/callback",
    ],
)
def test_callbacks_reject_unsafe_origins(url):
    with pytest.raises(providers.ProviderError):
        providers.oauth_start(OAUTH, url)


def test_loopback_callback_and_invalid_tenant():
    assert providers.oauth_start(OAUTH, "http://127.0.0.1:8123/api/oauth/callback")["state"]
    with pytest.raises(providers.ProviderError):
        providers.oauth_start({**OAUTH, "tenant": "organizations/../bad"}, CALLBACK)


def test_rotated_credentials_persist_once_before_mail(monkeypatch):
    changes = []

    def refresh(host, path, data, *, form):
        assert form and host == "login.microsoftonline.com"
        assert data["grant_type"] == "refresh_token"
        assert data["refresh_token"] == OAUTH["refresh_token"]
        assert "code" not in data
        return {"access_token": "access-sample", "refresh_token": "rotated-sample"}

    monkeypatch.setattr(oauth, "post", refresh)
    account = mail._resolve(
        {
            **OAUTH,
            "smtp_host": "untrusted.example",
            "imap_host": "untrusted.example",
            "username": "untrusted",
        },
        changes.append,
    )
    assert account.username == OAUTH["email"]
    assert (account.smtp_host, account.imap_host) == ("smtp.office365.com", "outlook.office365.com")
    assert account.auth_string.endswith("\x01auth=Bearer access-sample\x01\x01")
    assert "access-sample" not in repr(account)
    assert changes == ["rotated-sample"]
    with pytest.raises(providers.ProviderError, match="persistence"):
        mail._resolve(OAUTH, None)
    with pytest.raises(providers.ProviderError, match="save") as exc:
        mail._resolve(OAUTH, lambda _: (_ for _ in ()).throw(ValueError("rotated-sample")))
    assert "rotated-sample" not in str(exc.value)
