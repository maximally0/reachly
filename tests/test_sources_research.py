"""Deterministic fixtures for source extraction. All fetches are intercepted."""

import json
from datetime import datetime

import pytest

from engine.sources import SourceError, pages, research, watch
from engine.sources.transport import Response

ROOT = "https://www.example.org/"
BODY = """
<!doctype html><html><head>
<title>Fir Grove | Example</title>
<meta name="description" content="We help teams with cross-border immigration matters.">
<meta property="og:site_name" content="Fir Grove">
<script type="application/ld+json">
{
  "@context":"https://schema.org",
  "@graph":[
    {"@type":"LegalService", "url":"https://example.org/", "name":"Fir Grove",
     "hasOfferCatalog":{"itemListElement":[{"itemOffered":{"name":"O-1 petitions"}}]}},
    {"@type":"Organization","url":"https://unrelated.org/","name":"Unrelated",
     "email":"unrelated@example.org","industry":"Do not copy"}
  ]
}
</script>
<script type="application/ld+json">{broken</script>
<script>window.location = "https://unrelated.invalid/"; "hidden@example.org";</script>
</head><body>
<nav><a href="/about">About us</a><a href="/contact">Contact us</a>
<a href="https://external.example.org/contact">Contact</a><a href="/about?token=private">About</a></nav>
<main><h1>Clear immigration advice for growing teams</h1>
<h2>Our practice areas</h2>
<ul><li>EB-1A petitions</li><li>Founder visas</li></ul>
<a href="/services/business-visas">Business visas</a>
<article><h3><a href="/news/new">Fir Grove appoints a new chief counsel</a></h3>
<time datetime="2026-02-10T11:00:00-05:00"></time></article>
<div aria-hidden="true">invisible@example.org</div>
<p style="display: none;">display-layer@example.org</p>
<div hidden><span hidden>nested@example.org</span></div>
<noscript>hidden-script@example.org</noscript>
</main>
<footer><a href="mailto:office@example.org?subject=Hello">Write</a></footer>
</body></html>
"""
ABOUT = """
<title>About Fir Grove</title><h1>About our practice</h1>
<p>We practice immigration law and prepare evidence for self-petitioners and employer-sponsored applicants.</p>
<a href="/services/visas">Founder visas</a><a href="/another-page">More</a>
"""
CONTACT = """
<h1>Contact</h1><p>alex@example.org and team@example.org</p>
<script type="application/ld+json">
{"@type":"Organization","employee":[
{"@type":"Person","name":"Alex Grove","jobTitle":"Managing partner","email":"alex@example.org"},
{"@type":"Person","name":"Unknown person","email":"other@unrelated.org"}
]}
</script>
<a href="mailto:privacy@example.org">Privacy</a>
<a href="mailto:info@elsewhere.org">Vendor</a>
"""


def _site(monkeypatch, lookup: dict[str, str], *, mime="text/html", rules=b""):
    calls = []

    def fake(url, **kw):
        assert kw.get("deadline")
        calls.append(url)
        if url == ROOT + "robots.txt":
            return Response(url, 200 if rules else 404, {"content-type": "text/plain"}, rules)
        assert url.startswith(ROOT) and url in lookup
        return Response(url, 200, {"content-type": mime + "; charset=utf-8"}, lookup[url].encode())

    monkeypatch.setattr(pages, "fetch", fake)
    return calls


def test_company_evidence_service_provenance_and_contact_scope(monkeypatch):
    calls = _site(monkeypatch, {ROOT: BODY, ROOT + "about": ABOUT, ROOT + "contact": CONTACT})
    profile = research(ROOT)
    assert sorted(calls) == sorted([ROOT, ROOT + "robots.txt", ROOT + "about", ROOT + "contact"])
    assert profile["company"] == "Fir Grove" and profile["domain"] == "example.org"
    assert profile["industry"] == "Legal services"
    assert profile["positioning"] == "Clear immigration advice for growing teams"
    assert profile["description"] == "We help teams with cross-border immigration matters."
    assert set(profile["services"]) == {
        "EB-1A petitions",
        "O-1 petitions",
        "Business visas",
        "Founder visas",
    }
    assert profile["service_sources"]["Business visas"] == ROOT
    assert profile["provenance"]["description"] == ROOT
    assert len(profile["sources"]) == 3 and profile["sources"][0]["excerpt"] == profile["description"]
    assert datetime.fromisoformat(profile["research_date"]).tzinfo is not None
    contacts = profile["contacts"]
    assert {entry["email"] for entry in contacts} == {
        "alex@example.org",
        "team@example.org",
        "office@example.org",
    }
    assert contacts[0]["name"] == "Alex Grove" and contacts[0]["role"] == "Managing partner"
    assert contacts[0]["source"] == ROOT + "contact"
    assert contacts[1]["name"] == "" and contacts[1]["role"] == ""
    assert 0 < profile["confidence"] <= 100
    assert len(profile["signals"]) == 1
    event = profile["signals"][0]
    assert event["kind"] == "leadership" and event["url"] == ROOT + "news/new"
    assert event["published"] == "2026-02-10T16:00:00+00:00"
    assert "hidden@example.org" not in json.dumps(profile)


def test_structured_contact_cards_keep_nested_people_and_ambiguous_names_separate(monkeypatch):
    page = """<h1>Direct contacts</h1>
      <article itemscope itemtype="https://schema.org/Person">
        <h2 itemprop="name">Alex <b>Grove</b></h2>
        <meta itemprop="jobTitle" content="Managing partner">
        <a itemprop="email" href="mailto:alex%2Bwork@example.org?subject=Hello">Email Alex</a>
        <section itemscope itemtype="http://schema.org/ContactPoint">
          <data itemprop="contactType" value="Intake">Send questions</data>
          <p itemprop="email">intake@example.org</p>
        </section>
      </article>
      <article itemscope itemtype="https://schema.org/Person">
        <span itemprop="name">Two people</span><span itemprop="name">Sharing an address</span>
        <span itemprop="email">team@example.org</span>
      </article>
      <article itemscope itemtype="https://unrelated.org/Person">
        <span itemprop="name">Untrusted schema</span>
        <span itemprop="email">other@example.org</span>
      </article>"""
    _site(monkeypatch, {ROOT: page})
    contacts = {item["email"]: item for item in research(ROOT)["contacts"]}
    assert contacts["alex+work@example.org"]["name"] == "Alex Grove"
    assert contacts["alex+work@example.org"]["role"] == "Managing partner"
    assert contacts["intake@example.org"]["role"] == "Intake"
    for address in ["intake@example.org", "team@example.org", "other@example.org"]:
        assert not contacts[address]["name"]


def test_conflicting_names_cannot_be_silently_assigned_to_a_shared_contact(monkeypatch):
    main = """<a href="/contact">Contact us</a><h1>Example Partners</h1>
    <script type="application/ld+json">
      [{"@type":"Person","name":"Alex","email":"team@example.org"},
       {"@type":"ContactPoint","name":"Billing","email":"billing@example.org"}]
    </script>"""
    more = """<script type="application/ld+json">
      {"@type":"Person","name":"Jordan","email":"team@example.org"}
    </script>"""
    _site(monkeypatch, {ROOT: main, ROOT + "contact": more})
    contacts = {item["email"]: item for item in research(ROOT)["contacts"]}
    assert not contacts["team@example.org"]["name"] and contacts["team@example.org"]["ambiguous"]
    assert contacts["team@example.org"]["confidence"] == 72
    assert contacts["billing@example.org"]["role"] == "Billing"
    assert not contacts["billing@example.org"]["name"]


def test_partial_and_malformed_address_tokens_are_never_new_recipients(monkeypatch):
    long_local = "a" * 65
    page = f"""<h1>Public contacts</h1>
        <p>office!sales@example.org (direct@example.org) hello@example.org.</p>
        <p>{long_local}@example.org fake@example.org-invalid other@mistake@example.org</p>
        <p>Email:address+tag@example.org, support@example.org</p>
        <a href="mailto:invalid%00user@example.org">Contact</a>"""
    _site(monkeypatch, {ROOT: page})
    contacts = {item["email"] for item in research(ROOT)["contacts"]}
    assert contacts == {
        "office!sales@example.org",
        "direct@example.org",
        "hello@example.org",
        "address+tag@example.org",
        "support@example.org",
    }


def test_source_opt_out_is_never_bypassed(monkeypatch):
    calls = _site(
        monkeypatch, {ROOT: BODY, ROOT + "about": ABOUT}, rules=b"User-agent: *\nDisallow: /contact"
    )
    profile = research(ROOT)
    assert ROOT + "contact" not in calls and len(profile["sources"]) == 2
    assert profile["skipped"][0]["url"] == ROOT + "contact"
    assert "robots.txt" in profile["skipped"][0]["reason"]
    assert not any(row["email"] == "alex@example.org" for row in profile["contacts"])


def test_industry_inference_is_not_a_claim(monkeypatch):
    _site(
        monkeypatch,
        {
            ROOT: "<h1>Real estate advisors</h1><p>We offer real estate advice to homeowners across the region.</p>"
        },
    )
    profile = research(ROOT)
    assert profile["inferred"] == {"industry": "Real estate"}
    assert profile["industry"] == "" and "industry" not in profile["provenance"]
    assert profile["company"] == "example.org"
    assert not profile["contacts"] and not profile["signals"]


def test_no_readable_evidence_has_a_helpful_error(monkeypatch):
    _site(monkeypatch, {ROOT: '<title>Example</title><main><script src="/runtime.js"></script></main>'})
    with pytest.raises(SourceError, match="No readable"):
        research(ROOT)


def test_browser_challenge_does_not_become_a_company_description(monkeypatch):
    _site(monkeypatch, {ROOT: "<title>Just a moment...</title><h1>Check your browser</h1>"})
    with pytest.raises(SourceError, match="restricts access"):
        research(ROOT)


def test_feed_is_never_interpreted_as_a_business_site(monkeypatch):
    _site(monkeypatch, {ROOT: "<rss><channel/></rss>"}, mime="application/rss+xml")
    with pytest.raises(SourceError, match="public HTML"):
        research(ROOT)


def test_rss_signal_titles_are_attributed_and_deduplicated(monkeypatch):
    body = """<rss version="2.0"><channel>
    <item><title>Acme raises $5m seed funding</title><link>/seed</link><pubDate>Mon, 04 May 2026 12:00:00 +0200</pubDate></item>
    <item><title>Acme raises $5m seed funding</title><link>/duplicate</link></item>
    <item><title>We&amp;#x27;re hiring engineers</title><link>javascript:bad()</link></item>
    <item><title>Updated weekly changelog</title></item>
    </channel></rss>"""
    _site(monkeypatch, {ROOT: body}, mime="application/rss+xml")
    rows = watch(ROOT)
    assert [row["kind"] for row in rows] == ["funding", "hiring"]
    assert rows[0]["url"] == ROOT + "seed" and rows[0]["published"] == "2026-05-04T10:00:00+00:00"
    assert rows[1]["title"] == "We're hiring engineers" and rows[1]["url"] == ROOT
    assert rows[1]["published"] == "" and rows[1]["observed"]
    assert len(watch(ROOT, ["hiring"])) == 1
    assert watch(ROOT, ["no match"]) == []
    assert watch(ROOT, "changelog, release")[0]["kind"] == "custom"


def test_atom_item_links_and_publication_dates(monkeypatch):
    body = """<feed xmlns="http://www.w3.org/2005/Atom">
    <entry><title>Fir Grove joins the Techstars accelerator</title>
    <link rel="self" href="/self"/><link rel="alternate" href="/batch"/>
    <published>2026-01-05</published></entry>
    <entry><title>Acme migrates to a new platform</title><link href="/upgrade"/></entry>
    <entry><title>New art workshop in spring</title><link href="/event"/><updated>2026-05-01</updated></entry>
    <entry><title>Acme announces a new office</title><link href="/new"/></entry>
    </feed>"""
    _site(monkeypatch, {ROOT: body}, mime="application/atom+xml")
    rows = watch(ROOT)
    assert [r["kind"] for r in rows] == ["accelerator", "technology", "event", "news"]
    assert rows[0]["url"] == ROOT + "batch" and rows[0]["published"] == "2026-01-05"
    assert rows[2]["published"] == ""


def test_short_acronyms_do_not_match_arbitrary_words(monkeypatch):
    _site(monkeypatch, {ROOT: "<h3>Rain predicted for Tuesday</h3><h2>New AI research</h2>"})
    assert [row["title"] for row in watch(ROOT, "AI")] == ["New AI research"]


def test_html_custom_watch_and_duplicate_headings(monkeypatch):
    _site(
        monkeypatch,
        {
            ROOT: '<nav><a href="/careers">We are hiring</a></nav><h2><a href="/faq">Read our visa bulletin</a></h2>'
        },
    )
    assert watch(ROOT) == []
    result = watch(ROOT, ["visa bulletin"])
    assert len(result) == 1 and result[0]["kind"] == "custom"
    assert result[0]["url"] == ROOT + "faq"


@pytest.mark.parametrize(
    "control",
    [
        '<meta name="robots" content="index, nofollow"><a href="/about">About us</a>',
        '<meta name="ReachlyBot" content="nofollow"><a href="/contact">Contact us</a>',
        '<a rel="external NOFOLLOW" href="/contact">Contact us</a>',
    ],
)
def test_nofollow_stops_secondary_crawls(monkeypatch, control):
    calls = _site(monkeypatch, {ROOT: "<h1>Company</h1>" + control})
    result = research(ROOT)
    assert len(result["sources"]) == 1 and calls == [ROOT + "robots.txt", ROOT]


def test_structured_hiring_and_news_sources(monkeypatch):
    items = [
        {
            "@type": "JobPosting",
            "title": "Site Reliability Engineer",
            "url": "/jobs/sre",
            "datePosted": "2026-05-01",
        },
        {"@type": "JobPosting", "title": "Old vacancy", "url": "/old", "validThrough": "2002-01-01"},
        {"@type": "JobPosting", "title": "Unrelated company job", "url": "https://elsewhere.org/job"},
        {
            "@type": "NewsArticle",
            "headline": "Fir Grove announces a name change",
            "datePublished": "2026-01-02",
        },
        {"@type": ["Event", "BusinessEvent"], "name": "Summer founders day", "startDate": "2026-07-01"},
    ]
    body = '<script type="application/ld+json">' + json.dumps(items) + "</script>"
    _site(monkeypatch, {ROOT: body})
    events = watch(ROOT)
    assert [r["kind"] for r in events] == ["hiring", "news", "event"]
    assert events[0]["url"] == ROOT + "jobs/sre" and events[0]["published"] == "2026-05-01"
    assert events[2]["published"] == ""  # An event date is not a publication date.
    assert [r["title"] for r in watch(ROOT, ["hiring"])] == ["Site Reliability Engineer"]


@pytest.mark.parametrize(
    "payload",
    [
        '<?xml version="1.0"?><!DOCTYPE test [<!ENTITY file SYSTEM "file:///fake-secret">]><rss><item><title>&file;</title></item></rss>',
        '<!DOCTYPE test [<!ENTITY ext SYSTEM "https://unrelated.example.org/info">]><feed>&ext;</feed>',
        "<rss><item>",
        "<other><entry>Not RSS</entry></other>",
    ],
)
def test_reject_malformed_feeds_and_external_entities(monkeypatch, payload):
    calls = _site(monkeypatch, {ROOT: payload}, mime="text/xml")
    with pytest.raises(SourceError, match="RSS"):
        watch(ROOT)
    assert calls == [ROOT + "robots.txt", ROOT]
