# Reachly 0.2.0 delivery plan

The platform build started from the original website at `823ac77`. All 23 implementation commits were merged into `main`. [Reachly](https://github.com/maximally0/reachly) is now available as a source preview.

1. Audit original code, run the existing site and capture mobile and wide baselines.
2. Inspect upstream implementations, record provenance and select the smallest justified runtime.
3. Implement workspace isolation, persistent storage, jobs, adapter boundaries and a safe demo.
4. Exercise discovery → company → contact → verification → drafting → approval → sequence → inbox.
5. Add graph execution, signals, reports, scoped SDK, CLI and MCP access.
6. Extend the existing visual system through the web workspace, welcome flow, gallery and documentation.
7. Package the static UI with the local engine for desktop and container use.
8. Run integration, browser, accessibility, responsive, security and distribution checks. Fix regressions.
9. Record an actual demo, finish contribution and launch materials, checksum and verify local artifacts.

See PROGRESS.md for completed work, TEST_REPORT.md for evidence and RELEASE_CHECKLIST.md for gates.

## State

Steps 1 through 9 are complete for the local Windows and Debian preview. The [release checklist](RELEASE_CHECKLIST.md) separates completed local checks from the public distribution work that needs credentials, signing infrastructure or human review.
