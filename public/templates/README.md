# Contribute a workflow

Choose a JSON file closest to your use case, download a copy and import it in **Workflows**. Try it in the demo first. Edit the query, preview the path and export the definition. Carefully review the entire JSON before opening a pull request. Queries, tags and prompt text can contain private information.

## Format

A definition has a name, optional query and tag, an interval in hours, a discovery limit, a minimum match score and 1–25 nodes. Published templates use `interval: 0` so that they start manually. Use a broad example query without personal, company, account or credential details.

```json
{
  "name": "Review researched companies",
  "tag": "Review list",
  "interval": 0,
  "nodes": [
    { "op": "research" },
    { "op": "condition", "field": "has_research", "otherwise": 0 },
    { "op": "tag", "text": "Research ready" }
  ]
}
```

Start a selection-based workflow with saved prospects. If you use `discover`, put it first and specify a query. A true condition continues to the next node. A false branch uses a later step number, counting from 1, or zero to stop. The allowed fields are `has_email`, `has_research`, `confirmed`, `score` and `signal`. Set `threshold` for scoring or enrichment. The default error behavior is `stop`. Only choose `continue` when the following step is independent of the failed result.

Use `review` before `send`. Both pause for the corresponding human decision. Importing or running a definition does not launch a campaign.

## Pull request

1. Add a lowercase, hyphenated filename under `public/templates/`.
2. Register its JSON import, slug and one-sentence description in [the catalog](../../src/lib/templates.ts). The slug must match the filename without `.json`.
3. Run `uv run --locked python -m pytest tests/test_extensions.py`, `npm run typecheck` and `npm run build`. Open `/gallery/` and try search, download and **Use workflow**.
4. Include your expected outcome, false branch, required provider categories and potential charges. Confirm rights to the contribution. Submit fictional material only.

The [server schema](../../engine/flows.py) is authoritative. The gallery rejects embedded address, endpoint or credential examples in automated checks. Manual review is still required.
