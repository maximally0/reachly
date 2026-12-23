# Finding a company and checking an address

**For a first live search, try a company you already know.** Choose Wikidata and enter `Python Software Foundation`. Inspect the directory item, save the matching domain, then run Research. Open the source pages and check that the organization, services and contact details belong together. The result can change as the publisher updates its site.

No search subscription is required. The demo takes a different path through [fictional fixtures](../../engine/demo.py). Even a real domain entered into that workspace must stay offline. For confidential lists, import a CSV into a private workspace and use workspace search. Research, verification and enrichment can involve outside services.

## What leaves the workspace

| Action | Data sent | Permissions and limits |
| --- | --- | --- |
| Workspace search or pasted URLs | No search request | Pasted addresses are normalized to HTTPS. Fetching a website is a separate research or enrichment operation. |
| Wikidata | Search terms, supported geographic and organization filters, then public item identifiers | Uses the [Action API](https://www.wikidata.org/wiki/Wikidata:Data_access). Wikidata releases [structured claims under CC0](https://www.wikidata.org/wiki/Wikidata:Terms_of_use). Linked websites have their own rules. |
| SearXNG | Query and optional bearer credential to the configured service | Use a public HTTPS endpoint you administer or are authorized to use. Enable JSON under [`search.formats`](https://docs.searxng.org/dev/search_api.html). The service may forward searches to other engines. |
| Brave Search | Query to `api.search.brave.com` with the subscription token in a header | Reachly saves search results. Confirm your [Brave plan includes storage rights](https://brave.com/search/api/) before connecting it. The [standard terms restrict retention](https://api-dashboard.search.brave.com/documentation/resources/help-feedback). |
| Website research or watch | Public URL, ordinary web request headers, IP of the worker and its crawler contact | Check the site's terms and your permission to collect and retain evidence. Never supply a signed URL, private document link or embedded credential. |
| Local verification | Domain only to the worker's DNS resolver | Syntax and disposable list checks happen locally. DNS is skipped on invalid input or a listed domain. No direct SMTP probing. |
| Reacher | A complete address to the configured verifier after a positive MX check | Configure this only if permitted. The verifier can check SMTP acceptance. It does not receive a Reachly mailbox password. |
| Hunter | Company domain to `api.hunter.io` | API credentials and usage allowance required. Reachly requests addresses with public source evidence. |
| Anymail Finder | Domain and, for a person lookup, that person's supplied name to `api.anymailfinder.com` | API credentials and usage allowance required. A policy block stops the waterfall. |

Search and research are separate. Saving a result never establishes consent to email. Record the contact basis, respect the data source's terms and review the address before approving an outreach message. For model data sharing, see [writing adapters](provider-adapters.md).

## How search works

The [English parser](../../engine/sources/criteria.py) extracts industry hints, a target country, headcount bounds and up to 18 distinct keywords. It recognizes common phrasing such as `under 25 employees`, `between 5 and 30 staff` and `teams of 6 to 12`. Unsupported business types remain searchable words. It has a finite country vocabulary and does not geocode cities or infer employee counts.

For `Find US immigration law firms with 5–30 employees that work on O-1 and EB-1A cases`, the parser identifies the United States, immigration law, a minimum of five, a maximum of thirty, and the terms `immigration`, `law`, `o-1` and `eb-1a`.

| Evidence | Points when requested |
| --- | --- |
| Proportion of matching terms | Up to 50 |
| Industry phrase | 20 |
| Target country | 15 |
| Employee range | 15 |

Only requested criteria count toward the denominator. A company matching all four terms, industry and country with missing headcount scores **85/100**. Its explanation flags the missing field. This is a relevance score. It cannot establish factual accuracy, deliverability or buying intent.

[Wikidata discovery](../../engine/sources/discovery.py) searches for an official website statement (`P856`), excludes people and applies supported country (`P17`) and law firm (`P31 = Q613142`) filters. A narrow query may expand once to the industry term if no directory items match. Expanded matches carry an explanation. It prefers current-ranked statements and skips deprecated statements, known dissolved entities and conflicting staff counts. Community-maintained data can be incomplete or stale. Check the item and refresh research before relying on it.

[Brave](https://api-dashboard.search.brave.com/api-reference/web/search/get) and [SearXNG](https://github.com/searxng/searxng/blob/83df62b08fba75f8bc54de31e44a105291cbd125/searx/webapp.py) return titles and snippets. Treat a title as a candidate name. Verify it on the company's own site. Results deduplicate by normalized hostname, ignoring `www.`, and keep the strongest evidence for a domain. Different subdomains can represent separate organizations. Each request returns at most 30 unique companies, or 20 for Brave.

## What research can establish

[Research](../../engine/sources/research.py) reads one page and up to two related pages on the same site. It extracts visible business descriptions, headings, metadata and schema.org records. Links to service pages and explicit offerings can populate the services list. An inferred industry stays separate from a declared industry. A missing name is never synthesized from an email address.

Named contacts require an address in the same structured record. Supported evidence includes schema.org [Person](https://schema.org/Person) records in JSON-LD and [HTML microdata](https://html.spec.whatwg.org/multipage/microdata.html). Nested contact cards remain separate. A [ContactPoint](https://schema.org/ContactPoint) can identify a department. Conflicting names for a single mailbox remove the personal attribution and lower its evidence score.

The adapter preserves each URL, title and a short excerpt. It also returns field provenance, service sources, a UTC research time and reasons for skipped secondary pages. Coverage gives 20 points for company evidence, 30 for description, 10 each for declared sector and positioning, 15 for services, 10 for an address and 5 for more than one source. High coverage can still come from a single publisher. Review the cited material.

[Watchlists](../../engine/sources/signals.py) read a configured HTML page, RSS feed or Atom feed. They recognize hiring, funding, leadership, accelerator, technology, event and news headlines. Custom words select literal title matches and category names. Structured [job postings](https://schema.org/JobPosting), [news articles](https://schema.org/NewsArticle) and [events](https://schema.org/Event) provide additional leads. Matches preserve the publisher's title, source URL and observation time. An absent publication date remains absent. A keyword hit is a prompt to investigate. The first check may surface older items.

## Enrichment and verification

Order the [lookup adapters](../../engine/sources/enrichment.py) in workspace settings. Start with Website to check public contacts without paid usage. Add another service only when authorized. A named lookup filters for that person. Review the contact before using a role address.

- **Website** uses same-domain evidence. A named structured record scores 96, an organization contact 90, a mail link 88 and visible address text 72. These values express how directly the page attributes the address.
- **Hunter** queries [Domain Search](https://hunter.io/api-documentation/v2) for up to ten found addresses. Inferred addresses are excluded. It uses Hunter's confidence field and reads usage from `X-Credits-Used`.
- **Anymail Finder** supports [company](https://anymailfinder.com/email-finder-api/docs/find-company-email) or [named person](https://anymailfinder.com/email-finder-api/docs/find-person-email) lookup. Addresses returned as valid receive a Reachly evidence score of 90. Cost tracking uses `credits_charged`. A blacklisted response stops processing. Calls exceeding the worker's 25-second source timeout may need later review with the provider.

A waterfall stops when the selected threshold is met. Existing addresses are preserved. The [worker handlers](../../engine/operations.py) can reuse research for 24 hours and provider results for seven days. A refresh requests fresh data. A missing credit price or counter leaves cost unknown. Check provider billing for charges incurred despite timeouts or retries.

[Verification](../../engine/sources/verification.py) is a separate operation. The disposable-domain list is a versioned dependency. Its entries can be outdated. A conventional MX record identifies a route for email. An [explicit null MX](https://www.rfc-editor.org/rfc/rfc7505.txt) declines email. Where no MX is present, [SMTP's address-record fallback](https://www.rfc-editor.org/rfc/rfc5321.txt) can leave the outcome inconclusive.

| Status | Meaning |
| --- | --- |
| Confirmed | Reacher reported a matching address, accepted recipient and no catch-all. Delivery can still fail. |
| Invalid | Syntax failed, the domain cannot receive mail or the verifier reported explicit rejection. |
| Risky | Evidence suggests a disposable, shared, catch-all or full mailbox. |
| Unknown | Only routing was established, DNS was inconclusive or acceptance could not be established. |

For an authorized Reacher instance, enter an HTTPS base URL or the full [`/v0/check_email` route](https://github.com/reacherhq/check-if-email-exists/blob/f971568195740bf97f44658aa55384f4aff99ad3/backend/src/http/v0/check_email/post.rs). Hosted `api.reacher.email` uses the [Authorization header](https://github.com/reacherhq/check-if-email-exists/blob/f971568195740bf97f44658aa55384f4aff99ad3/backend/openapi.json). An independently hosted verifier uses [`x-reacher-secret`](https://github.com/reacherhq/check-if-email-exists/blob/f971568195740bf97f44658aa55384f4aff99ad3/backend/src/http/mod.rs). A verifier connection failure alone cannot mark a mailbox invalid.

## Network boundaries

- [HTTPS transport](../../engine/sources/transport.py) permits public DNS hostnames on port 443. It validates A and AAAA answers, rejects mixed public and private responses, pins a numeric peer and retains the original hostname for TLS verification. This follows [OWASP's SSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html). Maintain outbound firewall rules as a second layer.
- Provider calls never follow redirects. A [website crawl](../../engine/sources/pages.py) checks each hop, allows only the same host or its `www.` counterpart and follows up to five redirects. Private-network SearXNG and Reacher instances require a separately secured public HTTPS endpoint. Do not expose a service anonymously.
- Crawler policy uses [robots.txt](https://www.rfc-editor.org/rfc/rfc9309.txt), page restrictions, crawl delays and request-rate hints. Missing policy files returning 404 or 410 permit checks. A forbidden or unavailable policy blocks crawling. A robots allowance alone does not authorize use of the data.
- A research operation has a 20-second network budget. Each page or feed is limited to 1 MiB before and after decompression. Robots files are limited to 512 KiB. Wikidata responses are limited to 4 MiB. The worker executes no website JavaScript and follows no remote XML entities. It cannot read browser-only pages or solve access challenges.
- Set `REACHLY_SOURCE_CONTACT` on each worker to a public operator contact URL. The default links to the project. Review the [Wikimedia user-agent policy](https://foundation.wikimedia.org/wiki/Policy:User-Agent_policy) and [API usage guidelines](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_API_Usage_Guidelines). Host pacing and cooldowns are per process. Coordinate limits across workers in a multi-worker deployment.

## Reproducing the checks

From the repository root, with development dependencies installed, the following tests exercise HTTP request bytes, data parsing, credential handling, address checks, redirect policy, XML isolation, ranking, opt-outs and provider response fixtures without an external service.

```sh
uv run python -m pytest -q tests/test_sources_security.py tests/test_sources_contacts.py tests/test_sources_discovery.py tests/test_sources_research.py tests/test_sources_journey.py
```

The [journey test](../../tests/test_sources_journey.py) can also use permitted public data. It registers a temporary workspace, finds the Python Software Foundation, saves the domain, runs research, selects a business email, checks DNS and creates an unapproved local draft. It rejects mailbox and model calls, then discards the test database. The checks depend on the publisher's current data. Use this command only where public reads are permitted.

```sh
uv run python -c "import os, pytest; os.environ['REACHLY_PUBLIC_READS']='1'; raise SystemExit(pytest.main(['-q','tests/test_sources_journey.py']))"
```

These optional examples make smaller public read-only requests and print only domain names, counts or statuses.

```sh
uv run python -c "from engine.sources import discover; print([(x['domain'], x['score']) for x in discover('Python Software Foundation')])"
uv run python -c "from engine.sources import research; print(len(research('https://www.python.org/')['sources']))"
uv run python -c "from engine.sources import watch; print(len(watch('https://www.djangoproject.com/rss/weblog/', ['Django'])))"
uv run python -c "from engine.sources import verify; print(verify('check@example.org')['status'])"
```

On 23 December 2026 a live read-only run returned eight Wikidata candidates for the immigration example. The first two matched both visa terms and lacked headcount evidence. At a limit of ten, the B2B software example returned ten candidates after expanding to B2B SaaS companies. The recruitment example returned three. The expansion leaves detailed growth and tooling requirements to local scoring. Inspect match reasons before saving.

The live journey test reached an unapproved local draft. Three pages on the Python Software Foundation's site yielded two candidate business addresses. A domain-only check stayed unknown. DNS for `example.org` returned null MX. The Django feed yielded attributed headlines. A transient directory error cleared on retry. No public contact received a message. Brave, SearXNG, Hunter, Anymail Finder and Reacher were checked with deterministic fixtures in this run. Confirm each configured service with a permitted test record before use.

## Adding a source

Start from [the exported functions](../../engine/sources/__init__.py). A new adapter should accept plain inputs, send only the fields the provider requires, map results into the existing shapes, retain evidence and expose policy blocks. Use the shared transport, a fixed provider host or an authorized HTTPS endpoint and a credential header. Raise `SourceError` with a safe message and appropriate retry metadata. Never include request secrets or raw provider errors. Add the source to settings and UI only after testing positive, empty, denial, timeout and malformed responses. Keep the demo on its offline path.
## Browser check with public data

The optional [full browser check](../../scripts/verify-source.mjs) exercises the production interface against an isolated temporary installation. It registers a new workspace with a random passphrase, uses the default directory and local template, checks that no mail accounts or campaigns exist and removes this workspace. It outputs only the requested domain, counts, verification status and draft type. Use it only when the public reads are authorized. No screenshots or saved browser traces are needed.

After `npm run build` start `uv run --locked python tests/browser_server.py 7796` in one terminal. In a second terminal on Windows use the commands below. In a POSIX shell use `REACHLY_PUBLIC_READS=1 node scripts/verify-source.mjs`.

```powershell
$env:REACHLY_PUBLIC_READS = '1'
node scripts/verify-source.mjs
Remove-Item Env:REACHLY_PUBLIC_READS
```

The check on 23 December 2026 returned three pages, two candidates, an unknown address result, an unapproved template draft and zero messages. The temporary workspace was removed. Directory listings, site content and rate limits may change.
