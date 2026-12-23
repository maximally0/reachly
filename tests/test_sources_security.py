"""No DNS, internet connection, real credentials or SMTP required."""

import gzip
import io
import ipaddress
import time
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from engine.sources import SourceError, pages, transport


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "javascript:alert(1)",
        "http://example.org/",
        "ftp://example.org/a",
        "https://root:pass@example.org/",
        "https://login@example.org/",
        "https://example.org:8000/",
        "https://127.0.0.1/",
        "https://0177.0.0.1/",
        "https://[::1]/",
        "https://[::ffff:7f00:1]/",
        "https://0x7f000001/",
        "https://2130706433/",
        "https://localhost/",
        "https://example.lan",
        "https://router.local/",
        "https://metadata.google.internal/",
        "https://internal.arpa/",
        "https://one.example/",
        "https://127.0.0.1.nip.local/",
        "https://example.org\\@127.0.0.1/",
        "https://example.org/../admin",
        "https://example.org/page/%2e%2e/private",
        "https://example.org/a%2fprivate",
        "https://example.org//server/path",
        "https://example.org/?auth_token=secret",
        "https://example.org/q?x-amz-signature=secret",
        "https://example.org/%0d%0aX-Header:1",
        "https://example.org/\r\nX-Header: test",
        "https://example.org:",
        "https://example.org:invalid/",
        "https://example.org./",
    ],
)
def test_invalid_public_destination(url):
    with pytest.raises(SourceError) as exc:
        transport.safe_url(url, bare=True)
    assert "secret" not in str(exc.value)


def test_canonical_origin_and_path():
    assert (
        transport.safe_url("Bücher.de:443/über?q=1#section", bare=True)
        == "https://xn--bcher-kva.de/%C3%BCber?q=1"
    )
    assert (
        transport.endpoint_url("https://search.example.org/", "/search")
        == "https://search.example.org/search"
    )
    assert (
        transport.endpoint_url("https://search.example.org/search", "/search")
        == "https://search.example.org/search"
    )
    with pytest.raises(SourceError):
        transport.endpoint_url("https://search.example.org/?q=", "/search")


@pytest.mark.parametrize(
    "address",
    [
        "127.1.2.3",
        "10.0.0.1",
        "169.254.169.254",
        "168.63.129.16",
        "100.100.100.200",
        "172.16.0.1",
        "192.168.0.1",
        "192.0.0.9",
        "198.18.1.1",
        "224.1.2.3",
        "255.255.255.255",
        "::",
        "::1",
        "::ffff:172.16.1.1",
        "64:ff9b::c0a8:1",
        "fe80::1",
        "ff02::1",
        "fd00::a",
        "2001:db8::1",
        "2002:7f00:1::",
        "2001::dead:beef",
    ],
)
def test_reject_non_public_and_transition_addresses(address):
    assert not transport.public_ip(address)


def test_reject_mixed_dns_results(monkeypatch):
    calls = []

    def resolve(host, kind, **kw):
        calls.append((host, kind))
        assert kw["search"] is False
        assert kw["lifetime"] <= 3
        return [SimpleNamespace(address="1.1.1.1" if kind == "A" else "fd00::10")]

    monkeypatch.setattr(transport.dns.resolver, "resolve", resolve)
    monkeypatch.setattr(
        transport.socket, "socket", lambda *_: pytest.fail("Unsafe connection attempted")
    )
    with pytest.raises(SourceError, match="non-public"):
        transport._connect("example.org", time.monotonic() + 5)
    assert calls == [("example.org", "A"), ("example.org", "AAAA")]


def test_peer_is_pinned_but_certificate_uses_hostname(monkeypatch):
    tcp, context = MagicMock(), MagicMock()
    approved = "2606:4700:4700::1111"
    assert transport.public_ip(approved)
    monkeypatch.setattr(transport, "_resolve", lambda *a: [approved])
    monkeypatch.setattr(transport.ssl, "create_default_context", lambda **kw: context)
    monkeypatch.setattr(transport.socket, "socket", lambda *a: tcp)
    monkeypatch.setattr(transport.socket, "getaddrinfo", lambda *a: pytest.fail("Second DNS lookup"))
    tls = transport._connect("example.org", time.monotonic() + 3)
    tcp.connect.assert_called_once_with((approved, 443))
    context.wrap_socket.assert_called_once_with(tcp, server_hostname="example.org")
    assert tls is context.wrap_socket.return_value
    assert ipaddress.ip_address(approved).is_global


def test_bad_tls_certificate_never_falls_back_to_http(monkeypatch):
    context, tcp = MagicMock(), MagicMock()
    context.wrap_socket.side_effect = transport.ssl.SSLCertVerificationError("sensitive diagnostic")
    monkeypatch.setattr(transport, "_resolve", lambda *a: ["1.1.1.1", "1.0.0.1"])
    monkeypatch.setattr(transport.ssl, "create_default_context", lambda **kw: context)
    monkeypatch.setattr(transport.socket, "socket", lambda *a: tcp)
    with pytest.raises(SourceError, match="trusted HTTPS") as result:
        transport._connect("example.org", time.monotonic() + 3)
    assert "sensitive" not in str(result.value)
    assert not result.value.retryable
    tcp.close.assert_called_once()


class Raw:
    def __init__(self, body: bytes, **headers):
        self.body, self.headers = body, headers

    def read(self, count):
        return self.body[:count]

    def getheader(self, key):
        return self.headers.get(key)


def test_response_budgets_and_truncation():
    assert transport._body(Raw(b"yes"), 3) == b"yes"
    assert transport._body(Raw(gzip.compress(b"yes"), **{"Content-Encoding": "gzip"}), 100) == b"yes"
    with pytest.raises(SourceError, match="download limit"):
        transport._body(Raw(b"large"), 3)
    with pytest.raises(SourceError, match="Expanded"):
        transport._body(Raw(gzip.compress(b"x" * 10000), **{"Content-Encoding": "gzip"}), 100)
    with pytest.raises(SourceError, match="incomplete"):
        transport._body(Raw(b"short", **{"Content-Length": "8"}), 10)
    with pytest.raises(SourceError, match="Unsupported"):
        transport._body(Raw(b"unknown", **{"Content-Encoding": "br"}), 20)


@pytest.mark.parametrize(
    "status,retryable,after", [(301, False, 0), (403, False, 0), (429, True, 60), (503, True, 120)]
)
def test_no_auth_redirect_or_error_body_leak(monkeypatch, status, retryable, after):
    headers = {
        "location": "https://other.example.org/",
        **({"retry-after": "120"} if status == 503 else {}),
    }
    mocked = MagicMock(
        return_value=transport.Response(
            "https://example.org/", status, headers, b'{"secret":"provider-api-key"}'
        )
    )
    monkeypatch.setattr(transport, "fetch", mocked)
    with pytest.raises(SourceError) as exc:
        transport.api_request("https://example.org/", headers={"Authorization": "provider-api-key"})
    assert "provider-api-key" not in str(exc.value)
    assert exc.value.retryable is retryable and exc.value.retry_after == after
    mocked.assert_called_once()


class MemoryTLS:
    """Exercise the standard HTTP parser and actual request bytes without a listener."""

    def __init__(self, response):
        self.response, self.sent = response, bytearray()
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        self.closed = True

    def makefile(self, mode):
        assert mode == "rb"
        return io.BytesIO(self.response)

    def sendall(self, data):
        self.sent.extend(data)

    def settimeout(self, seconds):
        assert 0 < seconds <= 25


def _memory_connection(monkeypatch, response):
    tls = MemoryTLS(response)
    monkeypatch.setattr(transport, "_connect", lambda _host, _deadline: tls)
    monkeypatch.setattr(transport, "_next_request", {})
    monkeypatch.setattr(transport, "_last_request", {})
    return tls


def test_actual_http_wire_format_and_json(monkeypatch):
    response = (
        b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
        b"X-Robots-Tag: noarchive\r\nX-Robots-Tag: noindex\r\nContent-Length: 11\r\n\r\n"
        b'{"ok":true}'
    )
    socket = _memory_connection(monkeypatch, response)
    body, headers = transport.api_request(
        "https://api.example.org/v0/check_email?lang=en",
        headers={"x-reacher-secret": "fixture-token"},
        payload={"to_email": "test@example.org"},
    )
    assert body == {"ok": True} and headers["x-robots-tag"] == "noarchive, noindex"
    text = socket.sent.decode()
    assert text.startswith("POST /v0/check_email?lang=en HTTP/1.1\r\nHost: api.example.org\r\n")
    assert "x-reacher-secret: fixture-token\r\n" in text
    assert text.endswith('{"to_email": "test@example.org"}') and socket.closed


@pytest.mark.parametrize(
    "response,expected",
    [
        (b"HTTP/1.1 206 Partial Content\r\n\r\n", "Partial"),
        (b"HTTP/1.1 200 OK\r\n\r\nprivate details", "valid JSON"),
        (b"HTTP/1.1 200 OK\r\n\r\n[]", "Unexpected response"),
        (b"not-http", "incomplete"),
        (b"HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\n\r\nmalformed", "incomplete"),
    ],
)
def test_malformed_or_partial_replies_fail_closed(monkeypatch, response, expected):
    socket = _memory_connection(monkeypatch, response)
    with pytest.raises(SourceError, match=expected) as result:
        transport.api_request("https://api.example.org/")
    assert "private details" not in str(result.value) and socket.closed


def test_http_rate_limit_stops_subsequent_calls(monkeypatch):
    socket = _memory_connection(monkeypatch, b"HTTP/1.1 429 Busy\r\nRetry-After: 120\r\n\r\n")
    with pytest.raises(SourceError) as exc:
        transport.api_request("https://api.example.org/")
    assert exc.value.retry_after == 120
    with pytest.raises(SourceError, match="cooling"):
        transport.api_request("https://api.example.org/")
    assert socket.sent.count(b"GET ") == 1


def test_resolution_errors_and_request_deadline(monkeypatch):
    def error(*args, **kwargs):
        raise transport.dns.resolver.NXDOMAIN()

    monkeypatch.setattr(transport.dns.resolver, "resolve", error)
    with pytest.raises(SourceError, match="No such website") as exc:
        transport._resolve("example.org", time.monotonic() + 1)
    assert not exc.value.retryable
    with pytest.raises(SourceError, match="timed out"):
        transport._resolve("example.org", time.monotonic() - 1)


def test_fail_before_connection_on_bad_header(monkeypatch):
    monkeypatch.setattr(transport, "_pace", lambda *_: None)
    monkeypatch.setattr(transport, "_connect", lambda *_: pytest.fail("Unexpected connection"))
    with pytest.raises(SourceError, match="credential"):
        transport.api_request(
            "https://example.org/", headers={"Authorization": "key\nX-Injected: value"}
        )


def test_cooldown_prevents_request(monkeypatch):
    monkeypatch.setitem(transport._next_request, "example.org", time.monotonic() + 300)
    with pytest.raises(SourceError) as exc:
        transport._pace("example.org", 1, time.monotonic() + 5)
    assert exc.value.retry_after >= 295


@pytest.mark.parametrize("status", [401, 403, 429, 500, 503])
def test_website_robots_fail_closed(monkeypatch, status):
    mocked = MagicMock(
        return_value=transport.Response("https://example.org/robots.txt", status, {}, b"")
    )
    monkeypatch.setattr(pages, "fetch", mocked)
    with pytest.raises(SourceError):
        pages.PublicSite("example.org").read("https://example.org/")
    mocked.assert_called_once()


def test_redirect_destination_policy_and_host(monkeypatch):
    called = []

    def fetch(url, **kw):
        called.append(url)
        if url.endswith("robots.txt"):
            return transport.Response(url, 200, {}, b"User-agent: *\nDisallow: /private/")
        return transport.Response(url, 302, {"location": "https://www.example.org/private/page"}, b"")

    monkeypatch.setattr(pages, "fetch", fetch)
    site = pages.PublicSite("example.org")
    with pytest.raises(SourceError, match="excluded"):
        site.read(site.url)
    assert called == [
        "https://example.org/robots.txt",
        "https://example.org/",
        "https://www.example.org/robots.txt",
    ]
    for target in ["https://unrelated.org/", "http://example.org/", "https://127.0.0.1/"]:
        with pytest.raises(SourceError):
            pages._redirect(transport.Response("https://example.org/", 302, {"location": target}, b""))


def test_explicit_robots_rules_and_delay(monkeypatch):
    def fetch(url, **kw):
        if url.endswith("robots.txt"):
            rules = b"User-agent: ReachlyBot\nDisallow: /\nAllow: /shared\nCrawl-delay: 3\nRequest-rate: 1/4\n"
            return transport.Response(url, 200, {}, rules)
        assert kw["interval"] == 4
        return transport.Response(url, 200, {"content-type": "text/html"}, b"<h1>Shared</h1>")

    monkeypatch.setattr(pages, "fetch", fetch)
    site = pages.PublicSite("example.org")
    with pytest.raises(SourceError, match="excluded"):
        site.read("https://example.org/private")
    assert site.read("https://example.org/shared").status == 200


def test_per_page_policy(monkeypatch):
    def fetch(url, **kw):
        if url.endswith("robots.txt"):
            return transport.Response(url, 404, {}, b"")
        return transport.Response(
            url, 200, {"content-type": "text/html", "x-robots-tag": "noarchive"}, b""
        )

    monkeypatch.setattr(pages, "fetch", fetch)
    site = pages.PublicSite("example.org")
    with pytest.raises(SourceError, match="restricts"):
        site.read(site.url)
    with pytest.raises(SourceError, match="restricts"):
        pages.parse_html(
            transport.Response(site.url, 200, {}, b'<meta name="robots" content="noindex,nofollow">')
        )


@pytest.mark.parametrize(
    "raw",
    [
        b"<!doctype html><title>Denied</title>",
        b"User-agent: *\nCrawl-delay: 999",
        b"User-agent: *\nRequest-rate: 1/" + b"9" * 500,
        b'{"error":"access denied"}',
        b"Disallow: /",
        b"User-agent: # missing name\nDisallow: /",
        b"Site has moved. Sign in for access.",
    ],
)
def test_malformed_or_slow_policy_blocks_crawl(monkeypatch, raw):
    site = pages.PublicSite("example.org")
    mocked = MagicMock(return_value=transport.Response("https://example.org/robots.txt", 200, {}, raw))
    monkeypatch.setattr(pages, "fetch", mocked)
    with pytest.raises(SourceError):
        site.read(site.url)
    mocked.assert_called_once()


@pytest.mark.parametrize("raw", [b"", b"# no rules\n", b"Sitemap: https://example.org/map.xml"])
def test_empty_and_sitemap_only_policies_allow_access(monkeypatch, raw):
    policy = transport.Response("https://example.org/robots.txt", 200, {}, raw)
    monkeypatch.setattr(pages, "fetch", lambda *a, **k: policy)
    assert pages._rules("example.org", 1).can_fetch("https://example.org/", "ReachlyBot")
