"""One bounded lookup per provider. The worker owns ordering, persistence and retries."""

import math
import re
from typing import Any
from urllib.parse import urlencode

from .criteria import clean
from .research import research
from .transport import SourceError, api_request, canonical_domain, now, safe_url
from .verification import normalize_email

_HUNTER = "https://api.hunter.io/v2/domain-search"
_ANYMAIL = "https://api.anymailfinder.com/v5.1/find-email/"
_LEADERSHIP = re.compile(
    r"\b(?:owner|founder|president|chief|ceo|director|partner|principal|head)\b", re.I
)


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
        if math.isfinite(number) and 0 <= number <= 1_000_000:
            return number
    except (ValueError, TypeError, OverflowError):
        pass
    return None


def _matching(raw: object, host: str) -> str:
    address = normalize_email(raw) if isinstance(raw, str) else ""
    if not address or address.rsplit("@", 1)[1] != host:
        return ""
    return address.lower()


def _from_hunter(host: str, key: str) -> tuple[list[dict[str, Any]], float | None]:
    query = urlencode({"domain": host, "provenance": "found", "limit": 10})
    data, headers = api_request(f"{_HUNTER}?{query}", headers={"Authorization": f"Bearer {key}"})
    payload = data.get("data")
    if not isinstance(payload, dict) or not isinstance(payload.get("emails"), list):
        raise SourceError("Hunter returned an unexpected result.")
    choices = []
    for row in payload["emails"][:10]:
        if not isinstance(row, dict) or row.get("provenance") != "found":
            continue
        email = _matching(row.get("value"), host)
        if not email:
            continue
        name = " ".join(clean(row.get(field), 70) for field in ("first_name", "last_name")).strip()
        confidence = int(min(100, _number(row.get("confidence")) or 0))
        source = "https://hunter.io/"
        for ref in row["sources"] if isinstance(row.get("sources"), list) else []:
            try:
                if isinstance(ref, dict):
                    source = safe_url(ref.get("uri", ""))
                    break
            except SourceError:
                continue
        choices.append(
            {
                "name": name,
                "email": email,
                "role": clean(row.get("position"), 140),
                "source": source,
                "confidence": confidence,
                "evidence": "Hunter found this address on a public page.",
            }
        )
    return choices, _number(headers.get("x-credits-used"))


def _from_anymail(host: str, key: str, name: str) -> tuple[list[dict[str, Any]], float | None, bool]:
    payload = {"domain": host}
    if name:
        payload["full_name"] = name
    data, _ = api_request(
        _ANYMAIL + ("person" if name else "company"),
        headers={"Authorization": key},
        payload=payload,
    )
    state = data.get("email_status")
    credits = _number(data.get("credits_charged"))
    if not isinstance(state, str):
        raise SourceError("Anymail Finder returned an unexpected result.")
    if state in {"blacklisted", "not_found"}:
        return [], credits, state == "blacklisted"
    emails = [data.get("valid_email")] if name else data.get("valid_emails")
    if state != "valid" or not isinstance(emails, list):
        raise SourceError("Anymail Finder returned an unexpected result.")
    returned_name = clean(data.get("person_full_name"), 140)
    if name and returned_name and returned_name.casefold() != name.casefold():
        return [], credits, False
    return (
        [
            {
                "email": email,
                "name": name,
                "role": "",
                "source": "https://anymailfinder.com/",
                "confidence": 90,
                "evidence": "Anymail Finder returned a valid address. Check it separately before use.",
            }
            for raw in emails[:20]
            if (email := _matching(raw, host))
        ],
        credits,
        False,
    )


def enrich(domain: str, provider: str, api_key: str = "", name: str = "") -> dict[str, Any]:
    """Return one attributed email candidate. A provider score never approves a mailbox."""
    host = canonical_domain(domain.lower().removeprefix("www."))
    if provider in {"hunter", "anymail"} and not api_key:
        raise SourceError("Add an API key for the selected enrichment provider.")
    name = clean(name, 140)
    blocked = False
    if provider == "website":
        choices = research("https://" + host)["contacts"]
        credits = 0
    elif provider == "hunter":
        choices, credits = _from_hunter(host, api_key)
    elif provider == "anymail":
        choices, credits, blocked = _from_anymail(host, api_key, name)
    else:
        raise SourceError("Unsupported enrichment provider.")
    if name:
        choices = [c for c in choices if c["name"].casefold() == name.casefold()]
    choice = max(
        choices,
        key=lambda c: (c["confidence"], bool(_LEADERSHIP.search(c["role"])), bool(c["name"])),
        default={},
    )
    evidence = "Direct website evidence." if choice else "No matching address found."
    return {
        "provider": provider,
        "credits": credits,
        "blocked": blocked,
        "checked_at": now(),
        "email": "",
        "name": "",
        "role": "",
        "confidence": 0,
        "source": "",
        "evidence": "Provider restricted contact." if blocked else evidence,
        **choice,
    }
