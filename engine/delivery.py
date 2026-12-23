"""Durable outbox. Record intent before SMTP and never replay an ambiguous send."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .campaigns import blocked, footer, review, suppress, unsubscribe_link
from .crm import signature
from .settings import account_config
from .store import digest, now, require, uid, workspace


class Defer(Exception):
    def __init__(self, due, reason):
        self.due, self.reason = due, reason


class Skip(Exception):
    """An expected terminal outcome such as a reply before the next step."""


def check_daily(s, messages, account, campaign=None):
    zone = ZoneInfo(campaign["timezone"] if campaign else s.settings["timezone"])
    date = datetime.fromtimestamp(now(), zone)
    day = date.replace(hour=0, minute=0, second=0, microsecond=0)
    today = [
        m
        for m in messages
        if m["direction"] == "out"
        and m["date"] >= int(day.timestamp())
        and m["status"] in ("sent", "pending", "uncertain")
    ]
    if (
        len(today) >= s.settings["daily_limit"]
        or sum(m["account_id"] == account["id"] for m in today) >= account["daily_limit"]
        or (campaign and sum(m["campaign_id"] == campaign["id"] for m in today) >= campaign["limit"])
    ):
        raise Defer(int((day + timedelta(days=1)).timestamp()), "Daily limit reached")
    if not s.demo and any(m["account_id"] == account["id"] and m["date"] > now() - 30 for m in today):
        raise Defer(now() + 30, "Spacing mailbox deliveries")


def prepare(s, job, p):
    action = job["action"]
    existing = s.find("message", job["id"])
    if existing:
        raise Skip("Already reserved. Inspect delivery history.")
    messages = s.all("message")
    account_id = lead_id = thread_id = campaign_id = reference = ""
    campaign = None
    step = p.get("step", 0)
    link = None
    if action == "reply":
        thread = s.get("thread", p["thread_id"])
        parent = s.get("message", p["message_id"])
        lead = s.get("lead", thread["lead_id"])
        to = p["email"]
        require(
            lead["email"] == to and parent["email"] == to, "Recipient changed. Review the reply again."
        )
        account_id, lead_id, thread_id = thread["account_id"], lead["id"], thread["id"]
        campaign_id, reference = parent["campaign_id"], parent["message_id"]
        subject, body = p["subject"], p["body"]
    else:
        c = s.get("campaign", p["campaign_id"])
        account_id, campaign_id = c["account_id"], c["id"]
        if action == "test_send":
            d = s.get("draft", c["draft_ids"][0])
            require(
                d["approved"] and signature(d) == p["signature"], "Recheck this draft before testing."
            )
            to = s.get("account", account_id)["email"]
            subject, body = "[Reachly test] " + d["subject"], d["body"]
        else:
            campaign = c
            if c["status"] == "paused":
                raise Defer(now() + 60, "Campaign paused")
            if c["status"] != "running" or not c["confirmed"]:
                raise Skip("Campaign inactive")
            d = s.get("draft", p["draft_id"])
            lead = s.get("lead", p["lead_id"])
            to, lead_id, thread_id = p["email"], lead["id"], d["id"]
            errors = blocked(s, lead, c, d)
            if errors:
                raise Skip(", ".join(errors))
            require(
                to == d["to"]
                and p["signature"] == signature(d)
                and c["signature"] == review(s, c)["signature"],
                "Campaign content changed. Create a newly reviewed sequence.",
            )
            earlier = [m for m in messages if m["email"] == to and m["campaign_id"] == c["id"]]
            if any(m["direction"] == "in" for m in earlier):
                raise Skip("Stopped after incoming mail")
            subject, body = d["subject"], d["body"]
            if step:
                original = next(
                    (
                        m
                        for m in earlier
                        if m["direction"] == "out" and m["status"] == "sent" and m["step"] == 0
                    ),
                    None,
                )
                require(original, "Previous delivery not confirmed.")
                reference = original["message_id"]
                subject = "Re: " + subject
                body = c["steps"][step - 1]["body"]
            link = unsubscribe_link(s, to)
        body += "\n\n" + footer(s)
        if link:
            body += "\nUnsubscribe: " + link
    if s.find("suppression", to):
        raise Skip("Recipient suppressed")
    account = s.get("account", account_id)
    require(account["tested"], "Test this mailbox before sending.")
    if action != "send":
        require(account.get("version") == p.get("version"), "This account changed. Confirm again.")
    if campaign and step and account["imap"] and not s.demo:
        require(
            not account.get("review_inbox") and account.get("last_sync", 0) >= now() - 600,
            "Incoming mail is stale. Check the mailbox before following up.",
        )
    check_daily(s, messages, account, campaign)
    message_id = "<" + uid() + "@" + account["email"].split("@")[-1] + ">"
    row = s.save(
        "message",
        {
            "date": now(),
            "email": to,
            "campaign_id": campaign_id,
            "lead_id": lead_id,
            "thread_id": thread_id,
            "step": step,
            "subject": subject,
            "body": body,
            "direction": "out",
            "message_id": message_id,
            "account_id": account_id,
            "status": "pending",
            "classification": {"send": "campaign", "test_send": "test", "reply": "response"}[action],
        },
        job["id"],
    )
    updated = s.db.execute(
        "UPDATE jobs SET status='sending',lease=? WHERE id=? AND wid=? AND status='running' AND attempts=?",
        (now() + 300, job["id"], s.id, job["attempts"]),
    ).rowcount
    require(updated == 1, "Reservation expired.")
    return row, reference, link


def dispatch(job, p):
    from . import providers

    wid = job["wid"]
    with workspace(wid) as s:
        row, reference, link = prepare(s, job, p)
        if not s.demo:
            _, config, refresh = account_config(s, row["account_id"])
        demo = s.demo
    try:
        if not demo:
            providers.send_email(
                config,
                row["email"],
                row["subject"],
                row["body"],
                message_id=row["message_id"],
                in_reply_to=reference or None,
                unsubscribe_url=link,
                on_refresh=refresh,
            )
    except providers.ProviderError as exc:
        with workspace(wid) as s:
            s.save("message", {**row, "status": "uncertain" if exc.uncertain else "failed"})
        raise
    with workspace(wid) as s:
        s.save("message", {**row, "status": "sent", "date": now()})
        if job["action"] == "send":
            lead = s.get("lead", row["lead_id"])
            if lead["stage"] not in ("Replied", "Meeting", "Won", "Closed"):
                s.save("lead", {**lead, "stage": "Contacted"})
            c = s.get("campaign", row["campaign_id"])
            if row["step"] < len(c["steps"]) and c["status"] in ("running", "paused"):
                step = row["step"] + 1
                zone = ZoneInfo(c["timezone"])
                due = datetime.fromtimestamp(now(), zone) + timedelta(
                    days=c["steps"][step - 1]["delay_days"]
                )
                s.enqueue(
                    "send",
                    {**p, "step": step},
                    int(due.timestamp()),
                    dedup=f"{c['id']}:{p['draft_id']}:{step}",
                )
        if job["action"] == "reply":
            thread = s.get("thread", p["thread_id"])
            s.save("thread", {**thread, "status": "Waiting"})
        s.audit("Simulated delivery" if demo else "Accepted by SMTP", row["message_id"], "worker")
        s.db.execute(
            "UPDATE jobs SET status='done',progress=100,lease=0,updated=? WHERE id=?", (now(), job["id"])
        )
        return {"message": row["id"]}


def ingest(s, account_id, msg):
    """Retain only inbound messages matching an earlier outbound conversation."""
    classification = msg["classification"]
    address = (msg.get("bounced_email") if classification == "bounce" else msg["email"]) or msg["email"]
    address = address.strip().lower()
    references = set([msg.get("in_reply_to", ""), *msg.get("references", [])]) - {""}
    items = [
        m
        for m in s.all("message")
        if m["account_id"] == account_id
        and m["direction"] == "out"
        and m["classification"] != "test"
        and m["status"] in ("sent", "uncertain", "pending")
    ]
    linked = [
        m
        for m in items
        if m["message_id"] in references
        and (m["email"] == address or (classification == "bounce" and not msg.get("bounced_email")))
    ]

    # Do not ingest unrelated mail just because it came from a known address.
    def subject(value):
        return re.sub(r"^\s*(?:(?:re|fw|fwd)\s*:\s*)+", "", value, flags=re.I).strip().casefold()

    candidates = linked
    if not linked and (not references or classification == "opt-out"):
        candidates = [
            m
            for m in items
            if m["email"] == address
            and (
                classification in ("opt-out", "bounce")
                or subject(m["subject"]) == subject(msg["subject"])
            )
        ]
    if not candidates:
        return None
    parent = max(candidates, key=lambda m: m["date"])
    unique = msg.get("message_id") or msg.get("uid")
    key = digest(account_id + unique) if unique else None
    if key and s.find("message", key):
        return None
    try:
        date = int(datetime.fromisoformat(msg["date"]).timestamp())
    except (TypeError, ValueError, KeyError):
        date = now()
    if date < min(m["date"] for m in candidates) - 300:
        return None
    saved = s.save(
        "message",
        {
            "account_id": account_id,
            "lead_id": parent["lead_id"],
            "thread_id": parent["thread_id"],
            "campaign_id": parent["campaign_id"],
            "message_id": msg.get("message_id", ""),
            "email": parent["email"],
            "date": date,
            "subject": msg["subject"][:400],
            "body": msg["body"][:20000],
            "classification": classification,
            "status": "received",
            "direction": "in",
        },
        key,
    )
    thread = s.get("thread", parent["thread_id"], False) or {
        "id": parent["thread_id"],
        "lead_id": parent["lead_id"],
        "account_id": account_id,
        "assignment": "",
    }
    s.save("thread", {**thread, "status": "Open"})
    if classification in ("bounce", "opt-out"):
        suppress(s, parent["email"], classification)
    elif classification == "reply":
        lead = s.get("lead", parent["lead_id"])
        if lead["stage"] not in ("Meeting", "Won", "Closed"):
            s.save("lead", {**lead, "stage": "Replied"})
    # Cancel later touches immediately, including subsequent campaigns to this address.
    for job in s.db.rows(
        "SELECT id,payload FROM jobs WHERE wid=? AND status='queued' AND action='send'", (s.id,)
    ):
        import json

        payload = json.loads(job["payload"])
        if payload["email"] == parent["email"] and (
            payload["step"] or payload["campaign_id"] == parent["campaign_id"]
        ):
            s.db.execute(
                "UPDATE jobs SET status='skipped',error='Stopped after incoming mail',updated=? WHERE id=?",
                (now(), job["id"]),
            )
    s.audit("Received " + classification, parent["message_id"], "inbox")
    return saved


def connect(job, p):
    from . import providers

    with workspace(job["wid"], False) as s:
        acc = s.get("account", p["account_id"])
        if s.demo:
            return {"simulated": True}
        _, config, refresh = account_config(s, acc["id"])
    if job["action"] == "test_account":
        try:
            result = providers.test_account(config, on_refresh=refresh)
        except Exception:
            with workspace(job["wid"]) as s:
                current = s.get("account", acc["id"])
                if acc["version"] == current["version"]:
                    s.save("account", {**current, "tested": False})
            raise
        patch = {"tested": result["smtp"], "imap": result["imap"]}
    else:
        result = providers.fetch_inbox(config, cursor=acc.get("cursor", ""), on_refresh=refresh)
        patch = {
            "cursor": result["cursor"],
            "last_sync": 0 if result.get("has_more") or result.get("skipped") else now(),
        }
        if result.get("skipped"):
            patch["review_inbox"] = True
    with workspace(job["wid"]) as s:
        current = s.get("account", acc["id"])
        require(acc["version"] == current["version"], "Mailbox changed during this check.")
        if job["action"] == "sync":
            require(
                current.get("cursor", "") == acc.get("cursor", ""), "Another import already finished."
            )
            count = sum(ingest(s, acc["id"], m) is not None for m in result["messages"])
            if result.get("has_more"):
                s.enqueue("sync", {"account_id": acc["id"]}, due=now() + 2)
            result = {
                "imported": count,
                "skipped": result.get("skipped", 0),
                "has_more": result.get("has_more", False),
            }
        s.save("account", {**current, **patch})
        return result
