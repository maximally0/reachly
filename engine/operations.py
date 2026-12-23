"""Single-purpose job handlers used by interactive actions and saved workflows."""

from __future__ import annotations

import re

from . import demo, sources
from .crm import draft, save_candidate, set_contact
from .store import Problem, digest, dump, now, require, workspace


def discover(wid, p):
    criteria = sources.parse_icp(p["query"])
    with workspace(wid, False) as s:
        provider = "sample" if s.demo else p.get("provider") or s.settings["search"]
        limit = p.get("limit", 10)
        if provider == "sample":
            require(s.demo, "Use a live search source.")
            items = list(demo.directory())
        elif provider == "workspace":
            items = [{**r, "company": r["name"]} for r in s.all("lead")]
        else:
            config = s.config(provider, provider in ("brave", "searxng"))
            items = None
    if items is not None:
        fields = (
            "company",
            "domain",
            "website",
            "country",
            "location",
            "employees",
            "industry",
            "description",
            "source",
        )
        rows = [
            {**{k: item.get(k, "") for k in fields}, **sources.score_lead(item, criteria)}
            for item in items
        ]
        rows = sorted(rows, key=lambda r: -r["score"])[:limit]
    else:
        rows = sources.discover(
            p["query"],
            provider=provider,
            endpoint=config.get("endpoint", ""),
            api_key=config.get("api_key", ""),
            limit=limit,
        )
    with workspace(wid) as s:
        record = s.save("search", {"criteria": criteria, "provider": provider, "results": rows})
        ids = []
        if p.get("save"):
            for row in rows:
                if row.get("score", 0) >= p.get("min_score", 0):
                    ids.append(save_candidate(s, row, p.get("tag", ""))[0]["id"])
        return {"search_id": record["id"], "count": len(rows), "ids": ids}


def add_signal(s, lead_id, signal):
    key = digest(dump([lead_id, signal["url"], signal["title"]]))
    if s.find("signal", key):
        return False
    s.save("signal", {**signal, "lead_id": lead_id}, key)
    return True


def research(wid, p):
    with workspace(wid, False) as s:
        lead = s.get("lead", p["lead_id"])
        if not p.get("refresh") and lead["researched"] > now() - 86400:
            return {"cached": True}
    result = demo.research(lead) if s.demo else sources.research(lead["website"])
    with workspace(wid) as s:
        row = s.get("lead", lead["id"])
        patch = {
            "sources": result["sources"],
            "contacts": result["contacts"],
            "confidence": result["confidence"],
            "researched": now() if result["sources"] else 0,
        }
        evidence = next((r["url"] for r in result["sources"]), lead["website"])
        if (
            row["name"] == row["domain"]
            and result.get("company")
            and row["provenance"].get("name") != "Edited by owner"
        ):
            patch["name"] = result["company"][:180]
            row["provenance"]["name"] = evidence
        for field in ("description", "industry", "services", "positioning"):
            if result.get(field) and row["provenance"].get(field) != "Edited by owner":
                patch[field] = result[field]
                row["provenance"][field] = result.get("provenance", {}).get(field, evidence)
        if row["stage"] == "New" and result["sources"]:
            patch["stage"] = "Research"
        s.save("lead", {**row, **patch})
        for signal in result["signals"]:
            add_signal(s, row["id"], signal)
        return {"sources": len(result["sources"]), "contacts": len(result["contacts"])}


def verify(wid, p):
    with workspace(wid, False) as s:
        lead = s.get("lead", p["lead_id"])
        require(lead["email"], "No address available to check.")
        config = s.config("reacher")
        require(not s.find("suppression", lead["email"]), "Suppressed addresses cannot be checked.")
    result = (
        demo.verification(lead)
        if s.demo
        else sources.verify(
            lead["email"], endpoint=config.get("endpoint", ""), api_key=config.get("api_key", "")
        )
    )
    with workspace(wid) as s:
        row = s.get("lead", lead["id"])
        require(row["email"] == lead["email"], "Address changed during the check. Verify again.")
        s.save("verification", {**result, "lead_id": row["id"], "email": row["email"]})
        s.save(
            "lead",
            {
                **row,
                "verification": result["status"],
                "verified_email": row["email"],
                "verified_at": now(),
            },
        )
        return {"status": result["status"]}


def enrich(wid, p):
    with workspace(wid, False) as s:
        lead = s.get("lead", p["lead_id"])
        waterfall = ("website",) if s.demo else s.settings["waterfall"]
        threshold = p.get("threshold") or s.settings["threshold"]
    best = None
    errors = []
    blocked = False
    for provider in waterfall:
        identity = digest(dump([lead["domain"], lead["contact"], provider]))
        with workspace(wid, False) as s:
            config = s.config(provider, provider != "website")
            cached = s.find("cache", identity)
            cached = (
                bool(cached and cached["updated"] >= now() - 7 * 86400 and not p.get("refresh"))
                and cached
            )
        result = {}
        error = ""
        try:
            if cached:
                result = cached["result"]
            elif s.demo or (
                provider == "website" and lead["researched"] > now() - 86400 and lead["contacts"]
            ):
                options = demo.research(lead)["contacts"] if s.demo else lead["contacts"]
                if lead["contact"]:
                    options = [o for o in options if o["name"].casefold() == lead["contact"].casefold()]
                result = {
                    "provider": provider,
                    "credits": 0,
                    **(max(options, key=lambda o: o["confidence"]) if options else {}),
                }
            else:
                result = sources.enrich(
                    lead["domain"], provider, api_key=config.get("api_key", ""), name=lead["contact"]
                )
        except sources.SourceError as exc:
            errors.append(exc)
            error = str(exc)
            blocked = getattr(exc, "blocked", False)
        with workspace(wid) as s:
            if not error and not cached:
                old = s.find("cache", identity) or {}
                s.save("cache", {**old, "result": result}, identity)
            credits = 0 if cached else result.get("credits")
            cost = (
                0
                if credits == 0
                else credits * config["credit_cost"]
                if credits and config.get("credit_cost") is not None
                else None
            )
            s.save(
                "enrichment",
                {
                    "lead_id": lead["id"],
                    "provider": provider,
                    "cached": bool(cached),
                    "error": error,
                    "confidence": result.get("confidence", 0),
                    "source": result.get("source", ""),
                    "email": result.get("email", ""),
                    "credits": credits,
                    "cost_usd": cost,
                },
            )
            if not cached:
                s.save(
                    "usage",
                    {"lead_id": lead["id"], "provider": provider, "credits": credits, "cost_usd": cost},
                )
            if (
                result.get("blocked")
                or blocked
                or (result.get("email") and s.find("suppression", result["email"].lower()))
            ):
                blocked = True
                break
            if result.get("email") and (not best or result["confidence"] > best["confidence"]):
                best = result
                if result["confidence"] >= threshold:
                    break
    if blocked:
        raise Problem("Enrichment stopped because this contact is restricted.")
    if not best:
        if errors:
            raise errors[-1]
        return {"matched": False}
    with workspace(wid) as s:
        row = s.get("lead", lead["id"])
        candidate = {
            "email": best["email"].lower(),
            "name": best.get("name", ""),
            "role": best.get("role", ""),
            "source": best.get("source", ""),
            "confidence": best["confidence"],
        }
        if not any(c["email"] == candidate["email"] for c in row["contacts"]):
            row["contacts"].append(candidate)
        apply = (
            not row["email"]
            and best["confidence"] >= threshold
            and row["contact"] == lead["contact"]
            and (not row["contact"] or row["contact"].casefold() == candidate["name"].casefold())
            and not s.find("suppression", candidate["email"])
            and not any(r["email"] == candidate["email"] for r in s.all("lead"))
        )
        if apply:
            for field in ("email", "contact", "role"):
                row["provenance"][field] = candidate["source"] or best["provider"]
            set_contact(
                s,
                row,
                email=candidate["email"],
                contact=candidate["name"] or row["contact"],
                role=candidate["role"] or row["role"],
            )
        else:
            s.save("lead", row)
        return {"matched": True, "applied": apply, "confidence": best["confidence"]}


def template(lead, settings, reply="", prompt=""):
    greeting = "Hi " + (lead["contact"].split()[0] if lead["contact"] else "there") + ","
    service = next(iter(lead["services"]), lead["industry"])
    fact = " ".join(lead["description"].split())[:360].rstrip(".")
    if reply:
        body = (
            f"{greeting}\n\nThanks for getting back to me. What would be most helpful for me to clarify?"
        )
        subject = "Re: " + lead["name"]
    elif prompt and re.search(r"\{(name|first|service|offer|company)\}", prompt):
        body = prompt
        for token, value in {
            "name": lead["contact"],
            "first": lead["contact"].split(" ")[0] or "there",
            "company": lead["name"],
            "service": service,
            "offer": settings["offer"],
        }.items():
            body = body.replace("{" + token + "}", value)
        subject = "A question for " + lead["name"]
    else:
        subject = "A question about " + service[:120] if service else "A question for " + lead["name"]
        opener = (
            f"I’m reaching out about {service} at {lead['name']}."
            if service
            else f"I came across this description of {lead['name']}: “{fact}”."
            if fact
            else f"I have a question for the team at {lead['name']}."
        )
        offer = settings["offer"] or "I’m curious how your team approaches new client conversations."
        body = f"{greeting}\n\n{opener} {offer}\n\nWould it be useful if I sent a short example?"
    return {
        "subject": subject,
        "body": body,
        "reason": "Local template using contact, company and service fields. No model called.",
        "provider": "template",
        "model": "",
        "input_tokens": 0,
        "output_tokens": 0,
        "cost_usd": 0,
        "estimated": False,
    }


def personalize(wid, p):
    from . import providers

    with workspace(wid, False) as s:
        lead = s.get("lead", p["lead_id"])
        require(
            not lead["email"] or not s.find("suppression", lead["email"]), "This address has opted out."
        )
        model = "template" if s.demo else s.settings["model"]
        prompt = p.get("prompt") or s.settings["prompt"]
        context = {
            **lead,
            "signals": [sig["title"] for sig in s.all("signal") if sig["lead_id"] == lead["id"]][:4],
        }
        reply = ""
        thread = p.get("thread_id", "")
        if thread:
            incoming = [
                m for m in s.all("message") if m["thread_id"] == thread and m["direction"] == "in"
            ]
            require(incoming, "No incoming message found.")
            reply = max(incoming, key=lambda m: m["date"])["body"]
        config = s.config(model, model != "template")
    if model == "template":
        text = template(lead, s.settings, reply, prompt)
    else:
        text = providers.generate(
            config, context, prompt + "\nOur offer: " + s.settings["offer"], reply_to=reply
        )
    with workspace(wid) as s:
        current = s.get("lead", lead["id"])
        require(current["email"] == lead["email"], "Contact changed. Generate a new draft.")
        mail = draft(
            s,
            current,
            text["subject"],
            text["body"],
            text["reason"],
            text["provider"],
            thread,
            model=text["model"],
            prompt=prompt,
            context={
                "description": lead["description"],
                "services": lead["services"],
                "source": lead["source"],
            },
        )
        s.save(
            "usage",
            {
                "lead_id": lead["id"],
                "draft_id": mail["id"],
                **{
                    k: text.get(k)
                    for k in (
                        "provider",
                        "model",
                        "input_tokens",
                        "output_tokens",
                        "cost_usd",
                        "estimated",
                    )
                },
            },
        )
        return {"draft_id": mail["id"]}


def watch(wid, p):
    with workspace(wid, False) as s:
        item = s.get("watch", p["watch_id"])
        lead = s.get("lead", item["lead_id"])
    results = (
        [demo.signal(lead)] if s.demo else sources.watch(item["url"], keywords=item["keywords"] or None)
    )
    with workspace(wid) as s:
        watch = s.get("watch", item["id"])
        added = sum(add_signal(s, lead["id"], r) for r in results)
        s.save("watch", {**watch, "checked": now()})
        if added and item["trigger"] in ("research", "draft"):
            s.enqueue(item["trigger"], {"lead_id": lead["id"], "refresh": True})
        return {"signals": added}


HANDLERS = {
    "discover": discover,
    "research": research,
    "enrich": enrich,
    "verify": verify,
    "draft": personalize,
    "watch": watch,
}
