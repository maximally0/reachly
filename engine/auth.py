"""Authentication, same-origin boundary, rate buckets and opaque credentials."""

from __future__ import annotations

import hmac
import os
import secrets
from contextlib import contextmanager
from urllib.parse import urlsplit

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .assets import STATIC_CSP
from .preferences import POLICY as PREFERENCES_CSP
from .store import Problem, Space, digest, dump, now, public_origin, remote, require, transaction, uid

router = APIRouter(prefix="/api")
hasher = PasswordHasher()
SESSION_TTL = 12 * 3600
MAX_BODY = 3 * 1024 * 1024


def cookie():
    return "__Host-reachly" if remote() else "reachly_" + str(urlsplit(public_origin()).port)


def validate_origin():
    origin = urlsplit(public_origin())
    require(
        origin.hostname
        and not origin.username
        and not origin.path
        and not origin.query
        and not origin.fragment,
        "Set REACHLY_ORIGIN to just the scheme, hostname and optional port.",
    )
    if remote():
        require(
            len(os.getenv("REACHLY_SETUP_CODE", "")) >= 16,
            "Choose a REACHLY_SETUP_CODE of at least 16 characters before exposing the service.",
        )
    else:
        require(
            origin.scheme == "http" and origin.hostname in ("localhost", "127.0.0.1", "::1"),
            "Use a local origin or HTTPS for remote deployment.",
        )


def throttle(bucket, maximum, period=60):
    with transaction() as con:
        stamp = now()
        row = con.one(
            """INSERT INTO guard VALUES (?,1,?) ON CONFLICT(bucket) DO UPDATE SET
                         hits=CASE WHEN guard.expires<=? THEN 1 ELSE guard.hits+1 END,
                         expires=CASE WHEN guard.expires<=? THEN excluded.expires ELSE guard.expires END
                         RETURNING hits""",
            (digest(bucket), stamp + period, stamp, stamp),
        )
    require(row["hits"] <= maximum, "Too many requests. Wait a moment and try again.", 429)


def check_request(request: Request) -> JSONResponse | None:
    path = request.url.path
    origin = public_origin()
    api = path.startswith(("/api/", "/unsubscribe/"))
    host = request.headers.get("host", "").lower()
    if host != urlsplit(origin).netloc.lower():
        return JSONResponse({"detail": "Use the configured Reachly address."}, 421)
    if api:
        if request.method not in ("HEAD", "GET"):
            if not path.startswith("/unsubscribe/"):
                allowed = {origin}
                if os.getenv("REACHLY_DEV") == "1" and not remote():
                    allowed.add("http://127.0.0.1:3777")
                if (
                    request.headers.get("origin", origin) not in allowed
                    or request.headers.get("x-reachly") != "1"
                ):
                    return JSONResponse({"detail": "Reload Reachly and try again."}, 403)
                if request.headers.get("sec-fetch-site") == "cross-site":
                    return JSONResponse({"detail": "Cross-site request rejected."}, 403)
            length = request.headers.get(
                "content-length",
                "0" if request.method == "DELETE" and "transfer-encoding" not in request.headers else "",
            )
            if not length.isdecimal() or len(length) > 10 or int(length) > MAX_BODY:
                return JSONResponse({"detail": "Use a request under 3 MB with a known length."}, 413)
    return None


def protect_response(path: str, headers: MutableHeaders) -> None:
    headers.update(
        {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            "Content-Security-Policy": STATIC_CSP,
        }
    )
    if path.startswith(("/api/", "/unsubscribe/")):
        headers["Cache-Control"] = "no-store"
        headers["Content-Security-Policy"] = (
            "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
    if path.startswith("/unsubscribe/"):
        headers["Content-Security-Policy"] = PREFERENCES_CSP
    if remote():
        headers["Strict-Transport-Security"] = "max-age=31536000"


class Boundary:
    """Apply policy to the response headers without taking over the response stream.

    A FileResponse can finish before sending headers when a browser navigates away.
    Forward the ASGI event stream directly so disconnects, cookies and real exceptions
    keep their original semantics.
    """

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def secured(message: Message):
            if message["type"] == "http.response.start":
                protect_response(scope["path"], MutableHeaders(scope=message))
            await send(message)

        rejected = check_request(Request(scope))
        if rejected is not None:
            return await rejected(scope, receive, secured)
        await self.app(scope, receive, secured)


class Input(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, str_max_length=10000, allow_inf_nan=False
    )


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,45}$")
    password: str = Field(min_length=12, max_length=256)


class Registration(Login):
    name: str = Field(min_length=1, max_length=80)
    setup_code: str = Field(default="", max_length=256)
    icp: str = Field(default="", max_length=1000)


def token_for(request):
    auth = request.headers.get("authorization", "")
    if auth:
        require(auth.startswith("Bearer "), "Use a bearer key.", 401)
        return auth[7:], True
    return request.cookies.get(cookie(), ""), False


def authenticate(con, request, permission="owner"):
    token, bearer = token_for(request)
    row = con.one("SELECT * FROM access_keys WHERE digest=? AND expires>?", (digest(token), now()))
    require(row and ((row["scope"] == "owner") != bearer), "Sign in to continue.", 401)
    require(
        row["scope"] == "owner" or permission == "read" or row["scope"] == permission,
        "Your key does not allow this action.",
        403,
    )
    return row


@contextmanager
def authorized(request, permission="owner", write=True):
    token, _ = token_for(request)
    require(bool(token), "Sign in to continue.", 401)
    throttle("session-" + token, 240)
    with transaction(write) as con:
        auth = authenticate(con, request, permission)
        expected = request.headers.get("x-reachly-workspace")
        if expected:
            require(
                expected == auth["wid"], "Workspace changed in another tab. Reload to continue.", 409
            )
        space = Space(con, auth["wid"])
        space.actor = auth["scope"]
        yield space


def client(request):
    return request.client.host if request.client else "local"


def issue(con, wid, scope="owner", label="", ttl=SESSION_TTL):
    token = "rl_" + secrets.token_urlsafe(36)
    con.execute(
        "INSERT INTO access_keys VALUES (?,?,?,?,?,?)",
        (digest(token), wid, scope, label, now() + ttl, now()),
    )
    return token


def session(con, wid, response):
    response.set_cookie(
        cookie(), issue(con, wid), httponly=True, samesite="lax", secure=remote(), max_age=SESSION_TTL
    )
    return {"id": wid}


def create(con, slug, name, hashed="", icp=""):
    wid = uid()
    con.execute(
        "INSERT INTO workspaces VALUES (?,?,?,?,?,?)",
        (
            wid,
            slug,
            hashed,
            int(not hashed),
            dump(
                {
                    "name": name,
                    "icp": icp,
                    "address": "",
                    "sender": "",
                    "offer": "",
                    "timezone": "UTC",
                    "threshold": 80,
                    "waterfall": ["website"],
                    "model": "template",
                    "search": "wikidata",
                    "prompt": "Write one brief, specific introduction and end with one question.",
                    "daily_limit": 20,
                }
            ),
            now(),
        ),
    )
    return Space(con, wid)


@router.get("/session")
def info(request: Request):
    data = {
        "remote": remote(),
        "setup_required": bool(os.getenv("REACHLY_SETUP_CODE")),
        "authenticated": False,
        "demo_enabled": os.getenv("REACHLY_DISABLE_DEMO") != "1",
        "desktop": bool(os.getenv("REACHLY_DESKTOP")),
    }
    if request.cookies.get(cookie()):
        with transaction(False) as db:
            try:
                row = authenticate(db, request)
                data.update(authenticated=True, id=row["wid"])
            except Problem:
                pass
    return data


@router.post("/demo")
def demo(request: Request, response: Response):
    from .demo import seed

    require(os.getenv("REACHLY_DISABLE_DEMO") != "1", "Demo is disabled on this server.", 403)
    throttle("demo-" + client(request), 20)
    with transaction() as con:
        space = create(con, "sample-" + uid(), "Meridian")
        seed(space)
        return session(con, space.id, response)


@router.post("/register")
def register(body: Registration, request: Request, response: Response):
    throttle("register-" + client(request), 10)
    expected = os.getenv("REACHLY_SETUP_CODE", "")
    require(
        not expected or hmac.compare_digest(expected.encode(), body.setup_code.encode()),
        "Check your setup code.",
        403,
    )
    require(body.name.strip() and body.password.strip(), "Choose a workspace name and passphrase.")
    require(
        not body.slug.startswith("sample-"), "Choose a workspace ID that does not start with sample-."
    )
    hashed = hasher.hash(body.password)
    with transaction() as con:
        require(
            not con.one("SELECT id FROM workspaces WHERE slug=?", (body.slug,)),
            "Choose another workspace ID.",
            409,
        )
        space = create(con, body.slug, body.name.strip(), hashed, body.icp.strip())
        space.audit("Workspace created")
        return session(con, space.id, response)


def valid_password(password, hashed):
    if not hashed:
        hasher.hash(password)
        return False
    try:
        return hasher.verify(hashed, password)
    except VerifyMismatchError:
        return False


@router.post("/login")
def login(body: Login, request: Request, response: Response):
    throttle("login-" + client(request), 20)
    throttle("login-id-" + body.slug, 10)
    with transaction(False) as con:
        row = con.one("SELECT id,password FROM workspaces WHERE slug=? AND demo=0", (body.slug,))
    require(
        valid_password(body.password, row and row["password"]),
        "Check your workspace ID and passphrase.",
        401,
    )
    with transaction() as con:
        require(
            con.one("SELECT id FROM workspaces WHERE id=? AND password=?", (row["id"], row["password"])),
            "Sign in again.",
            401,
        )
        Space(con, row["id"]).audit("Signed in")
        return session(con, row["id"], response)


@router.post("/logout")
def logout(request: Request, response: Response):
    with authorized(request) as s:
        if s.demo:
            s.db.execute("DELETE FROM workspaces WHERE id=?", (s.id,))
        else:
            s.db.execute("DELETE FROM access_keys WHERE digest=?", (digest(token_for(request)[0]),))
    response.delete_cookie(cookie(), secure=remote(), httponly=True, samesite="lax")
    return {"ok": True}


class ChangePassword(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current: str = Field(max_length=256)
    new: str = Field(min_length=12, max_length=256)
    revoke_keys: bool = False


@router.post("/passphrase")
def change_password(body: ChangePassword, request: Request, response: Response):
    throttle("passphrase-" + client(request), 6)
    with authorized(request, "owner", False) as s:
        require(not s.demo, "Create a private workspace to set a passphrase.", 403)
        wid = s.id
        old = s.db.one("SELECT password FROM workspaces WHERE id=?", (wid,))["password"]
    require(valid_password(body.current, old), "Check your current passphrase.", 403)
    require(body.new.strip() and body.current != body.new, "Choose a new, different passphrase.")
    updated = hasher.hash(body.new)
    with authorized(request) as s:
        require(
            s.id == wid and s.db.one("SELECT id FROM workspaces WHERE id=? AND password=?", (wid, old)),
            "Sign in again.",
            401,
        )
        s.db.execute("UPDATE workspaces SET password=? WHERE id=?", (updated, wid))
        s.db.execute("DELETE FROM oauth WHERE wid=?", (wid,))
        s.db.execute(
            "DELETE FROM access_keys WHERE wid=? AND (scope='owner' OR ?=1)",
            (wid, int(body.revoke_keys)),
        )
        s.audit(
            "Passphrase changed", "Revoked all sessions" + (" and API keys" if body.revoke_keys else "")
        )
        return session(s.db, wid, response)


class Delete(BaseModel):
    password: str = Field(max_length=256)
    confirm: str


@router.post("/delete")
def delete(body: Delete, request: Request, response: Response):
    throttle("delete-" + client(request), 6)
    with authorized(request) as s:
        require(not s.demo and body.confirm == s.slug, "Type your workspace ID to confirm deletion.")
        require(
            valid_password(
                body.password,
                s.db.one("SELECT password FROM workspaces WHERE id=?", (s.id,))["password"],
            ),
            "Check your passphrase.",
            403,
        )
        require(
            not s.db.one("SELECT id FROM jobs WHERE wid=? AND status IN ('running','sending')", (s.id,)),
            "Wait for the current operation to finish.",
        )
        s.db.execute("DELETE FROM workspaces WHERE id=?", (s.id,))
    response.delete_cookie(cookie(), secure=remote(), httponly=True, samesite="lax")
    return {"ok": True}


class Key(Input):
    label: str = Field(min_length=1, max_length=60)
    scope: str = Field(pattern="^(read|prepare)$")


@router.post("/keys")
def create_key(body: Key, request: Request):
    with authorized(request) as s:
        s.audit("API key created", body.label)
        return {
            "token": issue(s.db, s.id, body.scope, body.label, SESSION_TTL if s.demo else 90 * 86400)
        }


@router.delete("/keys/{identifier}")
def revoke(identifier: str, request: Request):
    with authorized(request) as s:
        s.db.execute(
            "DELETE FROM access_keys WHERE wid=? AND digest=? AND scope<>'owner'", (s.id, identifier)
        )
        s.audit("API key revoked")
        return {"ok": True}
