"""A small crawler for public pages and feeds with an explicit, per-host robots policy."""

import json
import math
import re
import time
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
from protego import Protego

from .transport import BOT, Response, SourceError, fetch, safe_url

_REDIRECTS = {301, 302, 303, 307, 308}
HTML = {"text/html", "application/xhtml+xml"}
FEEDS = {"application/atom+xml", "application/rss+xml", "application/xml", "text/xml"}
_BLOCK = re.compile(r"\b(?:none|noindex|noarchive|nosnippet|noai)\b", re.I)
_UNAVAILABLE = re.compile(
    r"^(?:just a moment|attention required|access denied|robot check|captcha|verify you are human|"
    r"403 forbidden|404|page not found|website unavailable)\b",
    re.I,
)


def domain(url: str) -> str:
    return urlsplit(url).netloc.removeprefix("www.")


def evidence_link(url: str, href: object) -> str:
    if not href or not isinstance(href, str):
        return ""
    try:
        return safe_url(urljoin(url, href.strip()))
    except ValueError:
        return ""


def _redirect(response: Response) -> str:
    target = evidence_link(response.url, response.headers.get("location"))
    if not target or domain(target) != domain(response.url):
        raise SourceError(
            "The page redirects outside its HTTPS domain. Review the destination directly."
        )
    return target


def _rules(host: str, deadline: float) -> Protego:
    url = f"https://{host}/robots.txt"
    for _ in range(6):
        response = fetch(url, deadline=deadline, limit=524288)
        if response.status in _REDIRECTS:
            url = _redirect(response)
            continue
        if response.status in {404, 410}:
            return Protego.parse("")
        if response.status in {401, 403}:
            raise SourceError("The website restricted access to its crawler policy.")
        response.check()
        text = response.text.removeprefix("\ufeff")
        directives = [
            line.strip()
            for line in text.splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        if (
            re.search(r"<(?:html|!doctype|head|body)\b", text[:1024], re.I)
            or "\x00" in text
            or "\ufffd" in text
            or (
                directives
                and not any(re.match(r"user-agent\s*:\s*[^#\s]", line, re.I) for line in directives)
                and not all(re.match(r"sitemap\s*:", line, re.I) for line in directives)
            )
        ):
            raise SourceError("Could not read this site's crawler policy. Choose a different source.")
        try:
            return Protego.parse(text)
        except (ValueError, OverflowError, RecursionError):
            raise SourceError("Could not parse this site's crawler policy.") from None
    raise SourceError("Too many redirects while checking the site's crawler policy.")


def _interval(policy: Protego) -> float:
    delay = policy.crawl_delay(BOT) or 0
    rate = policy.request_rate(BOT)
    if rate:
        if rate.requests <= 0:
            raise SourceError("The website does not allow automated requests.")
        if rate.seconds > 15 * rate.requests:
            raise SourceError("The site's request interval exceeds the research time budget.")
        delay = max(delay, rate.seconds / rate.requests)
    if not math.isfinite(delay) or delay > 15:
        raise SourceError("The site's crawl delay exceeds the research time budget.")
    visit = policy.visit_time(BOT)
    current = datetime.now(UTC).time()
    for window in (visit, rate):
        if window and window.start_time and window.end_time:
            start, end = window.start_time, window.end_time
            allowed = start <= current <= end if start <= end else current >= start or current <= end
            if not allowed:
                raise SourceError("This is outside the website's permitted crawling window.")
    return max(0.75, delay)


class PublicSite:
    """All requests share a deadline and may only visit the original host or its www alias."""

    def __init__(self, url: str) -> None:
        self.url = safe_url(url, bare=True)
        self.domain = domain(self.url)
        self.deadline = time.monotonic() + 20
        self._policies: dict[str, Protego] = {}

    def read(self, url: str, *, feeds: bool = False) -> Response:
        for _ in range(6):
            url = safe_url(url)
            if domain(url) != self.domain:
                raise SourceError("Only links within the selected website can be researched.")
            host = urlsplit(url).netloc
            if host not in self._policies:
                self._policies[host] = _rules(host, self.deadline)
            rules = self._policies[host]
            if not rules.can_fetch(url, BOT):
                raise SourceError("This page is excluded by robots.txt. Choose a permitted source.")
            response = fetch(
                url,
                deadline=self.deadline,
                interval=_interval(rules),
                headers={
                    "Accept": "text/html, application/xhtml+xml, application/rss+xml, application/atom+xml, application/xml, text/xml"
                },
            )
            if response.status in _REDIRECTS:
                url = _redirect(response)
                continue
            response.check()
            if response.mime not in HTML and not (feeds and response.mime in FEEDS):
                raise SourceError("Choose a public HTML page or a supported XML feed.")
            if _BLOCK.search(response.headers.get("x-robots-tag", "")):
                raise SourceError("The website restricts reuse of this page.")
            return response
        raise SourceError("Too many redirects. Enter a direct page address.")


def parse_html(response: Response) -> BeautifulSoup:
    """No JavaScript execution, rendering, external entities or subresource requests."""
    text = response.text
    if text.count("<") > 30000:
        raise SourceError("This document contains too many elements. Choose a smaller page.")
    try:
        soup = BeautifulSoup(text, "html.parser")
    except (ValueError, AssertionError, RecursionError):
        raise SourceError("The page could not be parsed safely.") from None
    if soup.title and _UNAVAILABLE.match(soup.title.get_text(strip=True)):
        raise SourceError(
            "This page requires a browser or restricts access. Choose a permitted static source."
        )
    robots = [response.headers.get("x-robots-tag", "")]
    for tag in soup.find_all("meta"):
        if str(tag.get("name", "")).lower() in {"robots", BOT.lower()}:
            robots.append(str(tag.get("content", "")))
    for policy in robots:
        if _BLOCK.search(policy):
            raise SourceError("The website restricts reuse of this page.")
    if any(re.search(r"\bnofollow\b", policy, re.I) for policy in robots):
        for link in soup.find_all("a", href=True):
            link["rel"] = ["nofollow"]
    for tag in soup.find_all(["style", "iframe", "noscript", "template", "svg", "form", "script"]):
        if tag.attrs and tag.name == "script" and tag.get("type") == "application/ld+json":
            continue
        tag.decompose()
    for tag in soup.select("[hidden], [aria-hidden='true' i]"):
        tag.decompose()
    for tag in soup.find_all(
        style=re.compile(r"(?:display\s*:\s*none|visibility\s*:\s*hidden)\b", re.I)
    ):
        tag.decompose()
    return soup


def one_or_many(value: Any) -> list[Any]:
    return value if isinstance(value, list) else [value]


def schema_items(soup: BeautifulSoup) -> Iterable[dict[str, Any]]:
    """Read bounded JSON-LD records without following remote contexts or identifiers."""
    for tag in soup.find_all("script", type="application/ld+json", limit=15):
        if not tag.string or len(tag.string) > 120000:
            continue
        try:
            parsed = json.loads(tag.string)
        except (ValueError, RecursionError):
            continue
        for obj in one_or_many(parsed)[:70]:
            if not isinstance(obj, dict):
                continue
            for node in one_or_many(obj.get("@graph", obj))[:100]:
                if not isinstance(node, dict):
                    continue
                yield node
                for key in ("publisher", "mainEntity"):
                    if isinstance(node.get(key), dict):
                        yield node[key]
