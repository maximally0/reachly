"""Review, enrollment, suppression and conversation management."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from pydantic import Field, field_validator

from .auth import Input, authorized, client, throttle
from .crm import canonical, check_copy, signature
from .settings import safe_timezone
from .store import Space, digest, dump, now, public_origin, remote, require, transaction

router = APIRouter()


class FollowUp(Input):
    delay_days: int = Field(ge=1, le=90)
    body: str = Field(min_length=1, max_length=5000)


class Campaign(Input):
    name: str = Field(min_length=1, max_length=100)
    account_id: str
    draft_ids: list[str] = Field(min_length=1, max_length=500)
    steps: list[FollowUp] = Field(default_factory=list, max_length=4)
    timezone: str
    schedule: str = Field(default="", max_length=24)
    limit: int = Field(ge=1, le=500, default=10)
    allow_unknown: bool = False
    _tz = field_validator("timezone")(safe_timezone)


def start_at(schedule, timezone):
    if not schedule:
        return now()
    require(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d", schedule), "Set a local date and time.")
    try:
        date = datetime.fromisoformat(schedule)
    except ValueError:
        require(False, "Set a valid start time.")
    zone = ZoneInfo(timezone)
    instant = int(date.replace(tzinfo=zone).timestamp())
    require(
        datetime.fromtimestamp(instant, zone).replace(tzinfo=None) == date,
        "This time falls in a daylight saving gap.",
    )
    return instant


def suppress(s, email, reason):
    try:
        email = canonical(email)
    except ValueError:
        require(False, "Check the email address.")
    existing = s.find("suppression", email)
    if not existing:
        s.save("suppression", {"email": email, "reason": reason}, email)
        s.audit("Address suppressed", reason)
    return True


def blocked(s, lead, campaign, mail):
    errors = []
    if not lead["email"] or mail["to"] != lead["email"]:
        errors.append("Review recipient")
    if not mail["approved"] or mail.get("signature") != signature(mail) or mail["thread_id"]:
        errors.append("Approve the latest draft")
    if s.find("suppression", lead["email"]):
        errors.append("Suppressed")
    if not lead["basis"]:
        errors.append("Document the contact basis")
    if lead["verification"] != "confirmed" and not (
        lead["verification"] == "unknown" and campaign["allow_unknown"]
    ):
        errors.append("Check verification")
    if lead.get("verified_email") != lead["email"] or now() - lead.get("verified_at", 0) > 30 * 86400:
        errors.append("Recheck this address")
    return errors


def footer(s):
    return f"{s.settings['sender']}\n{s.settings['address']}\nTo opt out, reply with “unsubscribe”."


def review(s, c):
    account = s.get("account", c["account_id"], False)
    drafts = [s.get("draft", identifier) for identifier in c["draft_ids"]]
    people = [s.get("lead", d["lead_id"]) for d in drafts]
    recipients = [d["to"] for d in drafts]
    checks = [
        {"label": "Tested sending account", "ok": bool(account and account["tested"])},
        {
            "label": "Incoming mail for replies and opt-outs",
            "ok": bool(account and (account["imap"] or (remote() and not c["steps"]))),
        },
        {
            "label": "Sender and postal address",
            "ok": bool(s.settings["sender"] and s.settings["address"]),
        },
        {"label": "One message per recipient", "ok": len(set(recipients)) == len(recipients)},
    ]
    items = [
        {
            "name": lead["name"],
            "email": lead["email"],
            "errors": blocked(s, lead, c, d),
            "draft_id": d["id"],
        }
        for d, lead in zip(drafts, people)
    ]
    stamp = digest(
        dump(
            [
                c["name"],
                c["steps"],
                c["limit"],
                c["start"],
                c["timezone"],
                c["allow_unknown"],
                footer(s),
                account and account.get("version"),
                c["account_id"],
                [signature(d) for d in drafts],
            ]
        )
    )
    return {
        "checks": checks,
        "items": items,
        "signature": stamp,
        "footer": footer(s),
        "ready": all(x["ok"] for x in checks) and not any(x["errors"] for x in items),
    }


@router.post("/api/campaigns")
def create_campaign(body: Campaign, request: Request):
    with authorized(request) as s:
        s.get("account", body.account_id)
        c = {
            **body.model_dump(),
            "start": start_at(body.schedule, body.timezone),
            "status": "draft",
            "confirmed": False,
        }
        check = review(s, c)
        saved = s.save("campaign", c)
        s.audit("Created campaign", body.name)
        return {"campaign": saved, "review": check}


@router.put("/api/campaigns/{identifier}")
def update_campaign(identifier: str, body: Campaign, request: Request):
    with authorized(request) as s:
        old = s.get("campaign", identifier)
        require(old["status"] == "draft", "Only an unlaunched draft campaign can be changed.", 409)
        s.get("account", body.account_id)
        current = {**old, **body.model_dump(), "start": start_at(body.schedule, body.timezone)}
        check = review(s, current)
        saved = s.save("campaign", current)
        s.audit("Edited campaign before launch", body.name)
        return {"campaign": saved, "review": check}


@router.get("/api/campaigns/{identifier}/review")
def preflight(identifier: str, request: Request):
    with authorized(request, "owner", False) as s:
        return review(s, s.get("campaign", identifier))


class Decision(Input):
    confirm: str = ""
    signature: str = ""


@router.post("/api/campaigns/{identifier}/{action}")
def control(
    identifier: str,
    action: Literal["launch", "pause", "resume", "stop", "test"],
    body: Decision,
    request: Request,
):
    with authorized(request) as s:
        c = s.get("campaign", identifier)
        if action == "test":
            require(c["status"] != "stopped", "Campaign stopped.")
            require(body.confirm == "TEST", "Confirm the test to your own address.")
            acc = s.get("account", c["account_id"])
            require(acc["tested"], "Check the account connection first.")
            mail = s.get("draft", c["draft_ids"][0])
            require(
                mail["approved"] and signature(mail) == mail["signature"],
                "Approve the first draft before testing.",
            )
            s.audit("Requested test to sender", c["name"])
            return {
                "job": s.enqueue(
                    "test_send",
                    {
                        "campaign_id": identifier,
                        "signature": signature(mail),
                        "version": acc.get("version"),
                    },
                )
            }
        if action in ("pause", "stop"):
            require(c["status"] in ("running", "paused", "draft"), "This campaign has ended.")
            require(action == "stop" or c["status"] == "running", "The campaign is not running.")
            c["status"] = "paused" if action == "pause" else "stopped"
            if action == "stop":
                require(body.confirm == "STOP", "Confirm stopping the sequence.")
                c["confirmed"] = False
                s.db.execute(
                    "UPDATE jobs SET status='skipped',error='Campaign stopped',updated=? WHERE wid=? AND dedup LIKE ? AND action='send' AND status='queued'",
                    (now(), s.id, identifier + ":%"),
                )
        else:
            require(
                c["status"] == ("draft" if action == "launch" else "paused"),
                "Refresh the campaign status.",
                409,
            )
            check_copy(*(step["body"] for step in c["steps"]), footer(s))
            check = review(s, c)
            require(check["ready"], "Resolve the preflight checks first.")
            require(body.signature == check["signature"], "Review the current campaign details.", 409)
            require(
                body.confirm == ("SIMULATE" if s.demo else "SEND " + str(len(c["draft_ids"]))),
                "Type the exact confirmation to activate this campaign.",
            )
            c.update(
                status="running",
                confirmed=True,
                signature=body.signature,
                started=c.get("started", now()),
            )
            inbound = [m["email"] for m in s.all("message") if m["direction"] == "in"]
            for item in check["items"]:
                mail = s.get("draft", item["draft_id"])
                payload = {
                    "campaign_id": identifier,
                    "lead_id": mail["lead_id"],
                    "draft_id": mail["id"],
                    "step": 0,
                    "signature": signature(mail),
                    "email": mail["to"],
                    "prior_inbound": inbound.count(mail["to"]),
                }
                s.enqueue("send", payload, max(c["start"], now()), dedup=f"{identifier}:{mail['id']}:0")
            if action == "resume":
                wake_sends(s, identifier)
        saved = s.save("campaign", c)
        s.audit("Campaign " + action, c["name"])
        return saved


def wake_sends(s, identifier):
    s.db.execute(
        "UPDATE jobs SET due=? WHERE wid=? AND action='send' AND dedup LIKE ? AND status='queued' AND error='Campaign paused' AND due<=?",
        (now(), s.id, identifier + ":%", now() + 60),
    )


class Suppression(Input):
    email: str = Field(max_length=254, pattern=r"^[^\s@,;]+@[^\s@,;]+\.[^\s@,;]+$")
    reason: str = Field(min_length=1, max_length=160, default="Requested by owner")


@router.post("/api/suppressions")
def add_suppression(body: Suppression, request: Request):
    with authorized(request) as s:
        return {"ok": suppress(s, body.email, body.reason)}


@router.get("/unsubscribe/{token}", response_class=HTMLResponse)
def optout_form(token: str):
    return '<!doctype html><html lang="en"><title>Unsubscribe</title><meta name="viewport" content="width=device-width"><main><h1>Stop future outreach</h1><form method="post"><button>Unsubscribe this address</button></form></main></html>'


@router.post("/unsubscribe/{token}", response_class=HTMLResponse)
def optout(token: str, request: Request):
    throttle("optout-" + client(request), 120)
    with transaction() as con:
        row = con.one("SELECT wid,email FROM optouts WHERE digest=?", (digest(token),))
        require(row, "This link is no longer active.", 404)
        suppress(Space(con, row["wid"]), row["email"], "Unsubscribe link")
    return '<!doctype html><html lang="en"><title>Unsubscribed</title><main><h1>You’re unsubscribed.</h1><p>No further campaigns will be sent to this address from this workspace.</p></main></html>'


def unsubscribe_link(s, email):
    if s.demo or not remote():
        return None
    import secrets

    token = secrets.token_urlsafe(32)
    s.db.execute("INSERT INTO optouts VALUES (?,?,?)", (digest(token), s.id, email))
    return public_origin() + "/unsubscribe/" + token


class Thread(Input):
    status: Literal["Open", "Waiting", "Closed"]
    assignment: str = Field(default="", max_length=100)


@router.put("/api/threads/{identifier}")
def thread(identifier: str, body: Thread, request: Request):
    with authorized(request) as s:
        row = s.get("thread", identifier)
        return s.save("thread", {**row, **body.model_dump()})


class Reply(Input):
    subject: str = Field(min_length=1, max_length=240, pattern=r"^[^\r\n]+$")
    body: str = Field(min_length=1, max_length=10000)
    confirm: str
    message_id: str


@router.post("/api/threads/{identifier}/reply")
def reply(identifier: str, body: Reply, request: Request):
    with authorized(request) as s:
        row = s.get("thread", identifier)
        acc = s.get("account", row["account_id"])
        source = s.get("message", body.message_id)
        require(
            source["thread_id"] == identifier
            and source["account_id"] == row["account_id"]
            and source["direction"] == "in"
            and source["classification"] == "reply",
            "Choose a human reply in this thread.",
        )
        lead = s.get("lead", row["lead_id"])
        require(
            lead["email"] == source["email"] and not s.find("suppression", source["email"]),
            "This recipient is unavailable.",
        )
        require(
            body.confirm == ("SIMULATE" if s.demo else "REPLY"), "Confirm this response before sending."
        )
        check_copy(body.subject, body.body)
        s.audit("Approved manual reply", lead["name"])
        key = digest(dump([identifier, body.message_id, body.subject, body.body]))
        return {
            "job": s.enqueue(
                "reply",
                {
                    **body.model_dump(),
                    "thread_id": identifier,
                    "version": acc.get("version"),
                    "email": source["email"],
                },
                dedup=key,
            )
        }


@router.post("/api/threads/{identifier}/suggest")
def suggest(identifier: str, request: Request):
    with authorized(request) as s:
        thread = s.get("thread", identifier)
        return {"job": s.enqueue("draft", {"thread_id": identifier, "lead_id": thread["lead_id"]})}


class LogReply(Input):
    classification: Literal["bounce", "reply", "opt-out", "automatic"]
    body: str = Field(min_length=1, max_length=10000)


@router.post("/api/messages/{identifier}/record")
def record(identifier: str, body: LogReply, request: Request):
    from .delivery import ingest

    with authorized(request) as s:
        msg = s.get("message", identifier)
        require(msg["direction"] == "out" and msg["status"] == "sent", "Select a sent message.")
        lead = s.get("lead", msg["lead_id"])
        require(lead["email"] == msg["email"], "The original address has changed.")
        return ingest(
            s,
            msg["account_id"],
            {
                **body.model_dump(),
                "email": msg["email"],
                "subject": "Re: " + msg["subject"],
                "in_reply_to": msg["message_id"],
                "message_id": "",
                "references": [],
                "date": "",
            },
        )
