import string
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import dns.exception
import dns.resolver
import pytest

from engine.sources import SourceError, enrich, enrichment, verification, verify

ADDRESS = "alex@example.org"


def offline(*args, **kwargs):
    pytest.fail("Unexpected external service call")


@pytest.mark.parametrize(
    "address,status",
    [
        ("bad input", "invalid"),
        ("first..last@example.org", "invalid"),
        ("a@localhost", "invalid"),
        ("a@example.invalid", "invalid"),
        ("a@internal.local", "invalid"),
        ("a@\nexample.org", "invalid"),
        ("person@example.org\r\n", "invalid"),
        ("a@mailinator.com", "risky"),
        ("a@box.mailinator.com", "risky"),
    ],
)
def test_syntax_and_disposable_are_local(address, status, monkeypatch):
    monkeypatch.setattr(verification, "api_request", offline)
    monkeypatch.setattr(verification.dns.resolver, "resolve", offline)
    item = verify(address, endpoint="https://verify.example.org/")
    assert item["status"] == status
    assert item["checks"]["Mailbox"] == item["checks"]["MX"] == "Not checked"


def test_dns_no_verifier_means_no_mailbox_confirmation(monkeypatch):
    def resolve(domain, kind, **kw):
        assert domain == "example.org" and kind == "MX" and not kw["search"]
        return [SimpleNamespace(exchange="mail.example.org.")]

    monkeypatch.setattr(verification.dns.resolver, "resolve", resolve)
    monkeypatch.setattr(verification, "api_request", offline)
    result = verify(ADDRESS)
    assert result["status"] == "unknown" and result["checks"]["MX"] == "1 record"
    assert result["checks"]["Mailbox"] == "Not checked"
    assert verify("hello@example.org")["status"] == "risky"


@pytest.mark.parametrize(
    "state,expected",
    [
        ("nxdomain", "invalid"),
        ("null", "invalid"),
        ("noanswer", "invalid"),
        ("fallback", "unknown"),
        ("mixed", "unknown"),
        ("offline", "unknown"),
    ],
)
def test_dns_edge_cases_do_not_invoke_provider(monkeypatch, state, expected):
    def resolve(domain, kind, **kw):
        if state == "nxdomain":
            raise dns.resolver.NXDOMAIN()
        if state == "null":
            return [SimpleNamespace(exchange=".")]
        if state == "mixed":
            return [SimpleNamespace(exchange="."), SimpleNamespace(exchange="mx.example.org.")]
        if state == "offline":
            raise dns.exception.Timeout()
        if state == "noanswer" or kind == "MX":
            raise dns.resolver.NoAnswer()
        return [SimpleNamespace(address="1.1.1.1")]

    monkeypatch.setattr(verification, "api_request", offline)
    monkeypatch.setattr(verification.dns.resolver, "resolve", resolve)
    assert verify(ADDRESS, endpoint="https://verify.example.org")["status"] == expected


@pytest.mark.parametrize(
    "reply,smtp,expected",
    [
        ("safe", {}, "confirmed"),
        ("safe", {"is_catch_all": True}, "risky"),
        ("safe", {"has_full_inbox": True}, "risky"),
        ("safe", {"is_disabled": True}, "invalid"),
        ("invalid", {"can_connect_smtp": False}, "unknown"),
        ("invalid", {"is_deliverable": False}, "invalid"),
        ("unknown", {}, "unknown"),
        ("safe", {"is_deliverable": False}, "unknown"),
        ("risky", {}, "risky"),
    ],
)
def test_reacher_evidence_is_conservative(monkeypatch, reply, smtp, expected):
    def api(url, headers, payload, **kw):
        assert url == "https://verify.example.org/v0/check_email"
        assert headers == {"x-reacher-secret": "test-key"}
        assert payload == {"to_email": ADDRESS}
        return {
            "input": ADDRESS,
            "is_reachable": reply,
            "smtp": {"can_connect_smtp": True, "is_deliverable": True, "is_catch_all": False, **smtp},
        }, {}

    monkeypatch.setattr(verification, "_domain_check", lambda _domain: ("mx", "2 records"))
    monkeypatch.setattr(verification, "api_request", api)
    result = verify(ADDRESS, endpoint="https://verify.example.org", api_key="test-key")
    assert result["status"] == expected and result["provider"] == "Reacher"
    assert "test-key" not in str(result)


def test_mismatched_response_cannot_confirm_email(monkeypatch):
    def api(url, headers, payload, **kw):
        assert headers == {"Authorization": "example-key"}
        return {
            "input": "someone-else@example.org",
            "is_reachable": "safe",
            "smtp": {"is_deliverable": True},
        }, {}

    monkeypatch.setattr(verification, "_domain_check", lambda _domain: ("mx", "1 record"))
    monkeypatch.setattr(verification, "api_request", api)
    result = verify(ADDRESS, "https://api.reacher.email/v0/check_email", "example-key")
    assert result["status"] == "unknown" and "which address" in result["checks"]["Mailbox"]


def test_hunter_search_rejects_guesses_cross_company_and_bad_provenance(monkeypatch):
    def api(url, headers):
        parsed = urlsplit(url)
        assert parsed.netloc == "api.hunter.io" and parsed.path == "/v2/domain-search"
        assert parse_qs(parsed.query) == {
            "domain": ["example.org"],
            "limit": ["10"],
            "provenance": ["found"],
        }
        assert headers == {"Authorization": "Bearer private-key"}
        assert "private-key" not in url
        return {
            "data": {
                "emails": [
                    {"provenance": "inferred", "value": "guess@example.org", "confidence": 100},
                    {"provenance": "found", "value": "other@elsewhere.org", "confidence": 99},
                    {"provenance": "unknown", "value": "unknown@example.org", "confidence": 100},
                    {"provenance": "found", "value": "info@example.org", "confidence": 87},
                    {
                        "provenance": "found",
                        "value": ADDRESS,
                        "first_name": "Alex",
                        "last_name": "Grove",
                        "position": "Founder",
                        "confidence": 87,
                        "sources": [
                            {"uri": "javascript:anything()"},
                            {"uri": "https://example.org/team"},
                        ],
                    },
                ]
            }
        }, {"x-credits-used": "0.5"}

    monkeypatch.setattr(enrichment, "api_request", api)
    found = enrich("www.example.org", "hunter", api_key="private-key")
    assert found["email"] == ADDRESS and found["name"] == "Alex Grove" and found["role"] == "Founder"
    assert found["confidence"] == 87 and found["source"] == "https://example.org/team"
    assert found["credits"] == 0.5 and "private-key" not in str(found)
    assert enrich("example.org", "hunter", "private-key", "Another Person")["email"] == ""


@pytest.mark.parametrize("name", ["", "Alex Grove"])
def test_anymail_company_and_person_protocols(monkeypatch, name):
    def api(url, headers, payload):
        assert url == "https://api.anymailfinder.com/v5.1/find-email/" + (
            "person" if name else "company"
        )
        assert payload == (
            {"domain": "example.org", "full_name": name} if name else {"domain": "example.org"}
        )
        assert headers == {"Authorization": "private-key"}
        return {
            "email_status": "valid",
            "credits_charged": 1,
            "valid_email": ADDRESS,
            "valid_emails": ["other@elsewhere.org", ADDRESS],
        }, {}

    monkeypatch.setattr(enrichment, "api_request", api)
    found = enrich("example.org", "anymail", "private-key", name)
    assert found["email"] == ADDRESS and found["credits"] == 1
    assert found["name"] == name and not found["blocked"]
    assert "verified" not in found


def test_anymail_blacklist_stops_waterfall(monkeypatch):
    monkeypatch.setattr(
        enrichment,
        "api_request",
        lambda *a, **kw: ({"email_status": "blacklisted", "credits_charged": 0}, {}),
    )
    result = enrich("example.org", "anymail", "private-key")
    assert not result["email"] and result["blocked"] and result["credits"] == 0


def test_named_lookup_cannot_apply_another_persons_address(monkeypatch):
    response = {
        "email_status": "valid",
        "valid_email": ADDRESS,
        "person_full_name": "Alex Grove",
        "credits_charged": 1,
    }
    monkeypatch.setattr(enrichment, "api_request", lambda *a, **kw: (response, {}))
    result = enrich("example.org", "anymail", "private-key", "Another Person")
    assert not result["email"] and result["credits"] == 1


@pytest.mark.parametrize("provider", ["hunter", "anymail"])
def test_malformed_provider_errors_are_redacted(monkeypatch, provider):
    monkeypatch.setattr(
        enrichment, "api_request", lambda *a, **kw: ({"email_status": ["private-key"]}, {})
    )
    with pytest.raises(SourceError) as error:
        enrich("example.org", provider, "private-key")
    assert "private-key" not in str(error.value)


def test_paid_providers_require_key_and_public_domain(monkeypatch):
    monkeypatch.setattr(enrichment, "api_request", offline)
    for provider in ("hunter", "anymail"):
        with pytest.raises(SourceError, match="API key"):
            enrich("example.org", provider)
        with pytest.raises(SourceError, match="domain"):
            enrich("127.0.0.1", provider, "test")
    with pytest.raises(SourceError, match="Unsupported"):
        enrich("example.org", "other", "test")


def test_website_matching_never_attaches_unrelated_person(monkeypatch):
    def engine(url):
        assert url == "https://example.org"
        return {
            "contacts": [
                {
                    "name": "Alex Grove",
                    "email": ADDRESS,
                    "role": "Manager",
                    "confidence": 87,
                    "source": url,
                },
                {
                    "name": "Fern Lee",
                    "email": "fern@example.org",
                    "role": "Owner",
                    "confidence": 95,
                    "source": url,
                },
            ]
        }

    monkeypatch.setattr(enrichment, "research", engine)
    assert enrich("example.org", "website", name="Alex Grove")["email"] == ADDRESS
    assert enrich("example.org", "website", name="Rob Tree")["email"] == ""
    result = enrich("example.org", "website")
    assert result["email"] == "fern@example.org" and result["credits"] == 0


@pytest.mark.parametrize("value", ["NaN", "-Inf", "-1", string.ascii_letters, None, True])
def test_untrustworthy_cost_fields_stay_unknown(value):
    assert enrichment._number(value) is None
