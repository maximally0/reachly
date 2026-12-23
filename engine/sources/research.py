"""Source-first business research, using page metadata, schema.org and visible excerpts."""

import re
import time
from collections.abc import Iterable
from typing import Any
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup, Tag

from .criteria import clean, sector
from .pages import PublicSite, domain, evidence_link, one_or_many, parse_html, schema_items
from .signals import page_signals
from .transport import SourceError, now
from .verification import normalize_email

_ORGS = {
    "Organization",
    "Corporation",
    "LocalBusiness",
    "ProfessionalService",
    "EducationalOrganization",
    "LegalService",
    "Attorney",
    "AccountingService",
    "MedicalOrganization",
    "FinancialService",
    "RealEstateAgent",
    "Restaurant",
    "Hotel",
    "OnlineStore",
    "Dentist",
    "EmploymentAgency",
}
_INDUSTRIES = {
    "LegalService": "Legal services",
    "Attorney": "Legal services",
    "AccountingService": "Accounting",
    "MedicalOrganization": "Health care",
    "FinancialService": "Financial services",
    "RealEstateAgent": "Real estate",
    "Restaurant": "Restaurants",
    "Hotel": "Hospitality",
    "OnlineStore": "E-commerce",
    "Dentist": "Dental",
    "EmploymentAgency": "Recruitment",
}
# Require a complete visible token. Matching a suffix of an unusual or malformed
# address could silently invent a different recipient at the same company.
_EMAIL = re.compile(
    r"(?:^|(?<=[\s<(\[:,;]))[\w.!#$%&'*+/=?^\x60{|}~-]{1,64}@"
    r"[\w.-]{1,235}\.[a-zA-Z]{2,63}(?=$|[\s>\]),;!?]|\.(?:\s|$))"
)
_SERVICE_HEADER = re.compile(
    r"^(?:(?:our |featured |legal |core )?(?:products|services|solutions|practice areas)|what we do)$",
    re.I,
)
_CONTACT_SCHEMA = re.compile(r"(?:^|\s)https?://schema\.org/(?:Person|ContactPoint)/?(?:\s|$)")
_PRIVATE = {
    "abuse",
    "postmaster",
    "unsubscribe",
    "webmaster",
    "dmarc",
    "noreply",
    "no-reply",
    "privacy",
    "security",
    "legalnotice",
    "support-ticket",
    "do-not-reply",
    "donotreply",
    "mailer-daemon",
}


def _meta(soup: BeautifulSoup, *names: str) -> str:
    for name in names:
        tag = soup.find("meta", attrs={"property": name}) or soup.find("meta", attrs={"name": name})
        if tag and (value := clean(tag.get("content"), 800)):
            return value
    return ""


def _text(tag: Tag | None, length: int = 220) -> str:
    return clean(tag.get_text(" ", strip=True), length) if tag else ""


def _about_links(soup: BeautifulSoup, url: str) -> list[str]:
    choices = {}
    for link in soup.find_all("a", href=True, limit=240):
        if "nofollow" in {rel.casefold() for rel in link.get("rel", [])}:
            continue
        href = evidence_link(url, link["href"])
        if not href or href == url or domain(href) != domain(url):
            continue
        parts = urlsplit(href)
        if parts.query or parts.path.count("/") > 4:
            continue
        label = " ".join((_text(link, 70), parts.path)).casefold()
        if re.search(
            r"\b(?:unsubscribe|login|logout|register|account|download|book|delete|submit|admin|sign)\b",
            label,
        ):
            continue
        for key, pattern in (
            ("contact", r"contact(?: us)?|our team|leadership|our people|attorneys"),
            ("business", r"about(?: us)?|our services|what we do|practice areas|products"),
        ):
            if key not in choices and re.search(rf"\b(?:{pattern})\b", label):
                choices[key] = href
                break
    return list(dict.fromkeys(choices.values()))[:2]


def _products(item: dict[str, Any]) -> Iterable[str]:
    for offer in one_or_many(item.get("makesOffer"))[:20]:
        if isinstance(offer, dict):
            offered = offer.get("itemOffered") or offer
            if isinstance(offered, dict):
                yield clean(offered.get("name"), 120)
    catalog = item.get("hasOfferCatalog")
    if isinstance(catalog, dict):
        for product in one_or_many(catalog.get("itemListElement"))[:20]:
            if isinstance(product, dict):
                offered = product.get("itemOffered") or product
                if isinstance(offered, dict):
                    yield clean(offered.get("name"), 120)


def _visible_services(soup: BeautifulSoup) -> Iterable[str]:
    for heading in soup.find_all(["h1", "h2", "h3", "h4"], limit=45):
        if _SERVICE_HEADER.fullmatch(_text(heading)):
            block = heading.find_next_sibling(["ul", "ol", "div"])
            if block:
                for item in block.find_all(["li", "h3", "h4"], limit=10):
                    value = _text(item, 125)
                    if 2 <= len(value) <= 120:
                        yield value
    for link in soup.find_all("a", href=True, limit=240):
        if re.search(r"/(?:services|practice-areas|products|solutions)/[^/?#]+", link["href"], re.I):
            label = _text(link)
            if 3 <= len(label) <= 95 and not re.fullmatch(
                r"(?:read|view|learn|show|see|find out) more|explore|details|all services", label, re.I
            ):
                yield label


def _contact_cards(soup: BeautifulSoup) -> Iterable[dict[str, Any]]:
    """Read directly attributed schema.org microdata, never nearby or nested contact details."""
    for card in soup.find_all(attrs={"itemscope": True, "itemtype": _CONTACT_SCHEMA}, limit=45):
        fields: dict[str, set[str]] = {}
        for tag in card.find_all(attrs={"itemprop": True}, limit=45):
            if tag.has_attr("itemscope") or tag.find_parent(attrs={"itemscope": True}) is not card:
                continue
            if tag.name in {"a", "area", "link"}:
                href = str(tag.get("href", ""))
                if not href.lower().startswith("mailto:"):
                    continue
                value = unquote(href[7:].split("?")[0])
            elif tag.name == "meta":
                value = str(tag.get("content", ""))
            elif tag.name == "data":
                value = str(tag.get("value", ""))
            elif tag.find(attrs={"itemscope": True}):
                continue
            else:
                value = tag.get_text(" ", strip=True)
            if not value or len(value) > 280:
                continue
            for prop in str(tag["itemprop"]).split():
                if prop in {"name", "jobTitle", "contactType", "email"}:
                    fields.setdefault(prop, set()).add(value)
        # A card naming several people cannot reliably bind an email to any one of them.
        if "email" in fields and all(len(options) == 1 for options in fields.values()):
            kind = "ContactPoint" if "/ContactPoint" in str(card["itemtype"]) else "Person"
            yield {"@type": kind, **{key: next(iter(options)) for key, options in fields.items()}}


def _merge_contact(book: dict[str, dict[str, Any]], contact: dict[str, Any]) -> None:
    key = contact["email"]
    if contact.get("ambiguous"):
        book[key] = contact
        return
    prior = book.get(key)
    if prior:
        if prior.get("ambiguous"):
            return
        if prior["name"] and contact["name"] and prior["name"].casefold() != contact["name"].casefold():
            book[key] = {**prior, "name": "", "role": "", "confidence": 72, "ambiguous": True}
            return
    if not prior or contact["confidence"] > prior["confidence"]:
        book[key] = contact


def _extract(soup: BeautifulSoup, url: str) -> dict[str, Any]:
    title = _text(soup.title)
    org_name = _meta(soup, "og:site_name")
    description = _meta(soup, "description", "og:description", "twitter:description")
    position = _text(soup.find("h1"), 350)
    contacts: dict[str, dict[str, Any]] = {}
    services: list[str] = []
    industry = ""

    def record(raw: object, confidence: int, name: str = "", role: str = "") -> None:
        address = raw.strip().removeprefix("mailto:") if isinstance(raw, str) else ""
        if (
            not address
            or "@" not in address
            or (len(contacts) >= 12 and address.lower() not in contacts)
        ):
            return
        email = normalize_email(address)
        if not email or email.rsplit("@", 1)[1].removeprefix("www.") != domain(url):
            return
        local_part = email.split("@", 1)[0].lower()
        if local_part.split("+", 1)[0] in _PRIVATE or local_part.endswith((".png", ".jpg")):
            return
        key = email.lower()
        _merge_contact(
            contacts,
            {
                "email": key,
                "name": name,
                "role": role,
                "source": url,
                "confidence": confidence,
            },
        )

    def person(node: object) -> None:
        if isinstance(node, dict):
            label = clean(node.get("name"), 140)
            role = clean(node.get("jobTitle") or node.get("contactType"), 140)
            if "@" in label:
                label = ""
            if "ContactPoint" in one_or_many(node.get("@type")):
                role, label = role or label, ""
            for address in one_or_many(node.get("email"))[:3]:
                record(address, 96 if label else 90, label, role)

    for item in schema_items(soup):
        types = [kind for kind in one_or_many(item.get("@type")) if isinstance(kind, str)]
        if "Person" in types or "ContactPoint" in types:
            person(item)
        if "Product" in types or "Service" in types:
            services.append(clean(item.get("name"), 120))
        if not _ORGS.intersection(types):
            continue
        if item.get("url") and domain(evidence_link(url, item.get("url"))) != domain(url):
            continue
        org_name = org_name or clean(item.get("name"), 140)
        description = description or clean(item.get("description"), 800)
        position = position or clean(item.get("slogan"), 350)
        industry = industry or clean(item.get("industry"), 120)
        industry = industry or next((_INDUSTRIES[t] for t in types if t in _INDUSTRIES), "")
        services.extend(_products(item))
        for key in ("employee", "founder", "contactPoint", "member"):
            for employee in one_or_many(item.get(key))[:20]:
                person(employee)
        for address in one_or_many(item.get("email"))[:5]:
            record(address, 90)
    for card in _contact_cards(soup):
        person(card)
    # An email attributed to a named person must come from the same structured record.
    for link in soup.find_all("a", href=re.compile(r"^mailto:", re.I), limit=30):
        address = unquote(link["href"][7:].split("?")[0])
        record(address, 88)
    for match in _EMAIL.finditer(soup.get_text(" ", strip=True)[:150000]):
        record(match.group(), 72)
    services.extend(_visible_services(soup))
    main = soup.find("main") or soup
    if not description:
        for paragraph in main.find_all("p", limit=35):
            text = _text(paragraph, 650)
            if len(text) >= 50 and not re.search(
                r"cookies?|privacy policy|accept all|javascript", text, re.I
            ):
                description = text
                break
    if not description:
        description = position or _meta(soup, "og:title")
    company = org_name or re.split(r"\s+(?:[|–—-]|::)\s+", title)[0]
    if clean(company).casefold() in {"home", "welcome", "about", "about us", "contact", "contact us"}:
        company = ""
    return {
        "company": clean(company, 140),
        "description": description,
        "industry": industry,
        "positioning": position,
        "services": list(dict.fromkeys(x for x in services if x))[:10],
        "contacts": sorted(contacts.values(), key=lambda c: -c["confidence"]),
        "signals": page_signals(soup, url),
        "source": {"url": url, "title": title or domain(url), "excerpt": description[:480]},
    }


def research(url: str) -> dict[str, Any]:
    """Read the selected page plus at most two same-site business/contact pages."""
    site = PublicSite(url)
    first = site.read(site.url)
    soup = parse_html(first)
    pages = [_extract(soup, first.url)]
    skipped: list[dict[str, str]] = []
    for target in _about_links(soup, first.url):
        if time.monotonic() + 1 >= site.deadline:
            break
        try:
            page = site.read(target)
            if all(page.url != prior["source"]["url"] for prior in pages):
                pages.append(_extract(parse_html(page), page.url))
        except SourceError as exc:
            skipped.append({"url": target, "reason": str(exc)})
            if exc.retryable:
                break

    provenance: dict[str, str] = {}
    values: dict[str, Any] = {}
    for key in ("company", "description", "industry", "positioning"):
        values[key] = ""
        for page in pages:
            if page[key]:
                values[key] = page[key]
                provenance[key] = page["source"]["url"]
                break
    contacts: dict[str, dict[str, Any]] = {}
    services: dict[str, str] = {}
    events: dict[str, dict[str, str]] = {}
    for page in pages:
        for contact in page["contacts"]:
            _merge_contact(contacts, contact)
        for service in page["services"]:
            services.setdefault(service, page["source"]["url"])
        for event in page["signals"]:
            events.setdefault(event["title"].casefold(), event)
    if services:
        provenance["services"] = next(iter(services.values()))
    inferred = {}
    if not values["industry"]:
        label = sector(
            " ".join([values["company"], values["description"], values["positioning"], *services])
        )
        if label:
            inferred["industry"] = label
    # Coverage measures which fields have evidence.
    coverage = sum(
        weight
        for key, weight in (("company", 20), ("description", 30), ("industry", 10), ("positioning", 10))
        if values[key]
    )
    coverage += 15 * bool(services) + 10 * bool(contacts) + 5 * (len(pages) > 1)
    if (
        not any(values[key] for key in ("description", "industry", "positioning"))
        and not contacts
        and not services
    ):
        raise SourceError("No readable business evidence. Choose a static About or Contact page.")
    return {
        **values,
        "company": values["company"] or site.domain,
        "domain": site.domain,
        "website": first.url,
        "research_date": now(),
        "confidence": coverage,
        "sources": [page["source"] for page in pages],
        "provenance": provenance,
        "skipped": skipped,
        "inferred": inferred,
        "contacts": sorted(contacts.values(), key=lambda c: -c["confidence"])[:12],
        "services": list(services)[:12],
        "service_sources": dict(list(services.items())[:12]),
        "signals": list(events.values())[:12],
    }
