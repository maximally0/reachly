"""Delegated mail OAuth. The server owns session state, callbacks and token storage."""

from __future__ import annotations

import base64
import hashlib
import re
import secrets
from collections.abc import Callable
from urllib.parse import urlencode, urlsplit

from ._net import Config, Data, ProviderError, hostname, post, required

type RefreshHandler = Callable[[str], None] | None

_GOOGLE_SCOPE = "https://mail.google.com/"
_MICROSOFT_SCOPE = (
    "offline_access https://outlook.office.com/IMAP.AccessAsUser.All "
    "https://outlook.office.com/SMTP.Send"
)


def _service(config: Config) -> tuple[str, str, str, str]:
    provider = required(config, "provider").lower()
    if provider == "google":
        return (
            "https://accounts.google.com/o/oauth2/v2/auth",
            "oauth2.googleapis.com",
            "/token",
            _GOOGLE_SCOPE,
        )
    if provider == "microsoft":
        tenant = config.get("tenant") or "organizations"
        if (
            not isinstance(tenant, str)
            or not re.fullmatch(
                r"(?:organizations|common|[a-fA-F0-9-]{36}|[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+)", tenant
            )
            or len(tenant) > 255
        ):
            raise ProviderError("Use a Microsoft tenant ID or a verified tenant domain.")
        host = "login.microsoftonline.com"
        base = f"/{tenant}/oauth2/v2.0"
        return f"https://{host}{base}/authorize", host, base + "/token", _MICROSOFT_SCOPE
    raise ProviderError("OAuth requires a Google Workspace or Microsoft 365 account.")


def _callback(uri: str) -> str:
    try:
        if not uri.isascii() or not re.fullmatch(r"[^\x00-\x20\x7f\\?#]+", uri):
            raise ValueError
        target = urlsplit(uri)
        if not target.hostname or target.username is not None or target.port == 0:
            raise ValueError
        if target.hostname in ("localhost", "127.0.0.1", "::1"):
            if target.scheme not in ("http", "https"):
                raise ValueError
        elif target.scheme != "https" or not hostname(target.hostname):
            raise ValueError
    except (AttributeError, ValueError, ProviderError):
        raise ProviderError("Use a registered HTTPS or loopback OAuth callback URL.") from None
    return uri


def oauth_start(config: Config, redirect_uri: str) -> dict[str, str]:
    """Keep state and verifier server-side. Return only url to the browser."""
    endpoint, _, _, scope = _service(config)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    state = secrets.token_urlsafe(32)
    query = {
        "client_id": required(config, "client_id", maxlen=1024),
        "redirect_uri": _callback(redirect_uri),
        "response_type": "code",
        "scope": scope,
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    if scope == _GOOGLE_SCOPE:
        query.update(access_type="offline", prompt="consent")
    return {"url": endpoint + "?" + urlencode(query), "state": state, "verifier": verifier}


def _token(config: Config, fields: Data) -> Data:
    _, host, path, _ = _service(config)
    fields["client_id"] = required(config, "client_id", maxlen=1024)
    if config.get("client_secret"):
        fields["client_secret"] = required(config, "client_secret")
    return post(host, path, fields, form=True)


def oauth_exchange(config: Config, redirect_uri: str, code: str, verifier: str) -> dict[str, str]:
    """Exchange a single-use code *after* the caller verifies and consumes OAuth state."""
    if not isinstance(verifier, str) or not re.fullmatch(r"[A-Za-z0-9._~-]{43,128}", verifier):
        raise ProviderError("Restart account authorization to obtain a new PKCE verifier.")
    result = _token(
        config,
        {
            "grant_type": "authorization_code",
            "code": required({"code": code}, "code"),
            "code_verifier": verifier,
            "redirect_uri": _callback(redirect_uri),
        },
    )
    if not result.get("refresh_token"):
        raise ProviderError(
            "No refresh token returned. Reconnect with offline access and confirm consent."
        )
    return {"refresh_token": required(result, "refresh_token", maxlen=16384)}


def access_token(config: Config, on_refresh: RefreshHandler) -> str:
    """Refresh once per operation, persisting rotated credentials before any mail action."""
    old = required(config, "refresh_token", maxlen=16384)
    result = _token(config, {"grant_type": "refresh_token", "refresh_token": old})
    new = result.get("refresh_token")
    if new and new != old:
        if not on_refresh:
            raise ProviderError("A token was rotated. Enable encrypted token persistence and reconnect.")
        try:
            on_refresh(required(result, "refresh_token", maxlen=16384))
        except Exception:
            raise ProviderError("Could not save the rotated token. Reconnect the account.") from None
    token = required(result, "access_token", maxlen=32768)
    if (
        not token.isascii()
        or " " in token
        or str(result.get("token_type", "Bearer")).lower() != "bearer"
    ):
        raise ProviderError("The authorization service returned an unsupported token.")
    return token
