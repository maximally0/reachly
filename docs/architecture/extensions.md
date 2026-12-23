# Write a discovery adapter

The simplest way to bring a permitted company directory into Reachly is **Prospects → Import CSV**. Write an adapter if you need ranked results *before* you create records. Integrations are reviewed source changes. A workspace cannot upload code for the worker to execute.

## Run a small example

From the root of a source checkout with uv installed, run

```sh
uv run --locked python -m examples.partner_directory examples/partners.csv "US design studios with 5–30 employees" --limit 2
uv run --locked python -m pytest tests/test_extensions.py -q
```

[The sample provider](../../examples/partner_directory.py) reads a [fictional directory](../../examples/partners.csv). Three input rows yield two unique company domains. One row has a documented headcount. Another has no size, so its explanation says “Headcount unknown.” The test passes the result to the same save function used by the web app, checks source attribution and confirms that saving again only adds a tag.

```python
from pathlib import Path
from examples.partner_directory import discover

with Path("examples/partners.csv").open(encoding="utf-8-sig", newline="") as stream:
    matches = discover("US design studios", stream=stream, limit=2)
for row in matches:
    print(row["company"], row["score"], row["reasons"])
```

The operator opens the stream. A user query never selects a file. This sample is a standalone extension example, so it does not appear as a built-in provider.

## From a prototype to a built-in source

1. Inspect [discovery](../../engine/sources/discovery.py) and [criteria](../../engine/sources/criteria.py). Keep queries bounded, pass the parsed criteria to `score_lead`, and return unique domains in descending score order. Preserve evidence for each reason. Name and domain are required. Prefer a primary HTTPS URL for `source`. Leave unknown data blank.
2. For a network adapter use [the source transport](../../engine/sources/transport.py). Restrict credential-bearing requests to the provider's exact approved endpoint. Revalidate public destinations and honor crawl rules. Set timeouts, response bounds and a small request budget. Distinguish no results from a failed or rate-limited request. No provider receives data from the demo.
3. Add the new source to `Discovery` in [crm.py](../../engine/crm.py), configuration in [settings.py](../../engine/settings.py) and resolution in [operations.py](../../engine/operations.py). Open transactions to read settings and to save validated results. Release them before I/O. Update the [settings UI](../../src/workspace/settings.tsx), [search UI](../../src/workspace/prospects.tsx), [types](../../src/workspace/types.ts) and any applicable SDK, MCP and CLI choices.
4. Test two independent workspaces, credentials missing or revoked, deduplication, retryable failures, redirects, oversized responses and the absence of secrets in state, jobs and exports. Include deterministic fixtures from a source you may redistribute. Add separate opt-in acceptance tests for any external service.
5. Update the source guide, provider terms, retention constraints, prices and notice inventory. Document the exact operation verified and the date. Report the missing evidence if a live service was unavailable.

## Other extension points

| Area | Start here | Invariant |
| --- | --- | --- |
| Enrichment | [Waterfall](../../engine/operations.py), [source adapters](../../engine/sources/enrichment.py) | Preserve provider, cost, confidence and unsuccessful attempts. Never infer permission to contact. |
| Verification | [Address checks](../../engine/sources/verification.py) | Keep unknown results distinct. A successful domain lookup does not confirm a mailbox. |
| Text models | [Writing adapter](../../engine/providers/writing.py) and [tests](../../tests/test_providers_ai.py) | Restrict output shape, validate supplied evidence, count usage and require a human decision. |
| Graph operations | [Worker steps](../../engine/flows.py), [editor](../../src/workspace/automation.tsx) | Use bounded declarative input. Preview, schedule and log the operation. Never grant mail authority through JSON. |
| External client | [SDK, CLI and MCP guide](interfaces.md) | Request only the necessary scope. User authorization stays in the owner session. |

For workflows that only rearrange existing operations, [add a JSON template](../../public/templates/README.md). No server changes are needed.
