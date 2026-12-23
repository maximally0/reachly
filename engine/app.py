"""HTTP application. Static assets and authenticated endpoints share an origin."""

from __future__ import annotations

import json
import os
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware

from . import __version__, auth, campaigns, crm, flows, providers, settings, worker
from .assets import ROOT as ASSETS
from .store import Problem, initialize, now, public_job, require, transaction

PUBLIC_TABLES = (
    "lead",
    "draft",
    "revision",
    "campaign",
    "message",
    "thread",
    "verification",
    "signal",
    "enrichment",
    "usage",
    "watch",
    "flow",
    "run",
    "log",
    "suppression",
)
LIMITS = {"log": 250, "run": 50, "search": 8, "audit": 80}


def state(s, export=False):
    owner = s.actor == "owner"
    data = {kind: s.all(kind, None if export else LIMITS.get(kind)) for kind in PUBLIC_TABLES}
    data["account"] = [
        {k: v for k, v in acc.items() if k not in ("cursor", "version")} for acc in s.all("account")
    ]
    data["search"] = s.all("search", None if export else 8)
    data["workspace"] = {
        "id": s.id,
        "demo": s.demo,
        "slug": s.slug,
        "created": s.created,
        "settings": s.settings,
        "scope": s.actor,
    }
    data["jobs"] = s.jobs()
    if owner:
        if not export:
            # Queue deadlines and snapshot polling must use the worker's clock,
            # even when a laptop is ahead of or behind the server.
            data["server_time"] = now()
        data["audit"] = s.all("audit", None if export else 80)
        data["upcoming"] = []
        # Export the dispatch schedule without exposing private queue payloads or signatures.
        deliveries = s.db.rows(
            "SELECT id,due,status,payload FROM jobs WHERE wid=? AND action='send' AND status IN ('queued','running','sending') ORDER BY due,id",
            (s.id,),
        )
        for row in deliveries:
            payload = json.loads(row.pop("payload"))
            data["upcoming"].append(
                {**row, **{k: payload.get(k) for k in ("lead_id", "campaign_id", "step")}}
            )
        data["providers"] = []
        for name in settings.AVAILABLE:
            config = s.config(name)
            if config:
                data["providers"].append(
                    {
                        k: v
                        for k, v in config.items()
                        if k
                        in (
                            "provider",
                            "model",
                            "input_per_million",
                            "output_per_million",
                            "credit_cost",
                            "endpoint",
                        )
                    }
                )
        if not export:
            data["keys"] = s.db.rows(
                "SELECT digest AS id,label,scope,expires FROM access_keys WHERE wid=? AND scope<>'owner' AND expires>?",
                (s.id, now()),
            )
    return data


@asynccontextmanager
async def lifespan(app):
    auth.validate_origin()
    initialize()
    stop = threading.Event()
    thread = None
    if os.getenv("REACHLY_WORKER", "embedded") == "embedded":
        thread = threading.Thread(target=worker.loop, args=(stop,), daemon=True)
        thread.start()
    yield
    stop.set()
    if thread:
        thread.join(4)


def build():
    api = FastAPI(
        title="Reachly",
        version=__version__,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    api.add_middleware(auth.Boundary)

    @api.exception_handler(Problem)
    async def problem(request, exc):
        return JSONResponse({"detail": exc.message}, exc.status)

    @api.exception_handler(providers.ProviderError)
    async def bad_provider(request, exc):
        return JSONResponse({"detail": str(exc)}, 400)

    @api.exception_handler(RequestValidationError)
    async def validation(request, exc):
        issue = exc.errors()[0]
        label = " · ".join(str(k) for k in issue["loc"] if k != "body")
        reason = issue["msg"] if issue.get("type") != "extra_forbidden" else "Unknown field"
        return JSONResponse(
            {"detail": (label + " — " if label else "") + reason.removeprefix("Value error, ")}, 422
        )

    @api.get("/api/health")
    def health():
        with transaction(False) as db:
            ready = bool(
                db.one("SELECT hits FROM guard WHERE bucket='heartbeat' AND expires>?", (now(),))
            )
            return {"version": __version__, "status": "ok", "worker": ready}

    @api.get("/api/scope")
    def scope(request: Request):
        with auth.authorized(request, "read", False) as s:
            return {"scope": s.actor, "demo": s.demo, "id": s.id}

    @api.get("/api/records/{kind}")
    def records(kind: str, request: Request):
        require(
            kind in {"lead", "search", "draft", "jobs", "campaign", "signal", "usage"},
            "Unavailable collection.",
            404,
        )
        with auth.authorized(request, "read", False) as s:
            return s.jobs() if kind == "jobs" else s.all(kind, LIMITS.get(kind))

    @api.get("/api/state")
    def snapshot(request: Request):
        with auth.authorized(request, "read", False) as s:
            if s.actor != "owner":
                return {"workspace": {"scope": s.actor, "demo": s.demo, "id": s.id}}
            return state(s)

    @api.get("/api/export")
    def export(request: Request):
        with auth.authorized(request) as s:
            s.audit("Exported workspace")
            return JSONResponse(
                state(s, True),
                headers={"Content-Disposition": 'attachment; filename="reachly-workspace.json"'},
            )

    @api.get("/api/jobs/{identifier}")
    def job(identifier: str, request: Request):
        with auth.authorized(request, "read", False) as s:
            item = s.db.one("SELECT * FROM jobs WHERE id=? AND wid=?", (identifier, s.id))
            require(item, "Job not found.", 404)
            return public_job(item)

    for module in [auth, crm, settings, campaigns, flows]:
        api.include_router(module.router)
    if ASSETS.is_dir():
        # Compress the public export only. Private responses, including tokens
        # and user-controlled inputs, stay outside this middleware.
        static = StaticFiles(directory=ASSETS, html=True)
        compact = GZipMiddleware(static, minimum_size=1024, compresslevel=4)

        async def serve_static(scope, receive, send):
            path = scope.get("path", "")
            use_gzip = path.endswith(("/", ".html", ".js", ".css", ".svg", ".txt", ".json"))
            await (compact if use_gzip else static)(scope, receive, send)

        api.mount("/", serve_static, name="ui")
    return api


app = build()
