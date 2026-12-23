"""Fictional records. Reserved .example domains never go to a provider."""

from datetime import UTC, datetime

from .crm import Lead, create_lead, draft, signature
from .store import now

ICP = "US immigration law firms with 5–30 employees focused on O-1 and EB-1A visas"
CATALOG = [
    (
        "Amara Law Group",
        "amara-law",
        "Priya Raman",
        "Brooklyn, NY",
        18,
        "O-1 and EB-1A petitions for founders",
        "confirmed",
    ),
    (
        "Ridgeway Immigration",
        "ridgeway",
        "Alex Chen",
        "Austin, TX",
        24,
        "EB-1A filings for research scientists",
        "confirmed",
    ),
    (
        "Kestrel Legal Partners",
        "kestrel",
        "Theo Lin",
        "Seattle, WA",
        12,
        "O-1 petitions for independent artists",
        "unknown",
    ),
    (
        "Bowen & Hale",
        "bowen-hale",
        "Fiona Hale",
        "San Francisco, CA",
        9,
        "O-1 petitions for startup teams",
        "confirmed",
    ),
    (
        "Northline Visa Counsel",
        "northline",
        "Louise Cho",
        "Chicago, IL",
        16,
        "L-1 transfers for mid-market employers",
        "invalid",
    ),
    (
        "Harbor & Pine Legal",
        "harborpine",
        "Cam Yu",
        "Boston, MA",
        11,
        "EB-1A evidence reviews for engineers",
        "confirmed",
    ),
    (
        "Larkin & Moss",
        "larkinmoss",
        "Jules Moss",
        "Miami, FL",
        20,
        "O-1 and EB-1A evidence reviews",
        "risky",
    ),
    (
        "Calder Immigration Law",
        "calder",
        "Fran Cruz",
        "Denver, CO",
        8,
        "O-1 and EB-1A filings for designers",
        "confirmed",
    ),
    (
        "Park Avenue Counsel",
        "parkave",
        "Sam Rivers",
        "New York, NY",
        26,
        "O-1 and EB-1A petitions for researchers",
        "confirmed",
    ),
    (
        "Bluewater Legal",
        "bluewater",
        "Alex Tang",
        "Portland, OR",
        15,
        "O-1 legal support for scientists",
        "confirmed",
    ),
    (
        "Fern Studio",
        "fernstudio",
        "Mira Roy",
        "Austin, TX",
        16,
        "Brand design for fintech companies",
        "confirmed",
    ),
    (
        "Copper Ledger",
        "copperledger",
        "Val Lee",
        "Albany, NY",
        15,
        "Accounting and bookkeeping for founders",
        "confirmed",
    ),
    (
        "Lighthouse Systems",
        "lighthouse",
        "Tess Kwan",
        "Denver, CO",
        28,
        "B2B SaaS sales software",
        "confirmed",
    ),
    (
        "Willow Talent",
        "willowtalent",
        "May Byrne",
        "Boston, MA",
        15,
        "Recruitment for engineering teams",
        "confirmed",
    ),
    (
        "Mica Labs",
        "micalabs",
        "Eden Lin",
        "Chicago, IL",
        7,
        "B2B SaaS reporting for growth teams",
        "confirmed",
    ),
    (
        "Daybreak Media",
        "daybreak",
        "Ida Ross",
        "New York, NY",
        13,
        "Growth marketing agency for founders",
        "confirmed",
    ),
    (
        "Juniper Cafés",
        "juniper",
        "Vic Shaw",
        "Portland, OR",
        23,
        "Local coffee shops and retail",
        "confirmed",
    ),
    (
        "Stillwater Ventures",
        "stillwater",
        "James Lin",
        "New York, NY",
        6,
        "Seed investor and partnership research",
        "confirmed",
    ),
]


def directory():
    for i, (name, slug, contact, city, size, service, status) in enumerate(CATALOG):
        domain = slug + ".example"
        yield {
            "company": name,
            "domain": domain,
            "website": "https://" + domain,
            "country": "United States",
            "location": city,
            "employees": size,
            "industry": "Immigration law" if i < 10 else service,
            "description": f"{name} handles {service}.",
            "source": f"https://{domain}/about",
            "contact": contact,
            "role": "Managing partner" if i < 10 else "Director",
            "email": contact.split()[0].lower() + "@" + domain,
            "service": service,
            "status": status,
        }


def sample(domain):
    return next((r for r in directory() if r["domain"] == domain), None)


def research(lead):
    item = sample(lead["domain"])
    if not item:
        return {
            "description": lead["description"],
            "sources": [],
            "confidence": 0,
            "services": [],
            "contacts": [],
            "signals": [],
        }
    return {
        "description": item["description"],
        "industry": item["industry"],
        "services": [item["service"]],
        "positioning": item["service"],
        "confidence": 92,
        "sources": [
            {"url": item["source"], "title": "About the practice", "excerpt": item["description"]},
            {
                "url": item["website"] + "/team",
                "title": "Our team",
                "excerpt": f"{item['contact']}, {item['role']} · {item['location']}",
            },
        ],
        "contacts": [
            {
                "name": item["contact"],
                "email": item["email"],
                "role": item["role"],
                "source": item["source"],
                "confidence": 94,
            }
        ],
        "signals": [],
    }


def verification(lead):
    entry = sample(lead["domain"])
    status = entry["status"] if entry and entry["email"] == lead["email"] else "unknown"
    return {
        "status": status,
        "checks": {
            "Syntax": "Pass",
            "Disposable": "No",
            "MX": "2 records",
            "Mailbox": {
                "confirmed": "Accepted",
                "risky": "Catch-all",
                "unknown": "No response",
                "invalid": "Rejected",
            }[status],
        },
        "reason": "Simulated check for a fictional mailbox.",
        "provider": "Sample",
        "checked_at": datetime.now(UTC).isoformat(),
    }


def signal(lead, index=0):
    kind, title = [
        ("hiring", "Hiring an immigration paralegal"),
        ("news", "New research visa guide published"),
        ("leadership", "Managing partner appointed"),
        ("news", "New office announced"),
    ][index % 4]
    date = datetime.fromtimestamp(now() - index * 3600, UTC).isoformat()
    return {
        "kind": kind,
        "title": title,
        "url": lead["website"] + "/news",
        "published": date,
        "observed": date,
        "lead_id": lead["id"],
    }


def seed(s):
    assert s.demo
    s.update(
        icp=ICP,
        address="12 Example Street, Portland, OR 00000",
        sender="Ari · Meridian",
        offer="We help legal teams collect client documents in one secure intake form.",
        search="sample",
        timezone="America/New_York",
    )
    account = s.save(
        "account",
        {
            "email": "ari@meridian.example",
            "name": "Ari",
            "provider": "sample",
            "tested": True,
            "imap": True,
            "daily_limit": 15,
            "last_sync": now(),
        },
    )
    leads = []
    for i, item in enumerate(list(directory())[:8]):
        entry = Lead(
            name=item["company"],
            domain=item["domain"],
            location=item["location"],
            industry=item["industry"],
            country=item["country"],
            contact=item["contact"],
            email=item["email"],
            role=item["role"],
            source=item["source"],
            employees=item["employees"],
            tags=["O-1 · Founders"],
            basis="Fictional example only",
            stage=[
                "Review",
                "Replied",
                "Research",
                "Contacted",
                "Closed",
                "Qualified",
                "New",
                "Meeting",
            ][i],
        )
        fields = research(item) if i not in (5, 6) else {}
        status = item["status"] if i != 5 else "unchecked"
        row, _ = create_lead(
            s,
            entry,
            **fields,
            researched=now() - i * 7500 if fields else 0,
            verification=status,
            verified_email=item["email"],
            verified_at=now() - i * 300,
            score=96 - i * 4,
            reasons=[item["industry"], item["location"], item["service"]],
        )
        leads.append(row)
        if status != "unchecked":
            s.save("verification", {**verification(row), "lead_id": row["id"], "email": row["email"]})
        if i < 4:
            s.save("signal", signal(row, i))
    active = []
    for i in (0, 1, 3, 7):
        item = leads[i]
        title = "Intake for " + item["services"][0]
        body = (
            f"Hi {item['contact'].split()[0]},\n\nI saw that {item['name']} handles {item['services'][0]}. "
            "How do you collect supporting documents from clients today?\n\n"
            "We help legal teams collect everything in one secure intake form. Would a sample checklist be useful?\n\nAri"
        )
        d = draft(
            s,
            item,
            title,
            body,
            "Uses the practice area and contact listed on the sample team page.",
            "template",
        )
        if i:
            d = s.save(
                "draft",
                {**d, "signature": signature(d), "approved": True, "reviewed_at": now() - 345600},
            )
            active.append(d)
    camp = s.save(
        "campaign",
        {
            "name": "O-1 · Founders",
            "status": "completed",
            "account_id": account["id"],
            "draft_ids": [d["id"] for d in active],
            "steps": [],
            "timezone": "America/New_York",
            "start": now() - 345600,
            "started": now() - 345600,
            "limit": 10,
            "allow_unknown": False,
            "confirmed": True,
        },
    )
    for i, d in enumerate(active):
        lead = s.get("lead", d["lead_id"])
        ts = now() - 86400 * (i + 1)
        fields = {
            "campaign_id": camp["id"],
            "account_id": account["id"],
            "lead_id": lead["id"],
            "email": lead["email"],
            "subject": d["subject"],
            "thread_id": d["id"],
            "draft_id": d["id"],
        }
        s.save(
            "message",
            {
                **fields,
                "direction": "out",
                "status": "sent",
                "classification": "campaign",
                "body": d["body"],
                "date": ts,
                "step": 0,
                "message_id": f"<sample-{i}@meridian.example>",
            },
        )
        if i != 1:
            content = (
                "Thanks, Ari. A checklist would help. Can you share how your form handles multiple contributors?"
                if i == 0
                else "Happy to take a look. Could we find a time next week?"
            )
            s.save(
                "message",
                {
                    **fields,
                    "direction": "in",
                    "status": "received",
                    "classification": "reply",
                    "body": content,
                    "date": now() - 3600 * (i + 1),
                    "message_id": f"<incoming-{i}@{lead['domain']}>",
                },
            )
            s.save(
                "thread",
                {
                    "id": d["id"],
                    "assignment": "",
                    "status": "Open",
                    "lead_id": lead["id"],
                    "account_id": account["id"],
                },
            )
    s.audit("Opened sample workspace", "Fictional contacts • network disabled", "demo")
