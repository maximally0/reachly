"""Conservative contact checks. This module never opens a direct SMTP connection."""

import time
from typing import Any
from urllib.parse import urlsplit

import dns.exception
import dns.resolver
from disposable_email_domains import blocklist
from email_validator import EmailNotValidError, validate_email

from .transport import SourceError, api_request, canonical_domain, endpoint_url, now

_ROLES = frozenset(
    "abuse accounts admin billing careers contact enquiries hello help hr info jobs legal marketing "
    "media office postmaster press privacy sales security support webmaster".split()
)


def normalize_email(email: str) -> str:
    """Only accept actual addresses. No guessing, display names or domain literals."""
    if not isinstance(email, str) or len(email) > 254 or not email.isprintable():
        return ""
    try:
        parsed = validate_email(email.strip(), check_deliverability=False)
        canonical_domain(parsed.ascii_domain)
    except (EmailNotValidError, SourceError):
        return ""
    return parsed.ascii_email or f"{parsed.local_part}@{parsed.ascii_domain}"


def _domain_check(domain: str) -> tuple[str, str]:
    """An ordinary MX result says nothing about whether the recipient exists."""
    try:
        records = dns.resolver.resolve(domain, "MX", lifetime=4, search=False)
    except dns.resolver.NXDOMAIN:
        return "invalid", "Domain does not exist"
    except dns.resolver.NoAnswer:
        # A/AAAA can act as an implicit mail exchanger when no explicit MX exists.
        for record_type in ("A", "AAAA"):
            try:
                if dns.resolver.resolve(domain, record_type, lifetime=2, search=False):
                    return "unknown", "No explicit MX, address fallback possible"
            except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN):
                continue
            except (dns.exception.DNSException, OSError):
                return "unknown", "Address fallback check inconclusive"
        return "invalid", "No MX or address fallback"
    except (dns.exception.DNSException, OSError):
        return "unknown", "DNS lookup inconclusive"
    hosts = [str(row.exchange) for row in records]
    if hosts == ["."]:
        return "invalid", "Null MX, domain declines mail"
    if not hosts or "." in hosts:
        return "unknown", "Inconclusive MX configuration"
    return "mx", f"{len(hosts)} record" + ("s" if len(hosts) > 1 else "")


def _reacher(email: str, endpoint: str, key: str) -> tuple[str, str]:
    url = endpoint_url(endpoint, "/v0/check_email")
    header = "Authorization" if urlsplit(url).netloc == "api.reacher.email" else "x-reacher-secret"
    data, _ = api_request(
        url,
        headers={header: key} if key else {},
        payload={"to_email": email},
        deadline=time.monotonic() + 17,
    )
    reply = data.get("is_reachable")
    smtp = data.get("smtp")
    misc = data.get("misc") if isinstance(data.get("misc"), dict) else {}
    if normalize_email(data.get("input", "")).casefold() != email.casefold():
        return "unknown", "Provider did not confirm which address it checked"
    if misc.get("is_disposable") or misc.get("is_role_account"):
        return "risky", "Provider flagged disposable or shared mailbox"
    if not isinstance(smtp, dict):
        return "unknown", "No mailbox evidence from provider"
    if smtp.get("is_catch_all"):
        return "risky", "Catch-all domain"
    if smtp.get("has_full_inbox"):
        return "risky", "Mailbox full"
    if reply == "risky":
        return "risky", "Provider flagged uncertainty"
    if smtp.get("can_connect_smtp") is not True:
        return "unknown", "Provider could not reach the mail server"
    if smtp.get("is_disabled") is True:
        return "invalid", "Provider reports mailbox disabled"
    if reply == "safe" and smtp.get("is_deliverable") is True and smtp.get("is_catch_all") is False:
        return "confirmed", "Provider reports recipient acceptance with catch-all disabled"
    if reply == "invalid" and smtp.get("is_deliverable") is False:
        return "invalid", "Provider reports recipient rejected"
    return "unknown", "Provider check inconclusive"


def verify(email: str, endpoint: str = "", api_key: str = "") -> dict[str, Any]:
    """Use an operator-authorized verifier only after syntax, disposable and DNS checks."""
    checks = {
        "Syntax": "Invalid",
        "Disposable": "Not checked",
        "MX": "Not checked",
        "Mailbox": "Not checked",
    }
    provider = "Local"

    def result(status: str, reason: str) -> dict[str, Any]:
        return {
            "status": status,
            "checks": checks,
            "reason": reason,
            "provider": provider,
            "checked_at": now(),
        }

    normalized = normalize_email(email)
    if not normalized:
        return result("invalid", "Use a valid business email address.")
    checks["Syntax"] = "Pass"
    local, domain = normalized.rsplit("@", 1)
    labels = domain.split(".")
    if any(".".join(labels[start:]) in blocklist for start in range(len(labels) - 1)):
        checks["Disposable"] = "Listed"
        return result("risky", "This domain appears on the disposable mailbox list.")
    checks["Disposable"] = "Not listed"
    outcome, details = _domain_check(domain)
    checks["MX"] = details
    shared = local.lower().split("+", 1)[0] in _ROLES
    if outcome != "mx" and not (outcome == "unknown" and shared):
        return result(outcome, details + ".")
    if endpoint and outcome == "mx":
        provider = "Reacher"
        state, evidence = _reacher(normalized, endpoint, api_key)
        checks["Mailbox"] = evidence
        if state in {"invalid", "risky"} or not shared:
            return result(state, evidence + ". Delivery is never guaranteed.")
    if shared:
        return result("risky", "Shared role address. Confirm the intended recipient before outreach.")
    return result(
        "unknown", "Mail routing exists. A domain record cannot confirm an individual mailbox."
    )
