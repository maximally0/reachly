"""Network and error boundary for owner-configured providers.

Connections are pinned to the address we validated. TLS still checks the original
hostname. There are no HTTP redirects, proxy settings or user-defined AI hosts.
"""

from __future__ import annotations

import http.client
import ipaddress
import json
import re
import socket
import ssl
import time
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlencode

import idna

type Config = Mapping[str, Any]
type Data = dict[str, Any]


class ProviderError(RuntimeError):
    """Safe-to-display error. Never automatically retry an uncertain send."""

    def __init__(self, message: str, *, retryable: bool = False, uncertain: bool = False):
        super().__init__(message)
        self.uncertain = uncertain
        self.retryable = retryable and not uncertain


def required(config: Config, key: str, *, maxlen: int = 8192) -> str:
    value = config.get(key)
    if not isinstance(value, str) or not value.strip() or not value.isprintable() or len(value) > maxlen:
        raise ProviderError(f"Check the {key.replace('_', ' ')} field.")
    return value


def hostname(value: str) -> str:
    """Accept hostnames only. Reject ambiguous numeric, literal and scoped IP forms."""
    try:
        host = idna.encode(value, uts46=True, std3_rules=True).decode("ascii").lower()
    except (AttributeError, UnicodeError, TypeError):
        raise ProviderError("Enter a valid public hostname.") from None
    labels = host.split(".")
    if (
        len(host) > 253
        or len(labels) < 2
        or not labels[-1][0:1].isalpha()
        or labels[-1] in ("localhost", "internal", "local", "onion")
        or host.endswith(".home.arpa")
        or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part) for part in labels)
    ):
        raise ProviderError("Use a public DNS hostname without a URL, port or IP address.")
    return host


_TRANSLATION = (
    ipaddress.ip_network("64:ff9b::/96"),
    ipaddress.ip_network("64:ff9b:1::/48"),
    ipaddress.ip_network("2001::/32"),
    ipaddress.ip_network("2002::/16"),
)


def _public(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    if not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_link_local or ip.is_loopback:
        return False
    if isinstance(ip, ipaddress.IPv6Address):
        return (
            not ip.ipv4_mapped and not ip.scope_id and all(ip not in subnet for subnet in _TRANSLATION)
        )
    # Azure's platform virtual address is routable inside an instance only.
    return str(ip) != "168.63.129.16"


def connect(host: str, port: int, timeout: float) -> socket.socket:
    """Resolve once, reject mixed answers, connect directly to a vetted sockaddr."""
    host = hostname(host)
    end = time.monotonic() + timeout
    try:
        addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        raise ProviderError("Could not resolve the provider hostname.", retryable=True) from None
    if not addresses or any(
        family not in (socket.AF_INET, socket.AF_INET6)
        or not _public(target[0])
        or target[1] != port
        or (family == socket.AF_INET6 and target[3] != 0)
        for family, _, _, _, target in addresses
    ):
        raise ProviderError("This host does not resolve exclusively to public addresses.")
    for family, kind, proto, _, target in addresses[:6]:
        remaining = end - time.monotonic()
        if remaining <= 0:
            break
        try:
            sock = socket.socket(family, kind, proto)
            try:
                sock.settimeout(min(remaining, 5.0))
                sock.connect(target)
                sock.settimeout(timeout)
                return sock
            except OSError:
                sock.close()
        except OSError:
            continue
    raise ProviderError("Could not connect to the provider.", retryable=True)


def tls() -> ssl.SSLContext:
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


class _HTTPS(http.client.HTTPSConnection):
    def connect(self) -> None:
        raw = connect(self.host, self.port, min(self.timeout, 15))
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
            self.sock.settimeout(self.timeout)
        except BaseException:
            raw.close()
            raise


_HTTP_HOSTS = {
    "api.openai.com",
    "api.anthropic.com",
    "api.groq.com",
    "generativelanguage.googleapis.com",
    "oauth2.googleapis.com",
    "login.microsoftonline.com",
}
_MAX_JSON = 2 * 1024 * 1024


def post(
    host: str,
    path: str,
    payload: Data,
    *,
    headers: dict[str, str] | None = None,
    form: bool = False,
) -> Data:
    """POST to a fixed endpoint. Error text from the provider is never forwarded."""
    if host == "127.0.0.1" and path in ("/api/show", "/api/chat") and not headers and not form:
        conn = http.client.HTTPConnection(host, 11434, timeout=90)
    elif host in _HTTP_HOSTS:
        conn = _HTTPS(host, 443, timeout=15 if form else 60, context=tls())
    else:
        raise ProviderError("Unsupported provider endpoint.")
    content_type = "application/x-www-form-urlencoded" if form else "application/json"
    try:
        body = urlencode(payload) if form else json.dumps(payload, allow_nan=False)
        conn.request(
            "POST",
            path,
            body.encode("utf-8"),
            {
                "Content-Type": content_type,
                "Accept": "application/json",
                "User-Agent": "Reachly",
                **(headers or {}),
            },
        )
        with conn.getresponse() as response:
            code = response.status
            if code != 200:
                transient = code in (408, 429) or 500 <= code < 600
                if code == 429:
                    hint = "Rate limit reached. Wait before trying again."
                elif code in (401, 403) or form and code == 400:
                    hint = "Check credentials and permissions or reconnect the account."
                elif transient:
                    hint = "The provider is temporarily unavailable."
                elif code == 404 and host == "127.0.0.1":
                    hint = "Check that the selected Ollama model is installed."
                else:
                    hint = "Check your model name and structured output support."
                raise ProviderError(f"Provider HTTP {code}. {hint}", retryable=transient)
            raw = response.read(_MAX_JSON + 1)
        if len(raw) > _MAX_JSON:
            raise ProviderError("The provider response exceeded the size limit.")
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise ProviderError("The provider returned an unexpected JSON structure.")
        return result
    except ssl.SSLError:
        raise ProviderError("Provider TLS validation failed. Check the host and certificate.") from None
    except (OSError, http.client.HTTPException):
        hint = (
            "Start Ollama on the worker host and check the installed model."
            if host == "127.0.0.1"
            else "Check the worker's internet connection."
        )
        raise ProviderError(f"Provider connection failed. {hint}", retryable=True) from None
    except (ValueError, RecursionError):
        raise ProviderError("Provider request or response was malformed.") from None
    finally:
        conn.close()
