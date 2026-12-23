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
