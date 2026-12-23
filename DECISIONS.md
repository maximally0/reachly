# Decision log

- Keep the existing Next application at the repository root. Place the engine and tools alongside it. Moving the website would add packaging churn without improving isolation.
- Static App Router export supports a single origin served by FastAPI, including offline desktop. Disable incompatible cacheComponents and partialPrefetching as required by the installed Next 16.5.1 static export guide. Keep the fonts local, preserve Geist and limit Lenis to marketing.
- SQLite for local and single-host deployments. Keep writes short, claim jobs transactionally and avoid holding locks while calling providers. Avoid WAL on unpatched SQLite builds. Optional PostgreSQL uses the same migrations with transaction-scoped advisory locking for short writes. It permits separate hosts without sharing an SQLite file. Writes remain serialized.
- Use PyInstaller plus a system WebView to avoid shipping an extra Node server, browser runtime and second interface. Build on each platform. Verify locally before listing binaries.
- Agent credentials get explicit read/prepare scopes. No agent approval, account access or dispatch. Outbound work requires human review and live configuration. Never automatically retry an uncertain SMTP handoff.
- Keep sample workspaces separate from live workspaces and enforce isolation server-side. The example model is deterministic and clearly identified. No remote provider or DNS calls in sample processing.
