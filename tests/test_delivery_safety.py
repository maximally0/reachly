"""Offline checks for the boundary between owner approval, worker reservation and delivery.

All HTTP calls are routed in-process. Accounts, recipients and credentials are fixtures.
No worker thread runs. Every clock change, claim and provider response is explicit.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from engine import auth, campaigns, crm, delivery, providers, settings, store, worker
from engine.app import app
from engine.providers import _net, mail
from engine.store import transaction, workspace

BASE = "https://reachly.test"
T0 = int(datetime(2026, 5, 3, 18, 29, tzinfo=UTC).timestamp())  # 23:59 in Kolkata
type Data = dict[str, Any]


@dataclass
class Lab:
    client: TestClient
    wid: str = ""
    at: int = T0
    account: str = ""
    lead: str = ""
    draft: str = ""
    handoffs: list[Data] = field(default_factory=list)
    failure: Exception | None = None

    def now(self) -> int:
        return self.at

    def request(self, path: str, *, method: str = "post", **body: Any) -> Data:
        response = self.client.request(method, "/api/" + path, json=body)
        assert response.status_code == 200, response.text
        return response.json()

    def owner(self, slug: str) -> tuple[str, str]:
        with transaction() as db:
            space = auth.create(db, slug, "Fixture workspace", hashed="offline-only")
            space.update(sender="Morgan", address="Fixture office")
            # Time jumps one day when testing follow-ups.
            return space.id, auth.issue(db, space.id, ttl=2 * 86400)

    def job(self, identifier: str) -> Data:
        return self.client.get("/api/jobs/" + identifier).raise_for_status().json()

    def run(self, action: str, *, status: str = "done") -> Data:
        job = worker.claim()
        assert job and job["action"] == action, job
        assert worker.run_job(job)
        result = self.job(job["id"])
        assert result["status"] == status, result
        return result

    def add_mailbox(self, alias: str = "one") -> str:
        result = self.request(
            "accounts",
            provider="smtp",
            email=alias + "@example.org",
            name="Test " + alias,
            smtp_host="smtp.mail.example",
            imap_host="imap.mail.example",
            password="offline-credential-" + alias,
        )
        assert self.run("test_account")["id"] == result["job"]
        return result["id"]

    def prospect(self, name: str = "ordinary") -> tuple[str, str]:
        entry = crm.Lead(
            name=name,
            domain=name + ".example",
            email="contact@" + name + ".example",
            basis="Authorized test fixture",
        )
        with workspace(self.wid) as s:
            lead, _ = crm.create_lead(
                s, entry, verification="confirmed", verified_email=entry.email, verified_at=self.at
            )
            draft = crm.draft(
                s, lead, "Meeting options", "Can I share an example?", "Fixture", "template"
            )
        self.request(
            "drafts/" + draft["id"],
            method="put",
            subject=draft["subject"],
            body=draft["body"],
            revision=1,
            approve=True,
        )
        return lead["id"], draft["id"]

    def campaign(
        self,
        *,
        account: str = "",
        draft: str = "",
        timezone: str = "UTC",
        followup: bool = False,
        launch: bool = True,
    ) -> Data:
        result = self.request(
            "campaigns",
            account_id=account or self.account,
            draft_ids=[draft or self.draft],
            name="Offline campaign",
            timezone=timezone,
            steps=[{"body": "Following up", "delay_days": 1}] if followup else [],
        )
        if not launch:
            return result["campaign"]
        assert result["review"]["ready"], result["review"]
        return self.request(
            "campaigns/" + result["campaign"]["id"] + "/launch",
            confirm="SEND 1",
            signature=result["review"]["signature"],
        )

    def handoff(self, config: Data, to: str, subject: str, body: str, **options: Any) -> None:
        # Observe the reservation from a separate transaction before reporting relay acceptance.
        with workspace(self.wid, False) as s:
            message = next(m for m in s.all("message") if m["message_id"] == options["message_id"])
            row = s.db.one(
                "SELECT identity FROM records WHERE wid=? AND kind='message' AND id=?",
                (self.wid, message["id"]),
            )
            job = s.db.one("SELECT status FROM jobs WHERE wid=? AND id=?", (self.wid, row["identity"]))
        self.handoffs.append(
            dict(
                sender=config["email"],
                to=to,
                message=message,
                reservation=job["status"],
                reference=options["in_reply_to"],
                link=options["unsubscribe_url"],
            )
        )
        if self.failure is not None:
            raise self.failure

    def inbound(self, outgoing: Data, classification: str = "reply", *, offset: int = 0) -> Data:
        item = outgoing["message"]
        with workspace(self.wid) as s:
            result = delivery.ingest(
                s,
                item["account_id"],
                {
                    "email": item["email"],
                    "subject": "Re: " + item["subject"],
                    "body": "Test response",
                    "classification": classification,
                    "date": datetime.fromtimestamp(self.at + offset, UTC).isoformat(),
                    "message_id": "<" + store.uid() + "@sender.example>",
                    "in_reply_to": item["message_id"],
                },
            )
        assert result
        return result

    def respond(self, incoming: Data) -> str:
        return self.request(
            "threads/" + incoming["thread_id"] + "/reply",
            confirm="REPLY",
            message_id=incoming["id"],
            subject="Re: Meeting options",
            body="Thank you.",
        )["job"]

    def synced(self) -> None:
        with workspace(self.wid) as s:
            for row in s.all("account"):
                s.save("account", {**row, "last_sync": self.at, "last_poll": self.at})


@pytest.fixture
def lab(tmp_path, monkeypatch):
    for name in tuple(os.environ):
        if name.startswith("REACHLY_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("REACHLY_DATA", str(tmp_path))
    monkeypatch.setenv("REACHLY_ORIGIN", BASE)
    monkeypatch.setenv("REACHLY_WORKER", "separate")
    monkeypatch.setenv("REACHLY_SETUP_CODE", "unused-in-process-fixture")

    def forbidden(*args, **kwargs):
        pytest.fail("Unexpected provider invocation")

    monkeypatch.setattr(_net, "connect", forbidden)
    for name in ("generate", "fetch_inbox", "oauth_start", "oauth_exchange"):
        monkeypatch.setattr(providers, name, forbidden)
    monkeypatch.setattr(providers, "test_account", lambda config, **kwargs: {"smtp": True, "imap": True})
    with TestClient(app, base_url=BASE, headers={"X-Reachly": "1"}, follow_redirects=False) as client:
        box = Lab(client)
        monkeypatch.setattr(providers, "send_email", box.handoff)
        for module in (store, auth, worker, settings, campaigns, delivery, crm):
            monkeypatch.setattr(module, "now", box.now)
        box.wid, owner = box.owner("one")
        client.cookies.set(auth.cookie(), owner)
        box.account = box.add_mailbox()
        box.lead, box.draft = box.prospect()
        yield box


@pytest.mark.parametrize("limit", ["workspace", "account"])
def test_daily_caps_use_workspace_midnight_even_for_campaigns_in_other_zones(lab, limit):
    with workspace(lab.wid) as s:
        if limit == "workspace":
            s.update(daily_limit=1)
        else:
            s.save("account", {**s.get("account", lab.account), "daily_limit": 1})
    lab.campaign()
    lab.run("send")
    lab.at += 120  # Local campaign midnight passed, workspace midnight did not.
    _, draft = lab.prospect("another")
    lab.campaign(draft=draft, timezone="Asia/Kolkata")
    wait = lab.run("send", status="queued")
    assert wait["due"] == int(datetime(2026, 5, 4, tzinfo=UTC).timestamp())
    assert len(lab.handoffs) == 1
    lab.at = wait["due"]
    assert lab.run("send")["id"] == wait["id"]
    assert len(lab.handoffs) == 2


def test_mailbox_spacing_spans_midnight(lab):
    lab.at = int(datetime(2026, 5, 3, 23, 59, 55, tzinfo=UTC).timestamp())
    lab.campaign()
    lab.run("send")
    lab.at += 10
    _, draft = lab.prospect("other")
    lab.campaign(draft=draft)
    wait = lab.run("send", status="queued")
    assert wait["due"] >= lab.at + 20
    assert len(lab.handoffs) == 1


def test_reused_draft_keeps_inbound_threads_and_manual_replies_on_the_right_account(lab):
    other = lab.add_mailbox("two")
    lab.campaign()
    lab.run("send")
    lab.campaign(account=other)
    lab.run("send")
    lab.at += 60
    first, second = map(lab.inbound, lab.handoffs)
    assert first["thread_id"] != second["thread_id"]
    reply = lab.respond(second)
    assert lab.run("reply")["id"] == reply
    assert lab.handoffs[-1]["sender"] == "two@example.org"
    assert lab.handoffs[-1]["reference"] == second["message_id"]
    assert lab.handoffs[-1]["message"]["thread_id"] == second["thread_id"]


def test_followup_preserves_original_thread_and_message_id(lab):
    lab.campaign(followup=True)
    lab.run("send")
    lab.at += 86400
    lab.synced()
    lab.run("send")
    first, followup = lab.handoffs
    assert first["message"]["thread_id"] == followup["message"]["thread_id"]
    assert first["message"]["message_id"] == followup["reference"]
    assert followup["message"]["body"].startswith("Following up")


def test_reply_between_claim_and_reservation_also_stops_other_campaign_followup(lab):
    lab.campaign()
    lab.run("send")
    lab.at += 60
    lab.campaign(followup=True)
    lab.run("send")
    lab.at += 86400
    lab.synced()
    claimed = worker.claim()
    assert claimed and claimed["action"] == "send"
    lab.inbound(lab.handoffs[0])
    worker.run_job(claimed)
    assert len(lab.handoffs) == 2
    assert lab.job(claimed["id"])["status"] == "skipped"


def test_stopped_campaign_cannot_deliver_a_queued_test(lab):
    campaign = lab.campaign(launch=False)
    route = "campaigns/" + campaign["id"]
    job = lab.request(route + "/test", confirm="TEST")["job"]
    lab.request(route + "/stop", confirm="STOP")
    worker.run_job(worker.claim())
    assert not lab.handoffs
    assert lab.job(job)["status"] in ("skipped", "failed")
    assert lab.client.post("/api/" + route + "/test", json={"confirm": "TEST"}).status_code in (400, 409)


@pytest.mark.parametrize("scope", ["read", "prepare"])
def test_campaign_preflight_and_sender_details_are_owner_only(lab, scope):
    campaign = lab.campaign(launch=False)
    token = lab.request("keys", label="Fixture", scope=scope)["token"]
    url = "/api/campaigns/" + campaign["id"] + "/review"
    assert lab.client.get(url).raise_for_status().json()["ready"]
    denied = lab.client.get(url, headers={"Authorization": "Bearer " + token})
    assert denied.status_code == 403
    assert "Fixture office" not in denied.text


@pytest.mark.parametrize("kind", ["test_send", "reply"])
def test_replacing_mailbox_before_a_claimed_job_runs_requires_fresh_confirmation(lab, kind):
    campaign = lab.campaign(launch=kind == "reply")
    route = "campaigns/" + campaign["id"]
    if kind == "test_send":
        trigger = lab.request(route + "/test", confirm="TEST")["job"]
    else:
        lab.run("send")
        lab.at += 60
        lab.request(route + "/stop", confirm="STOP")
        trigger = lab.respond(lab.inbound(lab.handoffs[0]))
    pending = worker.claim()
    assert pending["id"] == trigger
    count = len(lab.handoffs)
    with workspace(lab.wid, False) as s:
        old, _, stale_refresh = settings.account_config(s, lab.account)
    assert lab.add_mailbox() == lab.account
    stale_refresh("discard-old-refresh-token")
    with workspace(lab.wid, False) as s:
        new, config, _ = settings.account_config(s, lab.account)
        assert new["tested"] and old["version"] != new["version"]
        assert config.get("refresh_token") != "discard-old-refresh-token"
    worker.run_job(pending)
    assert len(lab.handoffs) == count
    assert lab.job(trigger)["status"] in ("skipped", "failed")


def test_legacy_cross_account_thread_is_rejected_before_queueing_and_before_reservation(lab):
    other = lab.add_mailbox("two")
    lab.campaign()
    lab.run("send")
    lab.at += 60
    incoming = lab.inbound(lab.handoffs[0])
    job_id = lab.respond(incoming)
    with workspace(lab.wid) as s:
        thread = s.get("thread", incoming["thread_id"])
        s.save("thread", {**thread, "account_id": other})
    denied = lab.client.post(
        "/api/threads/" + incoming["thread_id"] + "/reply",
        json={
            "message_id": incoming["id"],
            "subject": "Re: Meeting options",
            "body": "Different response.",
            "confirm": "REPLY",
        },
    )
    assert denied.status_code == 400
    assert lab.run("reply", status="failed")["id"] == job_id
    assert len(lab.handoffs) == 1


def test_authorization_and_unsubscribe_are_scoped_to_the_owning_workspace(lab):
    campaign = lab.campaign()
    job = lab.run("send")
    event = lab.handoffs[0]
    assert event["link"].startswith(BASE + "/unsubscribe/")
    second, other_token = lab.owner("two")
    lab.client.cookies.set(auth.cookie(), other_token)
    assert lab.client.get("/api/scope").json()["id"] == second
    for path in ["jobs/" + job["id"], "campaigns/" + campaign["id"] + "/review"]:
        assert lab.client.get("/api/" + path).status_code == 404
    for path, decision in (
        ("campaigns/" + campaign["id"] + "/stop", {"confirm": "STOP"}),
        ("accounts/" + lab.account + "/test", {}),
        ("run/draft", {"ids": [lab.lead]}),
        (
            "messages/" + event["message"]["id"] + "/record",
            {"body": "Offline", "classification": "reply"},
        ),
    ):
        assert lab.client.post("/api/" + path, json=decision).status_code == 404
    assert lab.client.delete("/api/accounts/" + lab.account).status_code == 404
    with workspace(second) as s:
        email = event["to"]
        crm.create_lead(s, crm.Lead(name="Tenant two", domain="ordinary.example", email=email))
        assert not s.config("mail-" + lab.account)
    # A mail scanner GET cannot unsubscribe. The signed-in browser may belong to another workspace.
    assert lab.client.get(event["link"]).status_code == 200
    with workspace(lab.wid, False) as s:
        assert s.find("suppression", email) is None
    for _ in range(2):
        assert lab.client.post(event["link"]).status_code == 200
    with workspace(lab.wid, False) as s:
        assert s.find("suppression", email)
        assert len(s.all("suppression")) == 1
    with workspace(second, False) as s:
        assert not s.find("suppression", email)
        assert not s.all("message") and not s.all("account")
        assert not s.jobs()


@pytest.mark.parametrize("outcome", ["failed", "uncertain", "interrupted"])
def test_smtp_handoff_is_durable_and_never_retried_on_outbound_failure(lab, outcome):
    lab.campaign(followup=True)
    if outcome == "interrupted":
        lab.failure = RuntimeError("Fixture transport interruption")
        expected = "uncertain"
    else:
        lab.failure = providers.ProviderError(
            "Fixture relay unavailable", retryable=True, uncertain=outcome == "uncertain"
        )
        expected = outcome
    result = lab.run("send", status=expected)
    assert len(lab.handoffs) == 1
    event = lab.handoffs[0]
    assert event["reservation"] == "sending" and event["message"]["status"] == "pending"
    with workspace(lab.wid, False) as s:
        saved = s.find("message", result["id"])
        assert saved["message_id"] == event["message"]["message_id"]
        assert saved["status"] == expected
        assert len(s.all("message")) == 1
    lab.at += 86400
    lab.synced()
    worker.maintain()
    assert worker.claim() is None
    assert lab.job(result["id"])["status"] == expected


def test_stale_worker_callback_cannot_overwrite_an_accepted_delivery(lab):
    lab.campaign()
    claimed = worker.claim()
    assert worker.run_job(claimed)
    before = lab.job(claimed["id"])
    assert before["status"] == "done" and before["result"]["message"] == lab.handoffs[0]["message"]["id"]
    worker.run_job(claimed)
    assert len(lab.handoffs) == 1
    assert lab.job(claimed["id"]) == before


def test_expired_reservation_keeps_the_original_message_id_without_requeue(lab):
    import json

    lab.campaign(followup=True)
    job = worker.claim()
    with workspace(lab.wid) as s:
        reserved, _, _ = delivery.prepare(s, job, json.loads(job["payload"]))
    lab.at += 601
    lab.synced()
    worker.maintain()
    assert worker.claim() is None
    assert lab.job(job["id"])["status"] == "uncertain"
    with workspace(lab.wid, False) as s:
        record = s.find("message", job["id"])
        assert record["status"] == "uncertain" and record["message_id"] == reserved["message_id"]
    assert not lab.handoffs


def test_optout_while_a_manual_response_is_waiting_blocks_delivery(lab):
    lab.campaign()
    lab.run("send")
    lab.at += 60
    request = lab.inbound(lab.handoffs[0])
    reply_id = lab.respond(request)
    claimed = worker.claim()
    assert claimed["id"] == reply_id
    lab.inbound(lab.handoffs[0], "opt-out")
    assert worker.run_job(claimed)
    assert lab.job(reply_id)["status"] == "skipped"
    assert len(lab.handoffs) == 1


@pytest.mark.parametrize("claimed", [False, True])
def test_incoming_stops_preapproved_first_touch_in_another_campaign(lab, claimed):
    lab.campaign()
    lab.run("send")
    lab.at += 60
    lab.campaign()
    with workspace(lab.wid, False) as s:
        pending = next(j for j in s.jobs() if j["status"] == "queued" and j["action"] == "send")
    job = worker.claim() if claimed else None
    lab.inbound(lab.handoffs[0])
    if job:
        worker.run_job(job)
    assert lab.job(pending["id"])["status"] == "skipped"
    assert len(lab.handoffs) == 1
    # The owner can explicitly review a new campaign with the reply already visible.
    lab.at += 60
    lab.campaign()
    lab.run("send")
    assert len(lab.handoffs) == 2


@pytest.mark.parametrize("skew", [-3600, 3600])
def test_directly_linked_optout_survives_sender_clock_skew(lab, skew):
    lab.campaign(followup=True)
    lab.run("send")
    incoming = lab.inbound(lab.handoffs[0], "opt-out", offset=skew)
    assert incoming["date"] == lab.at
    with workspace(lab.wid, False) as s:
        assert s.find("suppression", incoming["email"])
        assert not any(j["status"] == "queued" and j["action"] == "send" for j in s.jobs())


def test_idna_recipient_identity_is_consistent_from_import_through_suppression(lab):
    unicode_email = "lead@straße.example.org"
    ascii_email = "lead@xn--strae-oqa.example.org"
    assert settings.address(unicode_email) == mail.address(unicode_email) == ascii_email
    assert _net.hostname("smtp.straße.example.org") == "smtp.xn--strae-oqa.example.org"
    first = lab.request("leads", name="Example", domain="one.example", email=unicode_email)
    assert first["lead"]["email"] == ascii_email
    duplicate = lab.request("leads", name="Other", domain="two.example", email=ascii_email)
    assert not duplicate["added"] and duplicate["lead"]["id"] == first["lead"]["id"]
    lab.request("suppressions", email=unicode_email)
    with workspace(lab.wid) as s:
        assert s.find("suppression", ascii_email)
        assert not s.find("suppression", "lead@strasse.example.org")
        assert (
            crm.set_contact(s, s.get("lead", lab.lead), email="a@straße.example.org")["email"]
            == "a@xn--strae-oqa.example.org"
        )


def test_oauth_consent_is_bound_to_original_workspace_session_and_consumed_once(lab, monkeypatch):
    exchanges = []

    def start(config, redirect):
        assert redirect == BASE + "/api/oauth/callback"
        return {
            "url": "https://login.example/fixture",
            "state": "test-state",
            "verifier": "private-verifier",
        }

    def exchange(config, redirect, code, verifier):
        assert code == "offline-code" and verifier == "private-verifier"
        exchanges.append(config["email"])
        return {"refresh_token": "private-refresh"}

    monkeypatch.setattr(providers, "oauth_start", start)
    monkeypatch.setattr(providers, "oauth_exchange", exchange)
    owner_cookie = lab.client.cookies.get(auth.cookie())
    start_result = lab.request(
        "accounts",
        provider="google",
        name="Workspace",
        email="fixture@example.org",
        client_id="offline-client",
        client_secret="private-client-secret",
    )
    assert start_result == {"url": "https://login.example/fixture"}
    route = "/api/oauth/callback?state=test-state&code=offline-code"
    _, other_workspace = lab.owner("other")
    with transaction() as db:
        other_session = auth.issue(db, lab.wid)
    for wrong in (other_workspace, other_session):
        lab.client.cookies.set(auth.cookie(), wrong)
        assert lab.client.get(route).status_code == 400
        assert not exchanges
    lab.client.cookies.set(auth.cookie(), owner_cookie)
    assert lab.client.get(route).status_code == 303
    assert lab.client.get(route).status_code == 400
    assert exchanges == ["fixture@example.org"]
    lab.run("test_account")
    for route in ("/api/state", "/api/export"):
        assert "private-" not in lab.client.get(route).raise_for_status().text
    assert b"private-" not in store.dbpath().read_bytes()


def test_stale_imap_page_cannot_modify_replaced_mailbox(lab, monkeypatch):
    def stale_page(config, **options):
        with workspace(lab.wid) as s:
            settings.save_account(s, {**config, "password": "changed-offline-secret"})
        return {"cursor": "1:70", "messages": [], "has_more": False, "skipped": 0}

    monkeypatch.setattr(providers, "fetch_inbox", stale_page)
    lab.request("accounts/" + lab.account + "/sync")
    lab.run("sync", status="failed")
    lab.run("test_account")
    with workspace(lab.wid, False) as s:
        current = s.get("account", lab.account)
        assert not current.get("cursor") and not current["last_sync"]


def test_skipped_mime_needs_review_before_followups_even_after_a_clean_sync(lab, monkeypatch):
    pages = iter(
        [
            {"cursor": "1:23", "messages": [], "has_more": False, "skipped": 1},
            {"cursor": "1:24", "messages": [], "has_more": False, "skipped": 0},
        ]
    )
    monkeypatch.setattr(providers, "fetch_inbox", lambda *a, **k: next(pages))
    lab.campaign(followup=True)
    lab.run("send")
    lab.at += 86400 - 60
    for _ in range(2):
        lab.request("accounts/" + lab.account + "/sync")
        lab.run("sync")
    with workspace(lab.wid, False) as s:
        mailbox = s.get("account", lab.account)
        assert mailbox["last_sync"] == lab.at and mailbox["review_inbox"]
    lab.at += 60
    lab.run("send", status="failed")
    assert len(lab.handoffs) == 1


def test_recipient_page_has_no_address_scripts_or_token(lab):
    lab.campaign()
    lab.run("send")
    event = lab.handoffs[0]
    link = event["link"]
    before = lab.client.get(link)
    assert 'method="post"' in before.text and before.status_code == 200
    assert "style-src 'sha256-" in before.headers["content-security-policy"]
    assert "noindex" in before.headers["x-robots-tag"]
    done = lab.client.post(link, data={"List-Unsubscribe": "One-Click"})
    assert done.status_code == 200 and "unsubscribed" in done.text
    for response in (before, done):
        assert event["to"] not in response.text and link.split("/")[-1] not in response.text
        assert "<script" not in response.text and "<img" not in response.text
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["referrer-policy"] == "no-referrer"
    assert lab.client.post(link + "-invalid").status_code == 404
