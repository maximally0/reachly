"""HTTPS boundaries shared by all sources, including every redirect and robots request."""

import gzip
import http.client
import io
import ipaddress
import json
import math
import os
import re
import socket
import ssl
import threading
import time
import zlib
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import parse_qsl, quote, unquote, urlsplit, urlunsplit

import certifi
import dns.exception
import dns.resolver
import idna

BOT = "ReachlyBot"
CONTACT = os.getenv("REACHLY_SOURCE_CONTACT", "https://github.com/maximally0/reachly-landing")
USER_AGENT = f"{BOT}/0.2 (+{CONTACT})"
MAX_BODY = 1_048_576
_MAX_URL = 4096
_IPV6_UNICAST = ipaddress.ip_network("2000::/3")
_SPECIAL = tuple(
    ipaddress.ip_network(cidr)
    for cidr in (
        "192.0.0.0/24",
        "192.88.99.0/24",
        "2001::/23",
        "2002::/16",
        "3fff::/20",
    )
)
_UNSAFE_LABELS = {
    "internal",
    "local",
    "localhost",
    "localdomain",
    "lan",
    "onion",
    "invalid",
    "test",
    "example",
    "home",
    "arpa",
    "corp",
    "alt",
}
# A subscription key or signed download link must not be retained as evidence.
_SECRET_PARAM = re.compile(
    r"(?:^|[-_])(?:access|api[-_]?key|auth|code|credential|key|password|secret|session|sig|signature|token)(?:$|[-_])",
    re.I,
)


class SourceError(ValueError):
    """Errors are safe to display. Never include a URL, provider response body or secret."""

    def __init__(self, message: str, *, retryable: bool = False, retry_after: int = 0):
        self.retryable = retryable
        self.retry_after = retry_after
        super().__init__(message)


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def canonical_domain(host: str) -> str:
    """Reject address literals and ambiguous host syntax before any network operation."""
    try:
        normalized = idna.encode(host, uts46=True, std3_rules=True).decode("ascii").lower()
    except (UnicodeError, ValueError):
        raise SourceError("Use a valid public domain name.") from None
    labels = normalized.split(".")
    if (
        len(labels) < 2
        or labels[-1] in _UNSAFE_LABELS
        or not re.fullmatch(r"(?:[a-z]{2,63}|xn--[a-z0-9-]{1,59})", labels[-1])
    ):
        raise SourceError("Enter a public website domain, without an IP address or local host.")
    return normalized


def safe_url(value: str, *, bare: bool = False) -> str:
    """Normalize a public HTTPS URL. DNS checks still run at connection time."""
    if (
        not isinstance(value, str)
        or not value
        or len(value) > _MAX_URL
        or re.search(r"[\s\\\x00-\x1f\x7f\ud800-\udfff]", value)
    ):
        raise SourceError("Enter an HTTPS address without spaces or control characters.")
    if bare and "://" not in value:
        value = f"https://{value}"
    try:
        parts = urlsplit(value)
        host = parts.hostname or ""
        port = parts.port
    except ValueError:
        raise SourceError("Enter a valid HTTPS address.") from None
    if (
        parts.scheme != "https"
        or "@" in parts.netloc
        or not host
        or port not in {443, None}
        or parts.netloc.endswith(":")
    ):
        raise SourceError(
            "Only public HTTPS sites on port 443 without embedded credentials are supported."
        )
    ascii_host = canonical_domain(host)
    if any(_SECRET_PARAM.search(k) for k, _ in parse_qsl(parts.query, keep_blank_values=True)):
        raise SourceError("Private and signed URLs are not supported. Use a public page.")
    path = parts.path or "/"
    decoded = unquote(path)
    if (
        re.search(r"[\x00-\x1f\\\x7f]", decoded)
        or set(decoded.split("/")) & {".", ".."}
        or decoded.startswith("//")
        or re.search(r"%(?:25)*(?:2f|5c)", path, re.I)
        or re.search(r"%(?:25)*2e", decoded, re.I)
    ):
        raise SourceError("Enter a direct website address without ambiguous path components.")
    path = quote(path, safe="/;:@,=+%()~!$&'*")
    query = quote(parts.query, safe="/?:@=&+%,;()~!$'*")
    return urlunsplit(("https", ascii_host, path, query, ""))


def endpoint_url(base: str, suffix: str) -> str:
    if not base:
        raise SourceError("Configure a public HTTPS service endpoint in Settings.")
    if "?" in base or "#" in base:
        raise SourceError("Use the service base URL without query parameters or fragments.")
    root = safe_url(base).rstrip("/")
    return root if root.endswith(suffix) else root + suffix


def public_ip(value: str) -> bool:
    address = ipaddress.ip_address(value)
    if not address.is_global or address.is_multicast or address.is_reserved or address.is_loopback:
        return False
    if any(address in block for block in _SPECIAL):
        return False
    if isinstance(address, ipaddress.IPv6Address):
        return (
            address in _IPV6_UNICAST
            and address.sixtofour is None
            and address.teredo is None
            and address.scope_id is None
        )
    # A virtual platform endpoint inside Azure networks, despite its global classification.
    return value != "168.63.129.16"


def _remaining(deadline: float) -> float:
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise SourceError("Source timed out. Try again later.", retryable=True)
    return seconds


def _resolve(host: str, deadline: float) -> list[str]:
    addresses: list[str] = []
    for record_type in ("A", "AAAA"):
        try:
            records = dns.resolver.resolve(
                host, record_type, search=False, lifetime=min(_remaining(deadline), 3)
            )
            addresses.extend(record.address for record in records)
        except dns.resolver.NoAnswer:
            continue
        except dns.resolver.NXDOMAIN:
            raise SourceError("No such website. Check the domain name.") from None
        except (dns.exception.DNSException, OSError):
            # No connections are attempted for address families that failed resolution.
            continue
    if not addresses:
        raise SourceError("Could not resolve this website. Check DNS and retry.", retryable=True)
    if not all(public_ip(ip) for ip in addresses):
        raise SourceError("This source resolves to a non-public network and cannot be accessed.")
    return addresses


def _connect(host: str, deadline: float) -> ssl.SSLSocket:
    """Connect directly to an approved numeric peer. Keep the hostname for SNI and verification."""
    addresses = _resolve(host, deadline)
    context = ssl.create_default_context(cafile=certifi.where())
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    for ip in addresses[:4]:
        try:
            tcp = socket.socket(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM)
        except OSError:
            continue
        try:
            tcp.settimeout(min(_remaining(deadline), 4.0))
            tcp.connect((ip, 443))
            tcp.settimeout(min(_remaining(deadline), 5.0))
            return context.wrap_socket(tcp, server_hostname=host)
        except ssl.SSLCertVerificationError:
            raise SourceError("The source did not present a trusted HTTPS certificate.") from None
        except OSError:
            continue
        finally:
            tcp.close()  # wrap_socket transfers ownership on success.
    raise SourceError("Unable to connect to the public HTTPS source.", retryable=True)


@dataclass(frozen=True)
class Response:
    url: str
    status: int
    headers: dict[str, str]
    body: bytes

    @property
    def mime(self) -> str:
        return self.headers.get("content-type", "").partition(";")[0].strip().lower()

    @property
    def text(self) -> str:
        charset = re.search(r"charset=[\"']?([\w-]+)", self.headers.get("content-type", ""), re.I)
        encoding = charset.group(1).lower() if charset else ""
        if encoding not in {"iso-8859-1", "windows-1252", "latin-1", "utf-8"}:
            encoding = "utf-8-sig"
        return self.body.decode(encoding, errors="replace")

    def check(self) -> None:
        if self.status in {200, 204}:
            return
        detail = {
            401: "Check your provider credentials.",
            402: "Check the provider's credit balance.",
            403: "This resource is restricted. Check access permissions.",
            404: "Check the URL or service endpoint.",
            429: "Rate limit reached. Wait before trying again.",
        }.get(self.status, "Check the service and try again.")
        retryable = self.status in {408, 425, 429} or 500 <= self.status < 600
        raise SourceError(
            f"Source returned HTTP {self.status}. {detail}",
            retryable=retryable,
            retry_after=_retry_after(self.headers.get("retry-after", ""))
            or (60 if self.status == 429 else 0),
        )


def _retry_after(value: str) -> int:
    if value.isascii() and value.isdecimal() and len(value) < 12:
        return int(value)
    try:
        return max(0, math.ceil(parsedate_to_datetime(value).timestamp() - time.time()))
    except (TypeError, OverflowError, ValueError, OSError):
        return 0


# Respect source cooldowns even if the operator clicks retry. Workers on different
# machines should also enforce their own shared provider quotas.
_lock = threading.Lock()
_next_request: dict[str, float] = {}
_last_request: dict[str, float] = {}


def _pace(host: str, interval: float, deadline: float) -> None:
    while True:
        with _lock:
            current = time.monotonic()
            wait = (
                max(_next_request.get(host, 0), _last_request.get(host, -interval) + interval) - current
            )
            if wait <= 0:
                if len(_next_request) > 512:
                    for old in [k for k, v in _next_request.items() if v + 15 <= current]:
                        del _next_request[old]
                        _last_request.pop(old, None)
                _last_request[host] = current
                _next_request[host] = current + interval
                return
        if wait > _remaining(deadline):
            raise SourceError(
                "Source is cooling down. Retry later.", retryable=True, retry_after=math.ceil(wait)
            )
        time.sleep(wait)


def _body(response: http.client.HTTPResponse, limit: int) -> bytes:
    """Bound both wire size and expanded size, including servers ignoring Accept-Encoding."""
    length = response.getheader("Content-Length")
    if length and (not re.fullmatch(r"\d{1,12}", length) or int(length) > limit):
        raise SourceError("Source exceeds the download limit or declares an invalid size.")
    raw = response.read(limit + 1)
    if len(raw) > limit:
        raise SourceError("Source exceeds the download limit. Choose a smaller page.")
    if length and len(raw) != int(length):
        raise SourceError("The server returned an incomplete document.", retryable=True)
    encoding = (response.getheader("Content-Encoding") or "identity").lower().strip()
    if encoding == "identity":
        return raw
    if encoding != "gzip":
        raise SourceError(
            "Unsupported response encoding. Please use a standard HTML, XML or JSON source."
        )
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as gz:
        content = gz.read(limit + 1)
    if len(content) > limit:
        raise SourceError("Expanded source exceeds the download limit.")
    return content


def _expire(tls: ssl.SSLSocket) -> None:
    try:
        tls.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


def fetch(
    url: str,
    *,
    deadline: float,
    headers: Mapping[str, str] | None = None,
    payload: dict[str, Any] | None = None,
    limit: int = MAX_BODY,
    interval: float = 0.5,
) -> Response:
    """Fetch one hop only. No proxies, cookies, automatic redirects or ambient credentials."""
    url = safe_url(url)
    parts = urlsplit(url)
    host = parts.netloc
    _pace(host, interval, deadline)
    path = urlunsplit(("", "", parts.path, parts.query, ""))
    request_headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "gzip", **(headers or {})}
    if any(not v.isascii() or re.search(r"[\x00-\x1f\x7f]", v) for v in request_headers.values()):
        raise SourceError("Check the source credential or contact setting for invalid characters.")
    request_body = None
    if payload is not None:
        request_headers["Content-Type"] = "application/json"
        request_body = json.dumps(payload).encode()
    with _connect(host, deadline) as tls:
        connection = http.client.HTTPSConnection(host, timeout=_remaining(deadline))
        connection.auto_open = False  # Never reopen a connection using ambient name resolution.
        connection.sock = tls
        # A socket timeout alone doesn't stop a response delivered one byte at a time.
        timer = threading.Timer(_remaining(deadline), _expire, args=(tls,))
        timer.daemon = True
        timer.start()
        try:
            tls.settimeout(_remaining(deadline))
            connection.request("POST" if request_body else "GET", path, request_body, request_headers)
            with connection.getresponse() as response:
                headers_out = {k.lower(): v for k, v in response.getheaders()}
                headers_out["x-robots-tag"] = response.getheader("X-Robots-Tag") or ""
                retry_after = _retry_after(headers_out.get("retry-after", ""))
                if response.status == 429 and not retry_after:
                    retry_after = 60
                if retry_after:
                    with _lock:
                        _next_request[host] = max(
                            _next_request.get(host, 0), time.monotonic() + retry_after
                        )
                data = _body(response, limit) if response.status == 200 else b""
                if response.status == 206:
                    raise SourceError("Partial responses are not accepted.")
                _remaining(deadline)
                return Response(url, response.status, headers_out, data)
        except (http.client.HTTPException, OSError, zlib.error, EOFError):
            raise SourceError(
                "The HTTPS source returned an incomplete response.", retryable=True
            ) from None
        finally:
            timer.cancel()
            connection.close()


def api_request(
    url: str,
    *,
    headers: Mapping[str, str] | None = None,
    payload: dict[str, Any] | None = None,
    deadline: float | None = None,
    limit: int = MAX_BODY,
) -> tuple[dict[str, Any], dict[str, str]]:
    """Credentialed requests never follow redirects, including same-host redirects."""
    response = fetch(
        url,
        deadline=deadline if deadline is not None else time.monotonic() + 25,
        headers={"Accept": "application/json", **(headers or {})},
        payload=payload,
        limit=limit,
        interval=1.0,
    )
    response.check()
    try:
        data = json.loads(response.body)
    except (ValueError, RecursionError):
        raise SourceError("The provider did not return valid JSON.") from None
    if not isinstance(data, dict):
        raise SourceError("Unexpected response from the provider.")
    return data, response.headers
