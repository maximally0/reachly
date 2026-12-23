"""Explainable English ICP parsing and scoring, also usable on offline/imported records."""

import re
import unicodedata
from typing import Any

from .transport import SourceError

# Names, ISO codes and the Wikidata country identifiers used in directory queries.
COUNTRIES = {
    "Q30": ("United States", "US", "USA", "United States of America", "American"),
    "Q145": ("United Kingdom", "GB", "UK", "Great Britain", "British"),
    "Q16": ("Canada", "CA", "Canadian"),
    "Q668": ("India", "IN", "Indian"),
    "Q183": ("Germany", "DE", "German"),
    "Q142": ("France", "FR", "French"),
    "Q408": ("Australia", "AU", "Australian"),
    "Q334": ("Singapore", "SG"),
    "Q55": ("Netherlands", "NL", "Dutch"),
    "Q27": ("Ireland", "IE", "Irish"),
    "Q17": ("Japan", "JP", "Japanese"),
    "Q148": ("China", "CN", "Chinese"),
    "Q155": ("Brazil", "BR", "Brazilian"),
    "Q38": ("Italy", "IT", "Italian"),
    "Q29": ("Spain", "ES", "Spanish"),
    "Q96": ("Mexico", "MX", "Mexican"),
    "Q39": ("Switzerland", "CH", "Swiss"),
    "Q34": ("Sweden", "SE", "Swedish"),
    "Q884": ("South Korea", "KR"),
    "Q159": ("Russia", "RU"),
    "Q664": ("New Zealand", "NZ"),
    "Q258": ("South Africa", "ZA"),
    "Q878": ("United Arab Emirates", "AE", "UAE"),
    "Q851": ("Saudi Arabia", "SA"),
    "Q928": ("Philippines", "PH"),
    "Q252": ("Indonesia", "ID"),
    "Q36": ("Poland", "PL"),
    "Q40": ("Austria", "AT"),
    "Q35": ("Denmark", "DK"),
    "Q20": ("Norway", "NO"),
    "Q33": ("Finland", "FI"),
    "Q31": ("Belgium", "BE"),
    "Q45": ("Portugal", "PT"),
    "Q232": ("Kazakhstan", "KZ"),
    "Q801": ("Israel", "IL"),
    "Q865": ("Taiwan", "TW"),
    "Q833": ("Malaysia", "MY"),
    "Q218": ("Romania", "RO"),
    "Q843": ("Pakistan", "PK"),
    "Q902": ("Bangladesh", "BD"),
    "Q262": ("Algeria", "DZ"),
    "Q79": ("Egypt", "EG"),
    "Q1033": ("Nigeria", "NG"),
    "Q403": ("Serbia", "RS"),
    "Q213": ("Czech Republic", "CZ", "Czechia"),
    "Q212": ("Ukraine", "UA"),
}

# A sector is a search hint, never a new fact about the prospect.
INDUSTRIES = {
    "Immigration law": r"immigration (?:law|lawyers?|attorneys?|firms?)|visa (?:lawyers?|attorneys?)",
    "Law": r"law firms?|lawyers?|attorneys?|legal services",
    "Accounting": r"accounting|accountan(?:ts?|cy)|cpas?|bookkeeping|tax advisory",
    "Recruitment": r"recrui(?:ters?|ting|tment)|staffing|executive search|talent acquisition",
    "Marketing": r"marketing|advertising|growth agenc(?:y|ies)|seo",
    "Financial services": r"fintech|banks?|banking|financial services|credit unions?",
    "Venture capital": r"venture capital|venture funds?|angel invest(?:ing|ors?)|vcs?",
    "Software": r"saas|software|developer tools?|cloud computing",
    "Health care": r"health ?care|hospitals?|clinics?|medical|dentists?|dental",
    "Real estate": r"real estate|realtors?|property management",
    "Construction": r"construction|builders?|contractors?",
    "Architecture": r"architects?|architecture",
    "Consulting": r"consulting|consultants?|consultanc(?:y|ies)",
    "Hospitality": r"hospitality|hotels?|resorts?",
    "Restaurants": r"restaurants?|cafés?|cafes?",
    "Education": r"education|schools?|universit(?:y|ies)|colleges?|edtech",
    "E-commerce": r"e[- ]?commerce|online shops?|online stores?",
}
_COUNTRY = re.compile(
    r"(?<!\w)("
    + "|".join(
        re.escape(value)
        for value in sorted(
            (v for names in COUNTRIES.values() for v in names if len(v) > 2 or v in {"UK", "US"}),
            key=len,
            reverse=True,
        )
    )
    + r")(?!\w)",
    re.I,
)
_US_STATE = re.compile(
    r",\s*(?:AL|AK|AZ|AR|CA|CO|CT|DE|DC|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|"
    r"MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY)\b"
)
_SKIP = frozenset(
    """
a an and are as at based be between businesses business by cases companies company customers customer
do doing employees employee employ employing find for from give have help i in is it list looking me my of
on or our please people potential prospects prospect provide providers search show specializing specialize
specializes staff targets team teams than that the their they this to want we which who with work working
works would you your that serve serving us firms firm focus focused focusing include including
""".split()
)
_SIZE = re.compile(
    r"\b(?:(?:between|from)\s+)?(\d{1,8})\s*(?:-|to|and|through)\s*(\d{1,8})\s*"
    r"(?:employees?|people|staff|workers?|team members?|headcount|persons?)\b",
    re.I,
)
_SINGLE = re.compile(
    r"\b(?:(less than|fewer than|under|below|at most|up to|at least|over|above|more than)\s+)?"
    r"(\d{1,8})(\+)?\s*(?:employees?|people|staff|workers?|team members?)\b",
    re.I,
)


def clean(value: object, length: int = 240) -> str:
    if not isinstance(value, str):
        return ""
    value = re.sub(
        r"[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ud800-\udfff]", "", value
    )
    return " ".join(value.split())[:length].strip()


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = re.sub("[‐‑‒–—−]", "-", text)
    text = re.sub(r"\bU\.S(?:\.A)?\.?(?!\w)", "US", text, flags=re.I)
    return re.sub(r"\bU\.K\.?(?!\w)", "UK", text, flags=re.I)


def _tokens(text: str) -> list[str]:
    return re.findall(r"[^\W_]+(?:-[^\W_]+)*", _normalize(text).casefold())


def _root(word: str) -> str:
    word = re.sub(r"(?<=[a-z])-(?=\d)", "", word)
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith("s") and not word.endswith(("ss", "us", "is", "aas")):
        return word[:-1]
    return word


def country_id(text: str, *, iso: bool = False) -> str:
    text = _normalize(text.strip())
    matched = _COUNTRY.search(text)
    token = matched.group().casefold() if matched else text.casefold() if iso else ""
    return next(
        (qid for qid, names in COUNTRIES.items() if any(token == n.casefold() for n in names)), ""
    )


def sector(text: str) -> str:
    return next(
        (label for label, pattern in INDUSTRIES.items() if re.search(rf"\b(?:{pattern})\b", text, re.I)),
        "",
    )


def parse_icp(query: str) -> dict[str, Any]:
    """Extract common industry, geography, headcount and topic constraints. No remote call."""
    if not isinstance(query, str) or not query.strip() or len(query) > 4096:
        raise SourceError("Describe the companies to find in 1–4,096 characters.")
    text = _normalize(clean(query, 4096))
    geography = COUNTRIES.get(country_id(text), ("",))[0]
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", _COUNTRY.sub(" ", text))
    text = re.sub(
        r"\b(?:teams? of|staff of|headcount of)\s*(\d{1,8}(?:\s*(?:-|to)\s*\d{1,8}|\+)?)(?![\w+])",
        r"\1 employees",
        text,
        flags=re.I,
    )
    lower = upper = None
    if span := _SIZE.search(text):
        lower, upper = sorted((int(span[1]), int(span[2])))
        text = _SIZE.sub(" ", text, count=1)
    elif single := _SINGLE.search(text):
        operator, count = (single[1] or "").lower(), int(single[2])
        if operator in {"under", "below", "less than", "fewer than"}:
            upper = max(0, count - 1)
        elif operator in {"at most", "up to"}:
            upper = count
        elif operator in {"over", "above", "more than"}:
            lower = count + 1
        elif operator == "at least" or single[3]:
            lower = count
        else:
            lower = upper = count
        text = _SINGLE.sub(" ", text, count=1)
    keywords = list(dict.fromkeys(w for w in _tokens(text) if 1 < len(w) <= 60 and w not in _SKIP))[:18]
    industry = sector(text)
    search_query = " ".join(keywords + ([geography] if geography else []))[:500]
    return {
        "query": query.strip(),
        "keywords": keywords,
        "industry": industry,
        "country": geography,
        "min_employees": lower,
        "max_employees": upper,
        "search_query": search_query,
    }


def score_lead(lead: dict[str, Any], criteria: dict[str, Any]) -> dict[str, Any]:
    """Measure evidence coverage. Missing fields score zero and are reported explicitly."""
    fields = (
        "company",
        "name",
        "domain",
        "description",
        "industry",
        "positioning",
        "location",
        "services",
        "tags",
    )
    combined = " ".join(str(lead.get(key) or "")[:2500] for key in fields)
    words = {_root(w) for w in _tokens(combined)}
    keywords = criteria.get("keywords", [])
    earned, possible = 0.0, 0
    reasons: list[str] = []
    if keywords:
        matched = [w for w in keywords if _root(w) in words]
        possible += 50
        earned += 50 * len(matched) / len(keywords)
        if matched:
            reasons.append("Matched " + ", ".join(matched[:8]))
        else:
            reasons.append("No matching terms in the available record")
    industry = criteria.get("industry")
    if industry:
        possible += 20
        if (
            industry == sector(combined)
            or str(lead.get("industry") or "").casefold() == industry.casefold()
        ):
            reasons.append(f"Mentions {industry.lower()}")
            earned += 20
        else:
            reasons.append("Sector match unconfirmed")
    country = criteria.get("country")
    if country:
        possible += 15
        location = str(lead.get("location") or "")
        found = country_id(str(lead.get("country") or ""), iso=True) or country_id(location)
        postal_match = not found and _US_STATE.search(location)
        if postal_match:
            found = "Q30"
        if found and found == country_id(country, iso=True):
            reasons.append(
                "US state code in location" if postal_match else f"Location matches {country}"
            )
            earned += 15
        elif found:
            reasons.append("Outside target country")
        else:
            reasons.append("Location unconfirmed")
    lower, upper = criteria.get("min_employees"), criteria.get("max_employees")
    if lower is not None or upper is not None:
        possible += 15
        size = str(lead.get("employees") or "").replace(",", "")
        if not re.fullmatch(r"\d{1,9}", size):
            reasons.append("Headcount unknown")
        elif (lower is None or int(size) >= lower) and (upper is None or int(size) <= upper):
            reasons.append(f"Within range at {size} employees")
            earned += 15
        else:
            reasons.append("Outside target headcount")
    return {"score": round(100 * earned / possible) if possible else 0, "reasons": reasons}
