"""Extract dated watchlist evidence from RSS, Atom and public HTML headlines."""

import re
from collections.abc import Iterable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from html import unescape
from xml.etree.ElementTree import ParseError

from bs4 import BeautifulSoup
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

from .criteria import clean
from .pages import FEEDS, PublicSite, evidence_link, parse_html
from .transport import SourceError, now

# Each pattern labels a potential signal, never a verified business conclusion.
_PATTERNS = {
    "funding": r"(?:raises?|raised|secures?|secured|closes?) (?:[$€£₹]|[\d.]+ (?:million|billion)|.*?(?:round|funding))|series [a-f] (?:round|financing)|seed funding",
    "hiring": r"(?:(?:we['’]re|we are|now|is|currently) hiring|^hiring\b|hiring (?:a |an |for |in |across |now)|job openings?|open positions?|open roles?|vacancies)",
    "leadership": r"(?:appoints?|appointed|welcomes? (?:its |a )?new|named (?:ceo|president|director|chair)|steps down (?:as|from)|new (?:ceo|chair|partner|chief))",
    "accelerator": r"(?:joins?|accepted (?:into|to)|selected (?:by|for)|admitted (?:into|to)|graduates? from).*(?:accelerator|incubator|y combinator|techstars|batch|cohort)",
    "technology": r"(?:migrates? to|migrated to|adopts?|adopted|integrates? with|switches to|moves to|powered by) ",
    "event": r"(?:webinar|conference|summit|workshop|meetup|symposium|roundtable)\b",
    "news": r"(?:launch(?:es|ed)|announces?|acquires?|acquired|merges? with|opens? (?:a |its )?new|expands? (?:its|into)|partners? with|introduces?)\b",
}
SIGNAL_KINDS = tuple(_PATTERNS)


def _published(value: str) -> str:
    if not value:
        return ""
    try:
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError:
            parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            # A date without an offset is not a known UTC instant.
            return parsed.date().isoformat()
        return parsed.astimezone(UTC).isoformat(timespec="seconds")
    except (TypeError, ValueError, OverflowError):
        return ""


def _entries(
    records: Iterable[tuple[str, str, str]], keywords: Iterable[str] | str | None
) -> list[dict[str, str]]:
    selected = keywords.split(",") if isinstance(keywords, str) else (keywords or [])
    terms = [clean(term, 80).casefold() for term in selected if clean(term, 80)][:25]
    seen: set[str] = set()
    events: list[dict[str, str]] = []
    timestamp = now()
    for raw, url, date in records:
        title = clean(raw, 250)
        key = title.casefold()
        if len(title) < 5 or key in seen:
            continue
        kind = next((k for k, p in _PATTERNS.items() if re.search(r"\b(?:" + p + ")", key)), "")
        if terms:
            if not any(word == kind or word in key for word in terms):
                continue
            kind = kind or "custom"
        if kind:
            events.append({"kind": kind, "title": title, "url": url, "published": _published(date), "observed": timestamp})
            seen.add(key)
            if len(events) >= 12:
                break
    return events


def _xml_titles(body: bytes, url: str) -> Iterable[tuple[str, str, str]]:
    try:
        root = ElementTree.fromstring(body, forbid_dtd=True)
    except (DefusedXmlException, ParseError, ValueError, LookupError):
        raise SourceError("Choose a valid RSS or Atom feed without external entities.") from None
    if root.tag.rsplit("}", 1)[-1].lower() not in {"feed", "rss", "rdf"}:
        raise SourceError("Choose an RSS or Atom feed.")
    for tag in root.iter():
        if tag.tag.rsplit("}", 1)[-1] not in {"item", "entry"}:
            continue
        fields: dict[str, str] = {}
        for child in tag:
            name = child.tag.rsplit("}", 1)[-1]
            if name == "link" and child.get("rel", "alternate") == "alternate":
                fields["link"] = child.get("href") or (child.text or "")
            elif name in {"title", "pubDate", "published", "updated", "date"}:
                fields[name] = "".join(child.itertext())
        title = unescape(fields.get("title", ""))
        if "<" in title:
            title = BeautifulSoup(title[:1024], "html.parser").get_text(" ", strip=True)
        date = next((fields[name] for name in ("published", "pubDate", "date", "updated") if fields.get(name)), "")
        yield title, evidence_link(url, fields.get("link")) or url, date


def _html_titles(soup: BeautifulSoup, url: str) -> Iterable[tuple[str, str, str]]:
    for tag in soup.find_all(["h1", "h2", "h3", "h4", "a"], limit=350):
        if tag.find_parent(["nav", "footer", "aside"]):
            continue
        title = tag.get_text(" ", strip=True)
        link = tag if tag.name == "a" else tag.find("a") or tag.find_parent("a")
        target = evidence_link(url, link.get("href") if link else "") or url
        article = tag.find_parent(["article", "li"])
        stamp = article.find("time") if article else None
        date = stamp.get("datetime") or stamp.get_text(strip=True) if stamp else ""
        yield title, target, clean(date, 80)


def page_signals(
    soup: BeautifulSoup, url: str, keywords: Iterable[str] | str | None = None
) -> list[dict[str, str]]:
    return _entries(_html_titles(soup, url), keywords)


def watch(url: str, keywords: Iterable[str] | str | None = None) -> list[dict[str, str]]:
    """Return up to twelve matching headlines. Date of observation is always distinct."""
    site = PublicSite(url)
    response = site.read(site.url, feeds=True)
    if response.mime in FEEDS:
        return _entries(_xml_titles(response.body, response.url), keywords)
    return page_signals(parse_html(response), response.url, keywords)
