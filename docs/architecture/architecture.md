# One application, one execution path

```mermaid
flowchart LR
  Marketing[Next landing page] --> Web
  Desktop[Desktop webview] --> Web[Static React workspace]
  Web -->|HTTP-only cookie| API[FastAPI]
  CLI --> SDK
  MCP --> SDK
  SDK -->|scoped bearer| API
  API --> DB[(SQLite or PostgreSQL)]
  Worker --> DB
  Worker --> Sources[Permitted data sources]
  Worker --> Model[Optional text model]
  Worker --> Mail[SMTP and IMAP]
```

The [static export](https://nextjs.org/docs/app/guides/static-exports) removes the need for a runtime JavaScript server. FastAPI serves the compiled Next routes and authenticated JSON operations on one origin. One user owns each private workspace. A demo has its own expiring session. Live passwords and opaque session tokens stay out of the client store. The server encrypts provider material separately from prospect data.

The simplest deployment is one host with local persistent storage, an HTTP process and a job runner. Independent processes share the file through SQLite transactions. Separate hosts can use PostgreSQL with a common encryption key instead. A transaction-level advisory lock serializes writes for correctness. This limits write-heavy deployments. Database writes and network work are separate operations. Desktop embeds the runner. See [SQLite concurrency constraints](https://www.sqlite.org/wal.html) and [PyInstaller platform requirements](https://www.pyinstaller.org/en/stable/).

The web UI and worker share domain functions. Research results are evidence, model results are suggestions, and only a reviewed message may enter a live campaign. Imported graphs contain declarative operations and cannot confer permissions. A template never includes accounts, keys or enrolled contacts.

## How a company becomes a conversation

The [web workspace](../../src/workspace/) offers twelve sections backed by the same workspace records. Discovery normalizes websites, records candidate evidence and saves selected domains to a list. The operator can correct a field and retain evidence for another review. Research, enrichment and verification are separate operations. A provider can produce an email address without proving that the mailbox exists.

```mermaid
sequenceDiagram
    participant User as Workspace owner
    participant API as HTTP API
    participant Store as Workspace database
    participant Worker as Job worker
    participant Source as Source or model
    User->>API: Request research for one company
    API->>Store: Authorize and enqueue the job
    API-->>User: Job identifier
    Worker->>Store: Claim the next due job and set lease
    Worker->>Source: Request permitted evidence
    Source-->>Worker: Return fields and provenance
    Worker->>Store: Save results and complete job
    User->>API: Inspect sources and request a draft
    API->>Store: Add drafting job
    Worker->>Store: Read company context and provider choice
    Worker->>Source: Request structured text or use local template
    Worker->>Store: Save unapproved draft and usage
    User->>API: Review and approve a specific revision
    User->>API: Confirm a separate campaign preflight
    API->>Store: Queue eligible recipients
```

The [source adapters](../../engine/sources/) and [mail and model adapters](../../engine/providers/) work behind server-side configuration. A connector receives only the required input for the operation. The model has no tool permissions. An authenticated browser can review, approve and activate. A read or preparation key has a narrower allowlist through the [interfaces](interfaces.md). The [extension example](extensions.md) adds a directory without changing draft or campaign rules.

## How work survives an interruption

[Storage](../../engine/store.py) scopes records and jobs to a workspace. A unique job key can prevent duplicate scheduling. The [worker](../../engine/worker.py) claims one due job transactionally, sets a ten-minute lease, performs the operation and checks the current attempt before applying its result. On restart, eligible interrupted work can return to the queue. A completed network operation and a database commit cannot be atomic together. Some paid reads or model calls can therefore incur charges before the result is saved.

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running: claim
    running --> queued: retryable read or deferred limit
    running --> skipped: blocked or stopped
    running --> failed: terminal error
    running --> done: data operation
    running --> sending: reserve mail handoff
    sending --> done: relay accepts or simulation completes
    sending --> failed: definite rejection
    sending --> uncertain: lost receipt or lease
    uncertain --> [*]: reconcile manually
    done --> [*]
    skipped --> [*]
    failed --> [*]
```

[Campaign review](../../engine/campaigns.py) binds a confirmation to the reviewed data. [Dispatch](../../engine/delivery.py) rechecks the recipient, suppression, account and limits before handoff. A worker can defer a job for the next permitted interval. A recorded reply blocks later steps for that prospect. A relay accepting mail cannot prove inbox placement. A lost receipt must be reconciled with the provider before considering another send.

[Workflows](../../engine/flows.py) execute a frozen definition with a bounded number of nodes. Conditions branch forward. The worker records completion, failure and waits per company. A review node waits for approval. A send node waits for a matching campaign delivery for that draft since the run began. An imported workflow cannot grant permission to send.

## Where to change the product

| Need | Start here | Verify with |
| --- | --- | --- |
| Site, welcome and shared typography | [Landing](../../src/app/page.tsx), [global styles](../../src/app/globals.css), [workspace theme](../../src/workspace/theme.css) | [Responsive inspection](../../scripts/inspect.mjs) |
| Workspace navigation, state and dialogs | [Shell](../../src/workspace/workspace.tsx), [shared controls](../../src/workspace/core.tsx), [locale-aware copy](../../src/lib/i18n.ts) | [Keyboard and private states](../../tests/browser/accessibility.spec.ts), [touch and spacing](../../tests/browser/display.spec.ts) |
| Setup, session and scoped authorization | [HTTP entry](../../engine/app.py), [access policy](../../engine/auth.py), [settings](../../engine/settings.py) | [Workspace tests](../../tests/test_workspace.py), [response policy](../../tests/test_boundary.py) |
| Imports, research and actions | [Prospects](../../src/workspace/prospects.tsx), [CRM](../../engine/crm.py), [operations](../../engine/operations.py) | [Source journey](../../tests/test_sources_journey.py) |
| Native lifetime | [Launcher](../../desktop/launcher.py), [Debian packaging](linux-desktop.md) | [Process lock](../../tests/test_desktop_lock.py), [native smoke](../../scripts/smoke_desktop.py) |
| Guides and starter workflows | [Guide content](../../src/lib/guide.ts), [template recipe](../../public/templates/README.md) | [Browser workflows](../../tests/browser/product.spec.ts), [link checks](../../scripts/check_source.py) |

## Storage and operating limits

- SQLite uses local files with short write transactions. Keep the database off shared network drives. PostgreSQL allows independent hosts to use the same database and encryption key. The current locking strategy favors a consistent launch decision over parallel writes.
- A desktop process holds an operating-system lock for the lifetime of the local worker. A separate source server, Docker container and desktop installation normally use distinct stores. Never point an unrelated process at an active desktop folder.
- Search, logs and audit histories have display limits. Some views load whole workspace collections. Benchmark real workloads before standardizing on this release for large lists. The [test record](../../TEST_REPORT.md) gives the scope of the local timings.
- Review the [deployment and recovery instructions](deploy.md), [security report](../security-accessibility.md) and [package recipes](release.md) before moving from a personal installation to a server.
