"""Prospects, lists, versioned drafts and human review."""

from __future__ import annotations

import csv
import io
import re
from typing import Literal
from urllib.parse import urlsplit

import idna
from fastapi import APIRouter, Request, Response
from pydantic import Field, ValidationError, field_validator

from .auth import Input, authorized
from .store import Problem, Space, digest, dump, now, require

router = APIRouter(prefix="/api")
OPERATIONS = {"research", "enrich", "verify", "draft"}


def domain_name(value):
    value = value.strip()
    parsed = urlsplit(value if "://" in value else "//" + value)
    name = idna.encode(
        (parsed.hostname or "").lower().removeprefix("www.").rstrip("."), uts46=True
    ).decode()
    if parsed.username or "." not in name or parsed.scheme not in ("", "https", "http"):
        raise ValueError("Enter a company domain like example.org.")
    return name


def canonical(value: str) -> str:
    if not value:
        return ""
    local, domain = value.strip().rsplit("@", 1)
    host = idna.encode(domain, uts46=True, std3_rules=True).decode("ascii").lower()
    if not local.isascii() or len(local) + len(host) > 253:
        raise ValueError("Use an ASCII mailbox name and valid domain.")
    return local.lower() + "@" + host


class Lead(Input):
    name: str = Field(min_length=1, max_length=180)
    domain: str = Field(min_length=3, max_length=500)
    contact: str = Field(default="", max_length=150)
    role: str = Field(default="", max_length=150)
    email: str = Field(default="", max_length=254)
    industry: str = Field(default="", max_length=180)
    location: str = Field(default="", max_length=200)
    country: str = Field(default="", max_length=100)
    employees: int | None = Field(default=None, ge=1, le=100000000)
    tags: list[str] = Field(default_factory=list, max_length=30)
    description: str = Field(default="", max_length=3000)
    services: list[str] = Field(default_factory=list, max_length=30)
    positioning: str = Field(default="", max_length=1000)
    source: str = Field(default="", max_length=1500)
    basis: str = Field(default="", max_length=500)
    stage: Literal[
        "New", "Research", "Qualified", "Review", "Contacted", "Replied", "Meeting", "Won", "Closed"
    ] = "New"

    @field_validator("domain")
    @classmethod
    def domain_rule(cls, v):
        try:
            return domain_name(v)
        except (ValueError, UnicodeError) as exc:
            raise ValueError("Enter a valid domain, such as example.org.") from exc

    @field_validator("tags", "services")
    @classmethod
    def labels(cls, values):
        if any(len(item) > 250 for item in values):
            raise ValueError("Shorten the list or service name.")
        return list(dict.fromkeys(x for x in values if x))

    @field_validator("email")
    @classmethod
    def address(cls, v):
        if v and not re.fullmatch(r"[^\s<>;,@]+@[^\s<>;,@]+\.[^\s<>;,@]+", v):
            raise ValueError("Use one complete address or leave the email blank.")
        return canonical(v)


def create_lead(s: Space, entry: Lead, *, email_index: dict[str, str] | None = None, **extra):
    fields = entry.model_dump()
    old = s.find("lead", entry.domain)
    if not old and entry.email:
        if email_index is None:
            old = next((r for r in s.all("lead") if r["email"] == entry.email), None)
        elif saved_id := email_index.get(entry.email):
            old = s.get("lead", saved_id)
    if old:
        tags = list(dict.fromkeys(old["tags"] + entry.tags))
        if tags != old["tags"]:
            old = s.save("lead", {**old, "tags": tags})
        return old, False
    row = {
        "verification": "unchecked",
        "researched": 0,
        "contacts": [],
        "sources": [],
        "score": None,
        "reasons": [],
        "website": "https://" + entry.domain,
        "confidence": None,
        "provenance": {},
        **fields,
        **extra,
    }
    saved = s.save("lead", row, entry.domain)
    if email_index is not None and entry.email:
        email_index[entry.email] = saved["id"]
    return saved, True


def unapprove(s, lead_id):
    for item in s.all("draft"):
        if item["lead_id"] == lead_id and item["approved"]:
            s.save("draft", {**item, "approved": False})


def set_contact(s, row, **patch):
    if "email" in patch:
        patch["email"] = canonical(patch["email"])
    if patch.get("email", row["email"]).lower() != row["email"].lower():
        patch.update(verification="unchecked", verified_at=0, verified_email="")
        if patch.get("basis", row["basis"]) == row["basis"]:
            patch["basis"] = ""
        unapprove(s, row["id"])
    return s.save("lead", {**row, **patch})


@router.get("/leads")
def leads(request: Request):
    with authorized(request, "read", False) as s:
        return s.all("lead")


@router.post("/leads")
def add(body: Lead, request: Request):
    with authorized(request, "prepare") as s:
        require(
            s.actor == "owner" or (not body.basis and body.stage == "New"),
            "Only the owner can record a contact basis or pipeline stage.",
            403,
        )
        row, added = create_lead(s, body)
        s.audit("Added prospect" if added else "Matched existing prospect", row["name"], s.actor)
        return {"lead": row, "added": added}


@router.patch("/leads/{identifier}")
def edit(identifier: str, body: Lead, request: Request):
    with authorized(request) as s:
        old = s.get("lead", identifier)
        patch = body.model_dump(exclude_unset=True)
        require(
            old["domain"] == body.domain,
            "A domain identifies the company. Add a new company for another domain.",
        )
        if body.email and body.email != old["email"]:
            require(
                not any(r["email"] == body.email for r in s.all("lead")),
                "This address already belongs to another company.",
            )
        for field in list(patch):
            if old.get(field) != patch[field]:
                old["provenance"][field] = "Edited by owner"
        s.audit("Updated prospect", old["name"])
        return set_contact(s, old, **patch)


class ImportRows(Input):
    csv: str = Field(max_length=2000000)
    tag: str = Field(default="", max_length=80)


@router.post("/import")
def import_csv(body: ImportRows, request: Request):
    data = csv.DictReader(io.StringIO(body.csv.lstrip("\ufeff")), strict=True)
    rows = []
    try:
        require(data.fieldnames, "Add a header row with name and domain.")
        labels = [x.strip().lower() for x in data.fieldnames]
        labels = ["name" if x == "company" else x for x in labels]
        require("domain" in labels and "name" in labels, "Include name and domain columns.")
        require(all(labels) and len(labels) == len(set(labels)), "Use distinct, non-empty column names.")
        for i, row in enumerate(data, 2):
            require(i <= 1001, "Import up to 1,000 companies at a time.")
            require(
                None not in row and None not in row.values(),
                f"Check the column count on row {i}. Nothing was imported.",
            )
            obj = {k: v.strip() for k, v in zip(labels, row.values()) if k in Lead.model_fields}
            if not obj.get("employees"):
                obj.pop("employees", None)
            for key in ("services", "tags"):
                obj[key] = [x.strip() for x in obj.get(key, "").split("|") if x.strip()]
            if body.tag and body.tag not in obj["tags"]:
                obj["tags"].append(body.tag)
            if not obj.get("source"):
                obj["source"] = "CSV import"
            rows.append(Lead.model_validate(obj))
    except (ValueError, csv.Error) as exc:
        reason = exc.errors()[0]["loc"][0] if isinstance(exc, ValidationError) else "data"
        raise Problem(f"Check {reason} on row {len(rows) + 2}. Nothing was imported.") from None
    require(rows, "The file has a header but no prospects.")
    with authorized(request) as s:
        # Stable for this write transaction. Keep only IDs and fetch the current
        # row on a hit, so repeated addresses accumulate tags within this file.
        by_email = (
            {r["email"]: r["id"] for r in s.all("lead") if r["email"]}
            if any(row.email for row in rows)
            else {}
        )
        n = sum(create_lead(s, r, email_index=by_email)[1] for r in rows)
        s.audit("Imported CSV", f"{n} added, {len(rows) - n} duplicates")
        return {"added": n, "duplicates": len(rows) - n}


def safe_cell(value):
    if isinstance(value, list):
        value = "|".join(value)
    if isinstance(value, str) and (
        value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\r", "\n", "\t"))
    ):
        return "'" + value
    return value


@router.get("/export/{kind}.csv")
def export_csv(kind: str, request: Request):
    with authorized(request, "read", False) as s:
        mapping = {
            "leads": ("lead", list(Lead.model_fields) + ["verification", "researched", "score"]),
            "messages": (
                "message",
                ["created", "campaign_id", "email", "direction", "subject", "classification", "status"],
            ),
            "signals": ("signal", ["title", "url", "kind", "published", "observed", "lead_id"]),
            "usage": (
                "usage",
                ["created", "provider", "model", "input_tokens", "output_tokens", "credits", "cost_usd"],
            ),
        }
        require(
            kind != "messages" or s.actor == "owner", "Only the owner can export mailbox history.", 403
        )
        require(kind in mapping, "Unavailable export.", 404)
        table, fields = mapping[kind]
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(fields + (["data_environment"] if s.demo else []))
        for obj in s.all(table):
            writer.writerow(
                [safe_cell(obj.get(k)) for k in fields] + (["Fictional demo"] if s.demo else [])
            )
        label = "reachly-demo" if s.demo else "reachly"
        return Response(
            "\ufeff" + out.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{label}-{kind}.csv"'},
        )


class Discovery(Input):
    query: str = Field(min_length=2, max_length=2000)
    provider: Literal["wikidata", "brave", "searxng", "urls", "workspace", "sample"] | None = None
    limit: int = Field(default=10, ge=1, le=30)


@router.post("/discover")
def discover(body: Discovery, request: Request):
    with authorized(request, "prepare") as s:
        payload = body.model_dump()
        payload["provider"] = "sample" if s.demo else body.provider or s.settings["search"]
        require(
            s.demo or payload["provider"] != "sample",
            "Sample companies are only available inside the demo.",
        )
        if not s.demo and payload["provider"] in ("brave", "searxng"):
            s.config(payload["provider"], True)
        if s.actor == "owner":
            s.update(icp=body.query)
        return {"job": s.enqueue("discover", payload)}


class Selection(Input):
    ids: list[str] = Field(min_length=1, max_length=1000)
    tag: str = Field(default="", max_length=80)


def save_candidate(s, item, tag):
    entry = Lead(
        name=item["company"][:180],
        domain=item["domain"],
        industry=item.get("industry", "")[:180],
        country=item.get("country", "")[:100],
        description=item.get("description", "")[:3000],
        source=item.get("source", "")[:1500],
        tags=[tag] if tag else [],
        employees=item.get("employees") or None,
    )
    return create_lead(
        s,
        entry,
        score=item.get("score"),
        reasons=item.get("reasons", []),
        website=item.get("website") or "https://" + entry.domain,
    )


@router.post("/discover/{identifier}/save")
def save_results(identifier: str, body: Selection, request: Request):
    with authorized(request, "prepare") as s:
        result = s.get("search", identifier)
        selected = [item for item in result["results"] if item["domain"] in body.ids]
        require(selected, "Select at least one company.")
        rows = [save_candidate(s, item, body.tag) for item in selected]
        s.audit("Saved search results", str(len(rows)), s.actor)
        return {"ids": [r["id"] for r, _ in rows], "added": sum(flag for _, flag in rows)}


@router.post("/lists")
def tag(body: Selection, request: Request):
    with authorized(request) as s:
        require(body.tag, "Name this list.")
        for identifier in set(body.ids):
            row = s.get("lead", identifier)
            s.save("lead", {**row, "tags": list(dict.fromkeys([*row["tags"], body.tag]))})
        return {"count": len(set(body.ids))}


class Batch(Input):
    ids: list[str] = Field(min_length=1, max_length=100)
    prompt: str = Field(default="", max_length=2000)
    refresh: bool = False


@router.post("/run/{action}")
def batch(action: str, body: Batch, request: Request):
    require(action in OPERATIONS, "Unknown operation.", 404)
    with authorized(request, "prepare") as s:
        jobs = []
        for identifier in dict.fromkeys(body.ids):
            row = s.get("lead", identifier)
            if action == "verify":
                require(row["email"], f"Add an email for {row['name']} before running verification.")
            jobs.append(
                s.enqueue(
                    action, {"lead_id": identifier, "prompt": body.prompt, "refresh": body.refresh}
                )
            )
        s.audit("Queued " + action, str(len(jobs)), s.actor)
        return {"jobs": jobs}


# Catch common forgotten merge fields while still allowing ordinary brackets in prose.
UNRESOLVED_COPY = re.compile(
    r"\{\{\s*[^{}\r\n]{1,80}\s*\}\}|\{\s*(?:first|last|name|company|offer|service|sender)\s*\}"
    r"|\[(?:(?:your|sender|recipient|company|prospect|first|last)[ _-]+(?:full[ _-]+)?"
    r"(?:name|company|email|title|signature|phone|link)|insert [^\]\r\n]{1,60}|signature|placeholder)\]",
    re.IGNORECASE,
)


def check_copy(*parts: str) -> None:
    require(
        not any(UNRESOLVED_COPY.search(text) for text in parts),
        "Replace any remaining template fields, such as [Your Name], before approval.",
    )


def signature(row):
    return digest(
        dump([row["lead_id"], row["to"], row["subject"], row["body"], row.get("thread_id", "")])
    )


def draft(s, lead, subject, body, reason, provider, thread_id="", **extra):
    mail = {
        "lead_id": lead["id"],
        "to": lead["email"],
        "subject": subject,
        "body": body,
        "reason": reason,
        "provider": provider,
        "approved": False,
        "thread_id": thread_id,
        "revision": 1,
        **extra,
    }
    if not thread_id and lead["stage"] in ("New", "Qualified", "Research"):
        s.save("lead", {**lead, "stage": "Review"})
    return s.save("draft", mail)


class Draft(Input):
    subject: str = Field(min_length=1, max_length=240, pattern=r"^[^\r\n]+$")
    body: str = Field(min_length=1, max_length=10000)
    revision: int = Field(ge=1)
    approve: bool = False


@router.put("/drafts/{identifier}")
def edit_draft(identifier: str, body: Draft, request: Request):
    with authorized(request) as s:
        row = s.get("draft", identifier)
        require(row["revision"] == body.revision, "This draft changed. Reload to compare versions.", 409)
        lead = s.get("lead", row["lead_id"])
        require(
            not body.approve or (lead["email"] and not s.find("suppression", lead["email"])),
            "Choose a contact who has not opted out.",
        )
        if body.approve:
            check_copy(body.subject, body.body)
        if body.subject != row["subject"] or body.body != row["body"]:
            s.save(
                "revision",
                {
                    "draft_id": identifier,
                    "subject": row["subject"],
                    "body": row["body"],
                    "revision": row["revision"],
                },
            )
        row.update(
            revision=body.revision + 1,
            subject=body.subject,
            body=body.body,
            to=lead["email"],
            approved=body.approve,
        )
        row["signature"] = signature(row) if body.approve else ""
        row["reviewed_at"] = now() if body.approve else 0
        s.audit("Approved draft" if body.approve else "Saved draft", lead["name"])
        return s.save("draft", row)
