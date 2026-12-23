"""Workspace preferences and provider connections. Secrets never appear in a read model."""

from __future__ import annotations

from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from email_validator import EmailNotValidError, validate_email
from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from pydantic import Field, field_validator

from .auth import Input, authorized, token_for
from .store import digest, now, open_secret, public_origin, require, seal, uid, workspace

router = APIRouter(prefix="/api")
MODELS = ("openai", "anthropic", "gemini", "groq", "ollama")
SOURCES = ("brave", "searxng", "reacher", "hunter", "anymail")
AVAILABLE = MODELS + SOURCES


def safe_timezone(v):
    try:
        ZoneInfo(v)
    except (ValueError, ZoneInfoNotFoundError):
        raise ValueError("Choose an IANA timezone like America/New_York.") from None
    return v


class Settings(Input):
    name: str = Field(min_length=1, max_length=80)
    icp: str = Field(default="", max_length=2000)
    address: str = Field(default="", max_length=400)
    sender: str = Field(default="", max_length=120)
    offer: str = Field(default="", max_length=1200)
    prompt: str = Field(default="", max_length=2000)
    timezone: str = "UTC"
    model: Literal["template", "openai", "anthropic", "groq", "gemini", "ollama"] = "template"
    search: Literal["wikidata", "brave", "searxng", "workspace", "sample", "urls"] = "wikidata"
    threshold: int = Field(ge=1, le=100, default=80)
    waterfall: list[Literal["website", "hunter", "anymail"]] = Field(
        min_length=1, max_length=3, default=["website"]
    )
    daily_limit: int = Field(ge=1, le=500, default=20)
    _tz = field_validator("timezone")(safe_timezone)


@router.put("/settings")
def update(body: Settings, request: Request):
    with authorized(request) as s:
        require(len(set(body.waterfall)) == len(body.waterfall), "Choose each enrichment provider once.")
        if s.demo:
            require(
                body.model == "template" and body.search == "sample" and body.waterfall == ["website"],
                "The demo stays offline.",
            )
        else:
            require(body.search != "sample", "Use a live source.")
            for name in [body.model, body.search, *body.waterfall]:
                if name in AVAILABLE:
                    s.config(name, True)
        if any(s.settings[key] != getattr(body, key) for key in ("sender", "address")):
            for c in s.all("campaign"):
                if c["status"] in ("running", "paused"):
                    s.save("campaign", {**c, "status": "paused", "confirmed": False})
        s.update(**body.model_dump())
        s.audit("Updated workspace preferences")
        return s.settings


class Provider(Input):
    storage_rights: bool = False
    api_key: str = Field(default="", max_length=4000)
    model: str = Field(default="", max_length=140)
    endpoint: str = Field(default="", max_length=400)
    input_per_million: float | None = Field(default=None, ge=0, le=100000)
    output_per_million: float | None = Field(default=None, ge=0, le=100000)
    credit_cost: float | None = Field(default=None, ge=0, le=10000)


@router.put("/providers/{provider}")
def save_provider(provider: str, body: Provider, request: Request):
    require(provider in AVAILABLE, "Unknown provider.", 404)
    if provider == "brave":
        require(body.storage_rights, "Confirm that your plan allows storing results.")
    if provider in MODELS:
        require(body.model, "Enter the exact model ID.")
    if provider in ("searxng", "reacher"):
        require(
            body.endpoint.startswith("https://") and not any(c in body.endpoint for c in "?#@"),
            "Use a public HTTPS endpoint without credentials or query parameters.",
        )
    if provider not in ("ollama", "searxng", "reacher"):
        require(body.api_key, "Enter the provider key.")
    with authorized(request) as s:
        config = {**body.model_dump(exclude_none=True), "provider": provider}
        s.credentials(provider, config)
        if provider in MODELS:
            s.update(model=provider)
        if provider in ("brave", "searxng"):
            s.update(search=provider)
        s.audit("Saved provider credentials", provider)
        return {"ok": True}


@router.delete("/providers/{provider}")
def remove_provider(provider: str, request: Request):
    require(provider in AVAILABLE, "Unknown provider.", 404)
    with authorized(request) as s:
        item = s.find("credential", provider)
        require(item, "Provider not configured.")
        s.remove("credential", item["id"])
        if provider == s.settings["model"]:
            s.update(model="template")
        if provider == s.settings["search"]:
            s.update(search="wikidata")
        s.update(waterfall=[p for p in s.settings["waterfall"] if p != provider] or ["website"])
        s.audit("Removed provider", provider)
        return {"ok": True}


def address(value):
    try:
        return validate_email(
            value, check_deliverability=False, allow_smtputf8=False
        ).ascii_email.lower()
    except EmailNotValidError:
        raise ValueError("Use a complete business email address.") from None


class Account(Input):
    provider: Literal["smtp", "google", "microsoft"]
    email: str
    name: str = Field(min_length=1, max_length=100, pattern=r"^[^\r\n<>]+$")
    smtp_host: str = Field(default="", max_length=253)
    smtp_port: Literal[465, 587] = 587
    username: str = Field(default="", max_length=254)
    password: str = Field(default="", max_length=1000)
    imap_host: str = Field(default="", max_length=253)
    imap_port: Literal[993] = 993
    client_id: str = Field(default="", max_length=500)
    client_secret: str = Field(default="", max_length=1000)
    refresh_token: str = Field(default="", max_length=6000)
    tenant: str = Field(default="common", max_length=100)
    daily_limit: int = Field(default=20, ge=1, le=500)
    _address = field_validator("email")(address)


def save_account(s, config):
    existing = s.find("account", config["email"])
    identifier = existing["id"] if existing else uid()
    if existing:
        require(
            not any(
                c["account_id"] == identifier and c["status"] in ("paused", "running")
                for c in s.all("campaign")
            ),
            "Finish or stop campaigns before replacing this mailbox.",
        )
    s.credentials("mail-" + identifier, config)
    s.save(
        "account",
        {
            "id": identifier,
            "email": config["email"],
            "provider": config["provider"],
            "name": config["name"],
            "daily_limit": config["daily_limit"],
            "tested": False,
            "imap": False,
            "last_sync": 0,
            "version": uid(),
        },
        config["email"],
    )
    s.audit("Mailbox saved", config["provider"])
    return {"id": identifier, "job": s.enqueue("test_account", {"account_id": identifier})}


@router.post("/accounts")
def account(body: Account, request: Request):
    from . import providers

    with authorized(request) as s:
        require(not s.demo, "Connect mailboxes after creating a private workspace.")
        config = body.model_dump()
        if body.provider == "smtp":
            require(body.smtp_host and body.password, "Provide the SMTP hostname and password.")
            config["username"] = body.username or body.email
        elif not body.refresh_token:
            require(body.client_id, "Enter an OAuth client ID.")
            start = providers.oauth_start(config, public_origin() + "/api/oauth/callback")
            s.db.execute(
                "INSERT INTO oauth VALUES (?,?,?,?,?)",
                (
                    digest(start["state"]),
                    s.id,
                    digest(token_for(request)[0]),
                    seal({"config": config, "verifier": start["verifier"]}),
                    now() + 600,
                ),
            )
            return {"url": start["url"]}
        return save_account(s, config)


@router.get("/oauth/callback")
def callback(request: Request, state: str = "", code: str = ""):
    from . import providers

    with authorized(request) as s:
        item = s.db.one(
            "DELETE FROM oauth WHERE digest=? AND wid=? AND session_hash=? AND expires>? RETURNING payload",
            (digest(state), s.id, digest(token_for(request)[0]), now()),
        )
        require(item and code and not s.demo, "Authorization failed or expired. Reconnect in Settings.")
        data = open_secret(item["payload"])
        wid = s.id
    result = providers.oauth_exchange(
        data["config"], public_origin() + "/api/oauth/callback", code, data["verifier"]
    )
    with workspace(wid) as s:
        save_account(s, {**data["config"], "refresh_token": result["refresh_token"]})
    return RedirectResponse("/app/#settings/mail", 303)


@router.delete("/accounts/{identifier}")
def remove_account(identifier: str, request: Request):
    with authorized(request) as s:
        s.get("account", identifier)
        require(
            not any(
                c["account_id"] == identifier and c["status"] in ("running", "paused")
                for c in s.all("campaign")
            ),
            "Stop active campaigns before disconnecting this account.",
        )
        s.remove("account", identifier)
        secret = s.find("credential", "mail-" + identifier)
        if secret:
            s.remove("credential", secret["id"])
        s.audit("Disconnected mailbox")
        return {"ok": True}


class InboxReview(Input):
    confirm: str = Field(max_length=254)
    review_id: str = Field(min_length=1, max_length=80)


@router.post("/accounts/{identifier}/acknowledge")
def acknowledge_inbox(identifier: str, body: InboxReview, request: Request):
    with authorized(request) as s:
        row = s.get("account", identifier)
        require(
            not s.demo and row.get("review_inbox") and row.get("review_id") == body.review_id,
            "Review the latest mailbox warning first.",
            409,
        )
        require(body.confirm.lower() == row["email"], "Type the mailbox address to confirm review.")
        require(row["last_sync"] >= now() - 600, "Finish syncing the mailbox before confirming review.")
        s.save("account", {**row, "review_inbox": False, "review_id": ""})
        s.audit("Owner reviewed unreadable mailbox items", identifier)
        return {"ok": True}


@router.post("/accounts/{identifier}/{action}")
def check_account(identifier: str, action: str, request: Request):
    require(action in ("test", "sync"), "Unknown action.", 404)
    with authorized(request) as s:
        row = s.get("account", identifier)
        if action == "sync":
            require(row["imap"], "Configure and test incoming mail first.")
        return {
            "job": s.enqueue("test_account" if action == "test" else "sync", {"account_id": identifier})
        }


def rotation(wid, identifier, version):
    def update(token):
        with workspace(wid) as s:
            row = s.get("account", identifier)
            if row["version"] == version:
                key = "mail-" + identifier
                s.credentials(key, {**s.config(key, True), "refresh_token": token})

    return update


def account_config(s, identifier):
    row = s.get("account", identifier)
    return row, s.config("mail-" + identifier, True), rotation(s.id, identifier, row["version"])
