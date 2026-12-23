"""Bounded company discovery. Each candidate carries the actual source and match evidence."""

import re
import time
from collections.abc import Iterable
from typing import Any
from urllib.parse import urlencode, urlsplit

from bs4 import BeautifulSoup

from .criteria import COUNTRIES, clean, country_id, parse_icp, score_lead
from .transport import SourceError, api_request, endpoint_url, safe_url

_WIKIDATA = "https://www.wikidata.org/w/api.php"
_DIRECTORY_QUERIES = {
    "Immigration law": "immigration law", "Law": "law firm", "Software": "software company",
    "Accounting": "accounting firm", "Recruitment": "recruitment company",
    "Marketing": "marketing agency", "Venture capital": "venture capital firm",
    "Financial services": "financial services", "Architecture": "architecture firm",
    "Consulting": "consulting firm", "Real estate": "real estate company",
    "Health care": "healthcare company", "Construction": "construction company",
    "Hospitality": "hotel", "Restaurants": "restaurant", "Education": "education",
    "E-commerce": "e-commerce company",
}
# Discard people, products and works occasionally returned by broad directory terms.
_NOT_ORGANIZATIONS = {"Q5", "Q7397", "Q571", "Q11424", "Q5398426", "Q7889", "Q15416", "Q17537576"}
_DIRECTORIES = {
    "wikipedia.org", "wikidata.org", "linkedin.com", "facebook.com", "instagram.com", "youtube.com",
    "x.com", "twitter.com", "reddit.com", "pinterest.com", "yelp.com", "crunchbase.com", "glassdoor.com",
}


def _candidate(url: str, company: str, description: str, source: str) -> dict[str, Any] | None:
    if not isinstance(url, str) or not url.lower().startswith(("https://", "http://")):
        return None
    try:
        # Some official website statements still use HTTP. Only offer HTTPS for research.
        website = safe_url(re.sub(r"^http://", "https://", url, flags=re.I))
    except SourceError:
        return None
    domain = urlsplit(website).netloc.removeprefix("www.")
    if any(domain == d or domain.endswith("." + d) for d in _DIRECTORIES):
        return None
    return {
        "company": clean(company, 140) or domain,
        "domain": domain,
        "website": website,
        "description": clean(description, 700),
        "source": source or website,
        "industry": "",
        "country": "",
    }


def _web_text(value: object) -> str:
    fragment = clean(value, 2048)
    if "<" not in fragment:
        return fragment
    return BeautifulSoup(fragment, "html.parser").get_text(" ", strip=True)


def _web_results(
    query: str, provider: str, endpoint: str, api_key: str, limit: int
) -> Iterable[dict[str, Any]]:
    if provider == "brave":
        if not api_key:
            raise SourceError("Add a Brave Search API key before searching.")
        url = "https://api.search.brave.com/res/v1/web/search?" + urlencode(
            {"q": query, "count": min(20, limit), "result_filter": "web", "text_decorations": "false"}
        )
        body, _ = api_request(url, headers={"X-Subscription-Token": api_key})
        web = body.get("web", {})
        rows = web.get("results", []) if isinstance(web, dict) else None
    else:
        url = endpoint_url(endpoint, "/search") + "?" + urlencode({"q": query, "format": "json"})
        try:
            body, _ = api_request(url, headers={"Authorization": f"Bearer {api_key}"} if api_key else {})
        except SourceError as exc:
            if "403" in str(exc):
                raise SourceError("Check SearXNG permissions and enable JSON under search.formats.") from None
            raise
        rows = body.get("results")
        if not rows and body.get("unresponsive_engines"):
            raise SourceError("SearXNG did not receive search results. Check its engines.", retryable=True)
    if not isinstance(rows, list):
        raise SourceError("The search provider did not return a results list.")
    for row in rows[:50]:
        if not isinstance(row, dict):
            continue
        title = _web_text(row.get("title"))
        # A result title is evidence, not an authenticated legal company name.
        description = _web_text(row.get("description") or row.get("content"))
        entry = _candidate(row.get("url", ""), title, description, "")
        if entry:
            entry["name_source"] = "Search result title" if title else "Website domain"
            yield entry


def _directory_request(deadline: float, **params: Any) -> dict[str, Any]:
    query = urlencode({"format": "json", "maxlag": 5, **params})
    body, headers = api_request(_WIKIDATA + "?" + query, deadline=deadline, limit=4_194_304)
    if "error" in body:
        if isinstance(body["error"], dict) and body["error"].get("code") in {"maxlag", "ratelimited"}:
            delay = headers.get("retry-after", "")
            raise SourceError(
                "Wikidata is busy. Retry shortly.", retryable=True,
                retry_after=int(delay) if re.fullmatch(r"\d{1,8}", delay) else 10,
            )
        raise SourceError("Wikidata could not process the query. Try again later.", retryable=True)
    return body


def _claims(entity: dict[str, Any], field: str) -> list[Any]:
    statements = entity.get("claims", {}).get(field, [])
    usable = [item for item in statements if item.get("rank") != "deprecated"]
    preferred = [item for item in usable if item.get("rank") == "preferred"]
    return [
        item.get("mainsnak", {}).get("datavalue", {}).get("value")
        for item in preferred or usable
    ]


def _wikidata(criteria: dict[str, Any], limit: int) -> Iterable[dict[str, Any]]:
    deadline = time.monotonic() + 20
    industry = criteria["industry"]
    country = country_id(criteria["country"])
    # Search the directory for a company type. Rank finer details locally so a missing
    # headcount or a short description doesn't silently exclude a good candidate.
    words = _DIRECTORY_QUERIES.get(industry) or " ".join(criteria["keywords"][:4])
    if not words:
        raise SourceError("Add a company name or business type to your search.")
    terms = [words, "haswbstatement:P856", "-haswbstatement:P31=Q5"]
    if industry in {"Law", "Immigration law"}:
        terms.append("haswbstatement:P31=Q613142")
    if country:
        terms.append(f"haswbstatement:P17={country}")
    results = _directory_request(
        deadline, action="query", list="search", srnamespace=0, srsearch=" ".join(terms),
        srlimit=min(30, limit * 2), srprop="", formatversion=2,
    )
    try:
        ids = [row["title"] for row in results["query"]["search"] if re.fullmatch(r"Q\d+", row["title"])]
    except (TypeError, KeyError):
        raise SourceError("Wikidata returned an unexpected search result.") from None
    if not ids:
        return
    data = _directory_request(
        deadline, action="wbgetentities", ids="|".join(ids[:30]), props="labels|descriptions|claims",
        languages="en|mul",
    )
    entities = data.get("entities")
    if not isinstance(entities, dict):
        raise SourceError("Wikidata did not return directory records.")
    for entity_id in ids:
        entity = entities.get(entity_id)
        if not isinstance(entity, dict) or "missing" in entity:
            continue
        classes = {item.get("id") for item in _claims(entity, "P31") if isinstance(item, dict)}
        if classes & _NOT_ORGANIZATIONS or _claims(entity, "P576"):
            continue
        names = entity.get("labels", {})
        label = (names.get("en") or names.get("mul") or {}).get("value")
        description = entity.get("descriptions", {}).get("en", {}).get("value")
        source = "https://www.wikidata.org/wiki/" + entity_id
        for url in _claims(entity, "P856"):
            entry = _candidate(url, label, description, source)
            if not entry:
                continue
            entry["name_source"] = "Wikidata label" if label else "Website domain"
            for record in _claims(entity, "P17"):
                if isinstance(record, dict) and record.get("id") in COUNTRIES:
                    entry["country"] = COUNTRIES[record["id"]][0]
                    break
            if "Q613142" in classes:
                entry["industry"] = "Law firm"
            counts = _claims(entity, "P1128")
            # Conflicting historical statements are not a reliable current headcount.
            if len(counts) == 1 and isinstance(counts[0], dict):
                amount = str(counts[0].get("amount", "")).removeprefix("+")
                if re.fullmatch(r"\d{1,8}", amount):
                    entry["employees"] = int(amount)
            yield entry
            break


def _provided(value: str) -> Iterable[dict[str, Any]]:
    for token in re.split(r"[\s,;]+", value.strip()):
        if token:
            website = safe_url(token, bare=True)
            entry = _candidate(website, "", "", website)
            if entry:
                entry["name_source"] = "Website domain"
                yield entry


def discover(
    query: str, provider: str = "wikidata", endpoint: str = "", api_key: str = "", limit: int = 10
) -> list[dict[str, Any]]:
    """Return up to 30 unique domains (20 with Brave), sorted by explicit match evidence."""
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 30:
        raise SourceError("Choose between 1 and 30 companies per search.")
    criteria = parse_icp(query)
    if provider == "urls":
        candidates = _provided(query)
    elif provider == "wikidata":
        candidates = _wikidata(criteria, limit)
    elif provider in {"searxng", "brave"}:
        if not criteria["search_query"]:
            raise SourceError("Enter a company type, name or location.")
        candidates = _web_results(criteria["search_query"], provider, endpoint, api_key, limit)
    else:
        raise SourceError("Choose a supported discovery source.")
    domains: dict[str, dict[str, Any]] = {}
    for item in candidates:
        if provider == "urls":
            item.update(score=0, reasons=["Website supplied directly. Research it to check the fit."])
        else:
            item.update(score_lead(item, criteria))
        item["provider"] = provider
        if item["domain"] not in domains or domains[item["domain"]]["score"] < item["score"]:
            domains[item["domain"]] = item
    return sorted(domains.values(), key=lambda candidate: -candidate["score"])[:limit]
