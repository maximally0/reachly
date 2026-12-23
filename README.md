<div align="center">

# Reachly

**[Download for Windows 11 x64 (.exe)](https://github.com/maximally0/reachly/releases/download/v0.2.0/Reachly-0.2.0-windows-amd64-portable.exe)** · **[Download for Debian 13 x64 (.deb)](https://github.com/maximally0/reachly/releases/download/v0.2.0/Reachly-0.2.0-linux-amd64.deb)**

[Windows ZIP](https://github.com/maximally0/reachly/releases/download/v0.2.0/Reachly-0.2.0-windows-amd64.zip) · [Linux archive](https://github.com/maximally0/reachly/releases/download/v0.2.0/Reachly-0.2.0-linux-x86_64.tar.gz) · [SHA-256 checksums](https://github.com/maximally0/reachly/releases/download/v0.2.0/SHA256SUMS.txt) · [Release notes](https://github.com/maximally0/reachly/releases/tag/v0.2.0)

**0.2.0 · Unsigned desktop preview**

Open the EXE on Windows or install the DEB on Debian. Choose **Explore the demo**. No terminal, Docker, account or API key required. [Installation help](docs/architecture/desktop.md)

<img src="docs/launch/readme.jpg" width="100%" alt="Reachly. Your outbound engine. Sample workspace with prospects, verified addresses and replies.">

**Open-source, self-hosted AI outbound. From a company search to the first reply.**

[Watch the 67-second tour](https://raw.githubusercontent.com/maximally0/reachly/main/docs/launch/reachly-tour.mp4) · [First campaign](docs/first-campaign.md) · [Docker setup](#quick-start) · [API and agents](docs/architecture/interfaces.md) · [Contribute](CONTRIBUTING.md)

</div>

Reachly brings discovery, company research, address checks, drafts, sending and replies into one application. Run it on a laptop or a server. Start with the built-in directory and a local writing template. Connect an AI model or another data provider when you have a reason to.

The screenshots and [captioned walkthrough](docs/launch/reachly-tour.mp4) show an isolated fictional workspace. No sign-up, mailbox or paid service is needed to try it. [Build and verify packages](docs/architecture/release.md) · [Test evidence](TEST_REPORT.md) · [Remaining release checks](RELEASE_CHECKLIST.md)

## Quick start

For desktop, [download Reachly](#reachly) and open the app. For a self-hosted server, install Git and Docker Compose v2 and run

```sh
git clone https://github.com/maximally0/reachly.git
cd reachly
docker compose up --build --wait
```

Open **[Reachly](http://127.0.0.1:7788/app/)** and choose **Explore the demo**. Try a search, review a draft and record a reply. The demo uses fictional companies and keeps every message inside the app.

[Run without Docker](#from-source) · [Try a workflow template](public/templates/) · [Report a bug](https://github.com/maximally0/reachly/issues/new/choose)

## See one company through the whole workflow

Try **“US immigration law firms with 5–30 employees working on O-1 and EB-1A cases.”** Explore the sample directory, open a match and inspect its source. In a private workspace you can use Wikidata or your own permitted websites and lists. The search explains its estimate and identifies gaps in the available data.

<table>
<tr><td width="50%"><a href="public/screens/discover.webp"><img src="public/screens/discover.webp" alt="Natural-language search with an explicit sample directory"></a><br><b>Choose your sources</b><br>Search, inspect fit and save a reusable list.</td>
<td width="50%"><a href="public/screens/profile.webp"><img src="public/screens/profile.webp" alt="Company profile with research links and a separate contact check"></a><br><b>Check the evidence</b><br>Open the source, review a contact and record the basis for outreach.</td></tr>
<tr><td><a href="public/screens/workflows.webp"><img src="public/screens/workflows.webp" alt="Workflow steps and a conditional path on the visual canvas"></a><br><b>Build a workflow</b><br>Move nodes by keyboard or pointer. Preview costs and inspect each run.</td>
<td><a href="public/screens/inbox.webp"><img src="public/screens/inbox.webp" alt="Sample campaign reply, assignment and an editable reply box"></a><br><b>Stay in the conversation</b><br>Replies stop later touches. Review every response before it leaves.</td></tr>
</table>

## Install

Choose one path. Each installation has its own database. The desktop program and the web server can run side by side.

| Path | Start here |
| --- | --- |
| **Windows 11 x64** | Open the [portable EXE](https://github.com/maximally0/reachly/releases/download/v0.2.0/Reachly-0.2.0-windows-amd64-portable.exe). Or extract the entire [Windows ZIP](https://github.com/maximally0/reachly/releases/download/v0.2.0/Reachly-0.2.0-windows-amd64.zip) and open `Reachly.exe`. Keep the neighboring files together. Requires WebView2. |
| **Debian 13 x86-64** | Open the [DEB](https://github.com/maximally0/reachly/releases/download/v0.2.0/Reachly-0.2.0-linux-amd64.deb) in a package installer and select Reachly from Applications, or extract the [portable archive](https://github.com/maximally0/reachly/releases/download/v0.2.0/Reachly-0.2.0-linux-x86_64.tar.gz). GTK and WebKitGTK are system libraries. |
| **macOS or other Linux** | Use the browser with Docker or a source install. See the [native build guide](docs/architecture/desktop.md) for the unverified macOS recipe. |
| **Server** | Use [Compose, PostgreSQL and HTTPS](docs/architecture/deploy.md) for a continuously running worker, with a separate setup code, encryption key and backups. |
| **Developers** | Use the source checkout below. [Development guide](CONTRIBUTING.md) includes hot reload, tests, adapters and native builds. |

These preview packages are unsigned. Your operating system may warn about the publisher. Check the [release](https://github.com/maximally0/reachly/releases/tag/v0.2.0) and [checksums](https://github.com/maximally0/reachly/releases/download/v0.2.0/SHA256SUMS.txt) before opening a file. Keep system protections on. [Build from source](docs/architecture/release.md#produce-the-desktop-artifacts) if you prefer.

### Manage the Docker installation

The [quick start](#quick-start) binds to this computer and stores records in a named volume. Use `docker compose stop` and `docker compose start` to pause and resume both services. Removing the volume deletes the workspace.

### From source

Use Node.js 22 with npm and [uv](https://docs.astral.sh/uv/). The project selects Python 3.13. From a new terminal outside the project folder, run

```sh
git clone https://github.com/maximally0/reachly.git
cd reachly
uv run --locked python scripts/start.py
```

The first run installs locked packages and builds the interface. Open [the app](http://127.0.0.1:7788/app/), [the guides](http://127.0.0.1:7788/docs/) or [the template gallery](http://127.0.0.1:7788/gallery/). Stop with Ctrl+C. To reuse that build, run `uv run --locked python scripts/start.py --reuse-build`. If port 7788 is occupied, append `--port 7790` and open that port.

## Your first five minutes

1. Choose **Explore the demo**. The blue Demo indicator marks simulated data and mail.
2. In **Discover**, find companies, select Park Avenue Counsel and save it. Open the company, run research, enrich the contact and check the address.
3. Record a fictional contact basis. Create and edit a draft. Approving a draft never launches a campaign.
4. Use the approved draft in a new campaign, save it for review, check preflight and type `SIMULATE`. Record a reply and open the conversation.
5. Choose **Create workspace** when you want to start clean. Save your ID and passphrase. Demo records are discarded when you exit.

[Step-by-step instructions](docs/first-campaign.md) · [Visual workflow examples](public/templates/) · [Launch media and transcript](docs/launch/README.md)

## What can connect

| Stage | Included | Optional |
| --- | --- | --- |
| Discovery | Wikidata, permitted HTTPS URLs, saved companies, CSV | SearXNG, Brave Search with storage rights |
| Research and signals | Evidence excerpts, refresh, watchlists for permitted sites and feeds | Scheduled research or draft creation |
| Contact enrichment | Company websites, ordered fallback, provenance and cached results | Hunter, Anymail Finder |
| Verification | Syntax, disposable-domain and DNS checks | Reacher-compatible API for additional mailbox evidence |
| Writing | Local templates, version comparison and manual approval | Ollama on the worker host, OpenAI, Anthropic, Gemini, Groq |
| Mail | TLS SMTP and read-only IMAP sync, preflight, follow-ups, opt-outs | Delegated OAuth for Google Workspace and Microsoft 365 |
| Interoperability | CSV, private JSON, offline HTML and printable PDF reports, HTTP API | Python SDK, CLI and MCP stdio with read or preparation scopes |

[Data adapters](docs/research/data-adapters.md) · [Model and mail setup](docs/research/provider-adapters.md) · [Transport test](docs/research/mail-check.md) · [Local inference test](docs/research/ollama-check.md)

Provider plans, identity rules, storage permission and availability vary. The live-adapter evidence distinguishes local tests from hosted acceptance. There is no bundled commercial lead database. DNS alone cannot confirm that a mailbox exists. Unknown addresses require a separate choice. Invalid, risky, suppressed and unchecked addresses stay blocked.

## How it runs

```mermaid
flowchart LR
    Browser[Web and desktop] --> API[FastAPI]
    Agent[CLI and MCP] --> SDK[Python SDK] --> API
    API --> DB[(SQLite or PostgreSQL)]
    Worker[Durable job worker] <--> DB
    Worker --> Research[Permitted data sources]
    Worker --> Drafts[Models or templates]
    Worker --> Mail[SMTP and IMAP]
```

The Next application is compiled once. The server, Docker images and desktop program all serve the same interface. Desktop embeds the worker. The Compose deployment gives the worker a separate process. A campaign is checked when you review it and again before handoff. If the relay may have accepted a message, Reachly records the uncertainty and avoids automatic replay.

This version supports one owner per workspace. Inbox assignment is a label. API keys cannot approve or send. The database contains personal data. Provider credentials are encrypted, while prospect fields and message bodies are readable to the database operator. Protect the storage, independent key backup and exports. See [Security](SECURITY.md), [architecture](docs/architecture/architecture.md) and the [security and accessibility review](docs/security-accessibility.md).

## Build with us

Browse the [roadmap](ROADMAP.md) and [changelog](CHANGELOG.md). Start with a [small contribution](CONTRIBUTING.md#good-first-issues), a [template](public/templates/README.md) or an [adapter](docs/architecture/extensions.md). Include a reproducible test using fictional data. [Open an issue](https://github.com/maximally0/reachly/issues/new/choose) or [browse pull requests](https://github.com/maximally0/reachly/pulls).

## License

New Reachly platform code is available under the [MIT license](LICENSE). The supplied landing page, paintings and branding have a separate provenance review. Dependencies retain their own terms. Read the [release boundaries](docs/research/license-provenance.md) and [third-party notices](docs/research/THIRD_PARTY_NOTICES.txt) before redistribution.
