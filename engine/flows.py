"""A bounded, forward-only workflow language with durable per-company steps."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Request
from pydantic import Field, model_validator

from .auth import Input, authorized
from .store import now, require, workspace

router = APIRouter(prefix="/api")


class Watch(Input):
    lead_id: str
    url: str = Field(max_length=1000, pattern=r"^https://[^\s]+$")
    keywords: list[str] = Field(default_factory=list, max_length=20)
    trigger: Literal["none", "research", "draft"] = "none"
    interval: int = Field(ge=1, le=720, default=24)


@router.post("/watches")
def watch(body: Watch, request: Request):
    with authorized(request) as s:
        s.get("lead", body.lead_id)
        row = s.save("watch", {**body.model_dump(), "next": now() + 3600 * body.interval, "checked": 0})
        return {"id": row["id"], "job": s.enqueue("watch", {"watch_id": row["id"]})}


@router.post("/watches/{identifier}/check")
def check_watch(identifier: str, request: Request):
    with authorized(request) as s:
        s.get("watch", identifier)
        return {"job": s.enqueue("watch", {"watch_id": identifier})}


@router.delete("/watches/{identifier}")
def remove_watch(identifier: str, request: Request):
    with authorized(request) as s:
        s.remove("watch", identifier)
        return {"ok": True}


class Node(Input):
    op: Literal[
        "discover",
        "research",
        "enrich",
        "verify",
        "draft",
        "review",
        "send",
        "analyze",
        "condition",
        "tag",
    ]
    field: Literal["confirmed", "has_email", "has_research", "score", "signal"] = "confirmed"
    threshold: int = Field(default=80, ge=1, le=100)
    otherwise: int = Field(default=0, ge=0, le=25)
    text: str = Field(default="", max_length=1600)
    on_error: Literal["stop", "continue"] = "stop"


class Workflow(Input):
    name: str = Field(min_length=1, max_length=100)
    query: str = Field(default="", max_length=1000)
    tag: str = Field(default="", max_length=80)
    nodes: list[Node] = Field(min_length=1, max_length=25)
    interval: int = Field(ge=0, le=720, default=0)
    limit: int = Field(ge=1, le=30, default=5)
    min_score: int = Field(ge=0, le=100, default=0)

    @model_validator(mode="after")
    def validate_graph(self):
        ops = [n.op for n in self.nodes]
        if "discover" in ops[1:] or (ops[0] == "discover" and not self.query):
            raise ValueError("Discovery belongs at the start and needs a search description.")
        if self.interval and ops[0] != "discover" and not self.tag:
            raise ValueError("Choose a list for scheduled workflows.")
        for i, n in enumerate(self.nodes):
            if n.op == "condition" and n.otherwise and not i + 1 < n.otherwise <= len(ops):
                raise ValueError("A branch must point to a later step or stop.")
            if n.op == "tag" and not (n.text and len(n.text) <= 80):
                raise ValueError("Use a list name of 1–80 characters.")
            if n.op == "send" and "review" not in ops[:i]:
                raise ValueError("Add review before sending.")
        return self


class Run(Input):
    ids: list[str] = Field(default_factory=list, max_length=100)
    preview: bool = False


def plan(s, definition, ids):
    nodes = definition["nodes"]
    auto = nodes[0]["op"] == "discover" and not ids
    if not auto and not ids:
        ids = [lead["id"] for lead in s.all("lead") if definition["tag"] in lead["tags"]][
            : definition["limit"]
        ]
    ids = list(dict.fromkeys(ids))
    for identifier in ids:
        s.get("lead", identifier)
    n = definition["limit"] if auto else len(ids)
    calls = n * sum(node["op"] == "draft" for node in nodes)
    config = s.config(s.settings["model"])
    model = s.settings["model"]
    cost = 0 if model == "template" or not calls else None
    if model != "template" and calls and {"input_per_million", "output_per_million"} <= set(config):
        cost = (
            calls * (1000 * config["input_per_million"] + 250 * config["output_per_million"]) / 1_000_000
        )
    return {
        "ids": ids,
        "auto": auto,
        "count": n,
        "drafts": calls,
        "estimated_usd": cost,
        "operations": [node["op"] for node in nodes if node["op"] != "discover" or auto],
        "enrichment_calls": n
        * len(s.settings["waterfall"])
        * sum(node["op"] == "enrich" for node in nodes),
    }


def schedule_step(s, run, lead_id, position, draft_id=""):
    if position >= len(run["definition"]["nodes"]):
        log(s, run, lead_id, position, "done", "Complete")
        return
    p = {"run_id": run["id"], "lead_id": lead_id, "position": position, "draft_id": draft_id}
    s.enqueue("node", p, dedup=f"node:{run['id']}:{lead_id}:{position}")


def log(s, run, lead_id, position, status, detail, draft_id=""):
    return s.save(
        "log",
        {
            "run_id": run["id"],
            "lead_id": lead_id,
            "position": position,
            "status": status,
            "detail": detail,
            "draft_id": draft_id,
            "flow_id": run["flow_id"],
        },
    )


def start(s, flow, ids, preview=False):
    definition = Workflow.model_validate({k: flow[k] for k in Workflow.model_fields}).model_dump()
    estimate = plan(s, definition, ids)
    if preview:
        return estimate
    require(estimate["count"], "Select companies, choose a populated list or start with discovery.")
    run = s.save("run", {"flow_id": flow["id"], "definition": definition, "estimate": estimate})
    if estimate["auto"]:
        schedule_step(s, run, "", 0)
    else:
        for identifier in estimate["ids"]:
            schedule_step(s, run, identifier, int(definition["nodes"][0]["op"] == "discover"))
    s.audit("Started workflow", flow["name"])
    return {"run_id": run["id"], **estimate}


@router.post("/flows")
def create(body: Workflow, request: Request):
    with authorized(request) as s:
        return s.save(
            "flow", {**body.model_dump(), "next": now() + body.interval * 3600 if body.interval else 0}
        )


@router.put("/flows/{identifier}")
def update(identifier: str, body: Workflow, request: Request):
    with authorized(request) as s:
        s.get("flow", identifier)
        return s.save(
            "flow",
            {
                "id": identifier,
                **body.model_dump(),
                "next": now() + body.interval * 3600 if body.interval else 0,
            },
        )


@router.delete("/flows/{identifier}")
def delete(identifier: str, request: Request):
    with authorized(request) as s:
        s.get("flow", identifier)
        s.remove("flow", identifier)
        s.audit("Removed saved workflow")
        return {"ok": True}


@router.post("/flows/{identifier}/run")
def run_flow(identifier: str, body: Run, request: Request):
    with authorized(request) as s:
        return start(s, s.get("flow", identifier), body.ids, body.preview)


def matches(s, lead, node):
    return {
        "confirmed": lead["verification"] == "confirmed",
        "has_email": bool(lead["email"]),
        "has_research": bool(lead["researched"]),
        "score": (lead["score"] or 0) >= node["threshold"],
        "signal": any(sig["lead_id"] == lead["id"] for sig in s.all("signal")),
    }[node["field"]]


def run_node(wid, p):
    from .operations import HANDLERS

    pos = p["position"]
    identifier = p["lead_id"]
    draft_id = p["draft_id"]
    with workspace(wid, False) as s:
        run = s.get("run", p["run_id"])
        definition = run["definition"]
        node = definition["nodes"][pos]
        op = node["op"]
        if identifier:
            lead = s.get("lead", identifier)
        if op == "discover":
            payload = {
                "query": definition["query"],
                "limit": definition["limit"],
                "tag": definition["tag"],
                "min_score": definition["min_score"],
                "save": True,
            }
        else:
            payload = {"lead_id": identifier, "prompt": node["text"], "threshold": node["threshold"]}
    result = HANDLERS[op](wid, payload) if op in HANDLERS else {}
    with workspace(wid) as s:
        detail = op.capitalize()
        target = pos + 1
        if op == "discover":
            ids = list(dict.fromkeys(result["ids"]))
            log(s, run, "", pos, "done", f"Saved {len(ids)} matches")
            for lead_id in ids:
                schedule_step(s, run, lead_id, target)
            return result
        lead = s.get("lead", identifier)
        if op == "condition":
            if not matches(s, lead, node):
                target = node["otherwise"] - 1 if node["otherwise"] else len(definition["nodes"])
                detail = "Condition false → " + (
                    str(target + 1) if target < len(definition["nodes"]) else "stop"
                )
            else:
                detail = "Condition true"
        if op == "tag":
            s.save("lead", {**lead, "tags": list(dict.fromkeys([*lead["tags"], node["text"]]))})
            detail = "Added to " + node["text"]
        if op == "draft":
            draft_id = result["draft_id"]
        if op in ("review", "send"):
            if not draft_id:
                candidates = [
                    d for d in s.all("draft") if d["lead_id"] == identifier and not d["thread_id"]
                ]
                require(candidates, "Create a draft before the review step.")
                draft_id = candidates[0]["id"]
            message = (
                "Approve this draft to continue"
                if op == "review"
                else "Launch a campaign with this draft to continue"
            )
            log(s, run, identifier, pos, "waiting", message, draft_id)
            return {"waiting": op}
        if op == "analyze":
            messages = [m for m in s.all("message") if m["lead_id"] == identifier]
            sent = sum(m["status"] == "sent" for m in messages)
            replies = sum(m["classification"] == "reply" for m in messages)
            detail = f"{lead['stage']} · {sent} sent · {replies} replies"
        log(s, run, identifier, pos, "done", detail, draft_id)
        schedule_step(s, run, identifier, target, draft_id)
    return result


def resume_waiting(s):
    for item in s.all("log"):
        if item["status"] != "waiting":
            continue
        run = s.get("run", item["run_id"])
        node = run["definition"]["nodes"][item["position"]]
        mail = s.get("draft", item["draft_id"])
        if not mail["approved"]:
            continue
        if node["op"] == "send" and not any(
            m.get("draft_id") == mail["id"]
            and m["status"] == "sent"
            and m["classification"] == "campaign"
            and m["date"] >= run["created"]
            for m in s.all("message")
        ):
            continue
        s.save(
            "log",
            {
                **item,
                "status": "done",
                "detail": "Approved" if node["op"] == "review" else "Delivery recorded",
            },
        )
        schedule_step(s, run, item["lead_id"], item["position"] + 1, item["draft_id"])


def on_failure(s, p, detail):
    run = s.get("run", p["run_id"])
    node = run["definition"]["nodes"][p["position"]]
    log(s, run, p["lead_id"], p["position"], "failed", detail, p["draft_id"])
    if node["on_error"] == "continue" and node["op"] not in ("send", "review", "discover"):
        schedule_step(s, run, p["lead_id"], p["position"] + 1, p["draft_id"])
