"""Run with python -m examples.client. Writes are confined to demo workspaces."""

from __future__ import annotations

import json

from engine.sdk import Reachly, ReachlyError


def main() -> None:
    api = Reachly()
    scope = api.scope()
    print(json.dumps({"workspace": scope, "summary": api.summary()}, indent=2))
    if not scope["demo"] or scope["scope"] != "prepare":
        print("This example prepares records only with a demo workspace and a prepare key.")
        return

    def result(job_id: str) -> dict:
        job = api.wait(job_id, timeout=30)
        if job["status"] != "done":
            raise ReachlyError(f"Check job {job_id} in the workspace.")
        return job["result"]

    job = api.discover("US immigration law firms handling O-1 visas", provider="sample", limit=3)
    search = api.get("search", result(job["job"])["search_id"])
    if not search["results"]:
        print("No matching companies.")
        return
    domain = search["results"][0]["domain"]
    record = api.save_results(search["id"], [domain], tag="SDK walkthrough")
    lead_id = record["ids"][0]
    result(api.run("research", [lead_id])["jobs"][0])
    draft_id = result(api.run("draft", [lead_id])["jobs"][0])["draft_id"]
    draft = api.get("draft", draft_id)
    print(json.dumps({"demo": True, "draft_id": draft["id"], "approved": draft["approved"]}, indent=2))
    print("Open the draft in Reachly to review it.")


if __name__ == "__main__":
    try:
        main()
    except ReachlyError as error:
        raise SystemExit(str(error)) from None
