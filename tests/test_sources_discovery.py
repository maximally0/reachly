from urllib.parse import parse_qs, urlsplit

import pytest

from engine.sources import SourceError, discover, discovery, parse_icp, score_lead

ICP = "Find US immigration law firms with 5–30 employees that work on O-1 and EB-1A cases."


def test_english_company_query_and_comparable_scoring():
    criteria = parse_icp(ICP)
    assert criteria == {
        "query": ICP,
        "keywords": ["immigration", "law", "o-1", "eb-1a"],
        "industry": "Immigration law",
        "country": "United States",
        "min_employees": 5,
        "max_employees": 30,
        "search_query": "immigration law o-1 eb-1a United States",
    }
    lead = {
        "company": "Fir Grove",
        "description": "Immigration law firm offering O-1 and EB-1A petitions",
        "location": "Boise, ID",
        "employees": 14,
    }
    assert score_lead(lead, criteria)["score"] == 100
    missing = score_lead({**lead, "employees": None}, criteria)
    assert missing["score"] == 85 and "Headcount unknown" in missing["reasons"]
    mismatch = score_lead({**lead, "country": "India", "employees": 44}, criteria)
    assert mismatch["score"] == 70 and "Outside target headcount" in mismatch["reasons"]
    assert score_lead({"name": "Lawful", "country": "Canada"}, criteria)["score"] == 0
    assert score_lead({"name": "Fir Grove"}, parse_icp("Find Fir Grove"))["score"] == 100


@pytest.mark.parametrize(
    "query,expected",
    [
        ("Canadian recruiters with over 50 employees", (51, None)),
        ("Find software companies in Germany with between 3 and 20 staff", (3, 20)),
        ("Accounting firms under 10 employees", (None, 9)),
        ("SaaS companies with 50+ employees", (50, None)),
        ("UK healthcare with 1,000–5,000 employees", (1000, 5000)),
        ("Restaurants with 22 employees in France", (22, 22)),
        ("At most 50 employees in India", (None, 50)),
        ("British recruiters with teams of 3 to 12", (3, 12)),
        ("French accounting agencies with a team of 12+", (12, None)),
        ("Accounting firms in the U.S.A.", (None, None)),
    ],
)
def test_headcount_parsing(query, expected):
    parsed = parse_icp(query)
    assert (parsed["min_employees"], parsed["max_employees"]) == expected


@pytest.mark.parametrize(
    "query,expected",
    [
        ("US immigration law firms working on O-1 and EB-1A visas", ["immigration law"]),
        (
            "B2B SaaS companies building tools for growth teams",
            ["b2b saas building tools growth", "b2b saas company"],
        ),
        ("Accounting firms", ["accounting firm"]),
        ("software companies", ["software company"]),
        ("US B2B software companies", ["b2b software", "software company"]),
        ("Python Software Foundation", ["python software foundation", "software company"]),
        ("3D printing", ["3d printing"]),
    ],
)
def test_industry_searches_keep_business_modifiers(query, expected):
    assert discovery._searches(parse_icp(query)) == expected


def test_unknown_industry_is_open_vocabulary():
    criteria = parse_icp("Find Antarctic hydroponic farms")
    assert not criteria["industry"]
    assert criteria["keywords"] == ["antarctic", "hydroponic", "farms"]
    assert score_lead({"name": "Hydroponic Farm"}, criteria)["score"] == 67


def test_pasted_links_never_fetch_until_research(monkeypatch):
    monkeypatch.setattr(
        discovery, "api_request", lambda *a, **k: pytest.fail("Unexpected remote request")
    )
    rows = discover("https://www.example.org/about, example.org; other.example.org", "urls")
    assert [row["domain"] for row in rows] == ["example.org", "other.example.org"]
    assert rows[0]["website"] == rows[0]["source"] == "https://www.example.org/about"
    assert rows[0]["score"] == 0 and not rows[0]["description"]
    with pytest.raises(SourceError):
        discover("https://localhost/private", "urls")


@pytest.mark.parametrize("provider", ["brave", "searxng"])
def test_search_provider_shape_dedup_and_no_inferred_fields(monkeypatch, provider):
    def api(url, *, headers):
        query = parse_qs(urlsplit(url).query)
        assert "api-key" not in url and "immigration law" in query["q"][0]
        rows = [
            {
                "url": "https://example.org/",
                "title": "<strong>Fir Grove</strong>",
                "content": "Business",
                "description": "Business",
            },
            {
                "url": "https://www.example.org/visas",
                "title": "Fir Grove",
                "content": "Immigration law O-1",
                "description": "Immigration law O-1",
            },
            {"url": "javascript:alert(1)", "title": "unsafe"},
            {"url": "https://www.linkedin.com/company/other"},
            {"url": "https://127.0.0.1/"},
        ]
        if provider == "brave":
            assert url.startswith("https://api.search.brave.com/res/v1/web/search?")
            assert headers == {"X-Subscription-Token": "api-key"} and query["count"] == ["20"]
            return {"web": {"results": rows}}, {}
        assert url.startswith("https://search.example.org/search?") and query["format"] == ["json"]
        assert headers == {"Authorization": "Bearer api-key"}
        return {"results": rows}, {}

    monkeypatch.setattr(discovery, "api_request", api)
    candidates = discover(
        ICP, provider, endpoint="https://search.example.org", api_key="api-key", limit=30
    )
    assert len(candidates) == 1
    found = candidates[0]
    assert found["company"] == "Fir Grove" and found["source"].endswith("/visas")
    assert found["provider"] == provider
    assert found["country"] == found["industry"] == ""
    assert "Location unconfirmed" in found["reasons"]


def test_search_rejects_bad_arguments(monkeypatch):
    monkeypatch.setattr(
        discovery, "api_request", lambda *a, **kw: pytest.fail("Unexpected remote request")
    )
    with pytest.raises(SourceError, match="Brave"):
        discover(ICP, "brave")
    with pytest.raises(SourceError, match="endpoint"):
        discover(ICP, "searxng")
    with pytest.raises(SourceError, match="supported"):
        discover(ICP, "unknown")
    with pytest.raises(SourceError, match="30"):
        discover(ICP, "wikidata", limit=0)
    with pytest.raises(SourceError):
        discover(" ", "urls")


def test_searxng_json_configuration_message(monkeypatch):
    def forbidden(*args, **kw):
        raise SourceError("HTTP 403")

    monkeypatch.setattr(discovery, "api_request", forbidden)
    with pytest.raises(SourceError, match="JSON"):
        discover("accounting", "searxng", endpoint="https://search.example.org")


def _claim(value, rank="normal"):
    return {"mainsnak": {"datavalue": {"value": value}}, "rank": rank}


def test_wikidata_uses_public_claims_and_local_coverage(monkeypatch):
    def api(url, **kw):
        assert url.startswith("https://www.wikidata.org/w/api.php?")
        params = parse_qs(urlsplit(url).query)
        if params["action"] == ["query"]:
            text = params["srsearch"][0]
            assert "immigration law" in text
            assert "haswbstatement:P17=Q30" in text and "haswbstatement:P31=Q613142" in text
            assert "haswbstatement:P856" in text and "5–30" not in text
            return {"query": {"search": [{"title": f"Q{n}"} for n in range(1, 5)]}}, {}
        assert params["ids"] == ["Q1|Q2|Q3|Q4"]
        return {
            "entities": {
                "Q1": {
                    "labels": {"mul": {"value": "Fir Grove"}},
                    "descriptions": {"en": {"value": "Immigration law firm"}},
                    "claims": {
                        "P31": [_claim({"id": "Q613142"})],
                        "P17": [_claim({"id": "Q30"})],
                        "P1128": [_claim({"amount": "+33"}), _claim({"amount": "+6"}, "preferred")],
                        "P856": [
                            _claim("https://old.example.org/", "deprecated"),
                            _claim("http://www.example.org/"),
                        ],
                    },
                },
                "Q2": {
                    "labels": {"en": {"value": "Person"}},
                    "claims": {
                        "P31": [_claim({"id": "Q5"})],
                        "P856": [_claim("https://person.example.org/")],
                    },
                },
                "Q3": {
                    "claims": {
                        "P576": [_claim("+2001")],
                        "P856": [_claim("https://dissolved.example.org/")],
                    }
                },
                "Q4": {"claims": {"P856": [_claim("http://127.0.0.1/")]}},
            }
        }, {}

    monkeypatch.setattr(discovery, "api_request", api)
    rows = discover(ICP)
    assert len(rows) == 1
    assert rows[0]["domain"] == "example.org" and rows[0]["website"] == "https://www.example.org/"
    assert rows[0]["company"] == "Fir Grove" and rows[0]["employees"] == 6
    assert (
        rows[0]["country"] == "United States" and rows[0]["source"] == "https://www.wikidata.org/wiki/Q1"
    )
    assert rows[0]["score"] == 75


def test_wikidata_lag_is_retryable_not_a_false_empty_result(monkeypatch):
    monkeypatch.setattr(
        discovery, "api_request", lambda *a, **kw: ({"error": {"code": "maxlag"}}, {"retry-after": "28"})
    )
    with pytest.raises(SourceError) as exc:
        discover(ICP)
    assert exc.value.retryable and exc.value.retry_after == 28
    monkeypatch.setattr(discovery, "api_request", lambda *a, **kw: ({"query": {"search": []}}, {}))
    assert discover(ICP) == []


def test_detailed_search_precedes_labeled_sector_fallback(monkeypatch):
    searches = []

    def api(url, **kwargs):
        p = parse_qs(urlsplit(url).query)
        if "srsearch" in p:
            searches.append(p["srsearch"][0])
            return {"query": {"search": [] if len(searches) == 1 else [{"title": "Q123"}]}}, {}
        return {
            "entities": {
                "Q123": {
                    "labels": {"en": {"value": "Software maker"}},
                    "descriptions": [],
                    "claims": {"P856": [_claim("https://example.org/")], "P31": [None]},
                }
            }
        }, {}

    monkeypatch.setattr(discovery, "api_request", api)
    row = discover("Canadian software companies building payments tools")[0]
    assert searches[0].startswith("software building payments tools ")
    assert searches[1].startswith("software company ")
    assert "haswbstatement:P17=Q16" in searches[0] and "haswbstatement:P17=Q16" in searches[1]
    assert row["expanded_query"] == "software company"
    assert "Expanded directory search" in row["reasons"][-1] and row["score"] < 100


def test_dated_and_conflicting_headcounts():
    statement = {
        **_claim({"amount": "+25"}),
        "qualifiers": {"P585": [{"datavalue": {"value": {"time": "+2025-01-01T00:00:00Z"}}}]},
    }
    assert discovery._headcount({"claims": {"P1128": [statement]}}) == {
        "employees": 25,
        "employee_year": 2025,
    }
    assert discovery._headcount({"claims": {"P1128": [statement, _claim({"amount": "+44"})]}}) == {}
    assert discovery._headcount({"claims": {"P1128": [_claim({"amount": "-25"})]}}) == {}
