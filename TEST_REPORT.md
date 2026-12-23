# Reachly 0.2.0 verification record

Local preview built on 23 December 2026 UTC. The Windows host used local dates spanning 23 and 24 December. See the [reproduction commands](docs/architecture/release.md), [security and accessibility review](docs/security-accessibility.md) and [release checklist](RELEASE_CHECKLIST.md).

## What ran

| Surface | Observed result | What it establishes |
| --- | --- | --- |
| Engine | **424 passed**, 1 opt-in test skipped, **86%** engine statement coverage | Default suite on Python 3.13.3. The skipped model check passed separately with the real local runtime. |
| PostgreSQL | **23 passed** | The same workspace suite in isolated schemas on a disposable PostgreSQL 17 Alpine server. These repeat checks from the main suite. |
| Production web UI | **19 passed** | Playwright control of Chrome, a production export and a private HTTP server with temporary records. No browser server exceptions in the final log. |
| Responsive review | **92 captures** | 23 rendered states at 1440, 768, 390 and 320 CSS pixels on the final Docker preview. No console errors, document overflow or unexpected horizontal clipping detected by the inspection script. |
| Automated accessibility | **87 application checks**, **4 offline start page checks** | Axe rules tagged for WCAG A and AA, plus separate keyboard, touch, reduced motion, focus, text-spacing and forced-color checks. No flagged rule violations in the tested states. Manual review remains open. |
| Installation | **Source, desktop and container paths exercised** | See the scope and limitations below. |
| Build and source | **Passed** | TypeScript, ESLint, Next production build, Ruff check and formatting, local reference checks, version agreement, 24 guide identifiers and eight JSON templates. |
| Dependencies | **No known findings reported** | npm audit and pip-audit on the exported runtime with optional desktop and PostgreSQL dependencies. Local notices matched 378 groups. This covers package advisories at test time. |

The Windows host used Node 22.14.0, npm 10.9.2, uv 0.12.2, Chrome 159.0.8154.113, Docker Engine 29.9.3 and Compose 5.7.0. The web build used the supplied Next 16.5.1 line. The Linux desktop check used Debian 13 with CPython 3.13.18 inside the frozen runtime. Full results, including raw screenshots and development logs, are intentionally excluded from source archives. The [gallery of product captures](public/screens/) and [tour](docs/launch/reachly-tour.mp4) use fictional records.

## Browser and workflow checks

- [Product tests](tests/browser/product.spec.ts) enter through the original website, search the fictional directory, save a prospect, research its source, enrich and verify a contact, record the basis, edit and approve a draft, configure a sequence, simulate delivery and record a reply. Reply suggestions require review. Separate cases cover pause, resume, stop, saved search recovery, private import and deletion, scoped key revocation and cross-tab sign-out.
- The gallery path loads a starter workflow, uses keyboard controls to change its order, checks the dry run and executes until human review. The import case checks that schedules are disabled, branch targets survive editing and exported definitions exclude records.
- [Accessibility tests](tests/browser/accessibility.spec.ts) cover 34 private states across two widths, two keyboard and reflow states and two narrow multilingual views. The [inspection script](scripts/inspect.mjs) adds desktop and phone Axe checks across 23 states. Three [report previews](tests/browser/reports.spec.ts) complete the 87 application checks. The recipient page was checked separately with scripts disabled. The offline release page uses [a separate four-width pass](scripts/check_start_page.mjs).
- [Display checks](tests/browser/display.spec.ts) use touch events in a mobile Chrome context to reorder a workflow and inspect a manual dry run. Additional captures cover forced colors and CSS text spacing with 1.5 line height, 0.12 em tracking, 0.16 em word spacing and 2 em paragraph spacing. The saved company heading has to appear in the viewport at the top of the new view.
- Generated three one-page A4 samples for company research, a campaign and analytics. Reviewed the rendered pages with Poppler and extracted text with pypdf. The examples identified their sample data and omitted recipient addresses, message text and credentials. Offline HTML reflowed at 360 px and made no external requests. These checks cover the supplied examples. Long names, source paths and free text still deserve review before sharing.
- The [67-second tour](docs/launch/README.md) was recorded through the real demo and edited for time. FFmpeg decoded the complete 1440 × 900 H.264 video. It is a silent captioned walkthrough with a separate WebVTT track.

## Real and simulated integrations

| Path | Evidence | Limit |
| --- | --- | --- |
| [Public directory and research](scripts/verify-source.mjs) | Chrome in a temporary private workspace matched python.org through Wikidata, read three public pages, returned two contact candidates, left the address check **unknown** and saved one unapproved template draft. Zero messages. The workspace was removed. | A single source example. Search coverage and website content can change. |
| [CPU inference](docs/research/ollama-check.md) | Local Ollama 0.40.25 with `qwen2.5:1.5b` generated an unapproved 14-word draft. The evidence matched the fictional record. Latest check recorded 435 input and 70 output tokens, 20.31 s worker time and zero sends. | A small CPU model and one controlled prompt. It is an optional runtime outside the distributed packages. |
| [Mail protocols](docs/research/mail-check.md) | An actual TLS handshake, SMTP conversations and read-only IMAP commands ran against an isolated scripted peer. The untrusted certificate was rejected before the fixture issuer was added to a private TLS context. A changed-subject reply matched the saved message ID and stopped the next-day follow-up. | Fictional DNS and addresses. No external relay, real recipient or reputation check. |
| [Private browser and mail workflow](tests/mail_browser.py) | A separate Chrome test completed sender setup, certificate rejection and recovery, contact entry, verification, approval, test to self, typed campaign activation, mailbox spacing, visible threaded reply and follow-up cancellation. | An isolated test server with real TLS and scripted peers. Neither message left the local lab. |
| [Hosted adapters](docs/research/provider-adapters.md) and [directory adapters](docs/research/data-adapters.md) | Deterministic requests, responses and failures for the hosted model, enrichment, verification, search and OAuth implementations. | Credentials and consent were unavailable for live vendor acceptance. |
| [API and agent clients](tests/test_interfaces.py) | Local HTTP, a Python client, CLI commands and MCP over stdio with restricted keys. Eight read tools, twelve total in preparation mode. A browser owner is required for activation. | No remote MCP host or third-party agent was authorized. |

For public data checks, start the disposable test server on port 7796 and set `REACHLY_PUBLIC_READS=1` before running `node scripts/verify-source.mjs`. The ordinary suite does not require paid providers. Use the [model instructions](docs/research/ollama-check.md) to repeat real inference with a separately installed runtime.

## Deployment and recovery

- Ran the [Compose drill](tests/docker_smoke.py) with the default SQLite deployment and with PostgreSQL 17 behind a private HTTPS proxy. It verified isolated registration, application and worker health, restricted containers, job recovery after restart, simulated delivery, restoration to an empty project, the matching vault, rejection of incorrect keys and refusal to overwrite existing data. The temporary internal CA applied only to the test client.
- The [preview overlay](compose.preview.yaml) published the API on `127.0.0.1:7788` only. The worker had no published port. Both containers reported healthy. The homepage, app, documentation, gallery and health endpoint returned 200. An unauthenticated state request returned 401. The generated OpenAPI document exposed 47 distinct path patterns.
- The source launcher ran from a newly extracted clean archive with its own dependency installation, build, data store and server on a separate port. The preview's ordinary desktop and Docker paths require no host Python or Node installation.
- Both Windows x64 builds and both Debian 13 x86-64 forms started a real native renderer, checked store exclusivity, opened a fictional workspace, returned ten discovered companies, saved one and displayed evidence. Debian used an unprivileged X11 session with external networking disabled and no Python on the system path. Windows used the installed WebView2 runtime. A process test verified lock recovery after exit without normal cleanup.
- These are unsigned local-preview builds. The checks do not cover a fresh Windows VM, Apple hardware, signed distribution, native Wayland or a public internet deployment. See [desktop coverage](docs/architecture/desktop.md) and [Linux checks](docs/architecture/linux-desktop.md).

## Local timing sample

[The measurement script](scripts/measure.mjs) used fresh Chrome contexts at 1280 × 800 with reduced motion, HTTP cache disabled and the final Docker preview served on loopback. Each column is the median of three samples. CPU rate limiting is synthetic. No mobile network or real directory latency is implied.

| Measurement | Normal CPU | 4× CPU slowdown |
| --- | ---: | ---: |
| First contentful paint | 116 ms | 268 ms |
| Largest contentful paint before interaction | 440 ms | 1,476 ms |
| Demo button visible | 389 ms | 1,497 ms |
| Click demo to visible overview | 258 ms | 1,101 ms |
| Search click to first sample result | 880 ms | 978 ms |
| Transferred on the welcome page | 740 KiB | 740 KiB |
| Initial layout shift | 0 | 0 |

A separate synthetic batch of 1,000 companies with unique addresses took 7.04 seconds in one SQLite TestClient run. Indexing existing addresses once per write transaction reduced the same local check to 0.15 seconds. This is one host and one batch. Database size, hardware and concurrent workers affect the outcome.

## Defects found and addressed

| Finding | Change and retest |
| --- | --- |
| Original page hydration warning, illustrated data and placeholder navigation | Kept the original composition, fixed motion consistency, labelled the sample and connected local destinations. Captured the original and reviewed the export at wide and narrow widths. |
| Keyboard focus could be lost or reopen search | Close dialogs before unmounting, handle composition-aware Enter and restore focus. Checked opening and closing by keyboard, using the mobile drawer and moving a workflow node. |
| Duplicate title in the printable summary could satisfy a test before the company was open | Assert the actual H1 and scope evidence checks to the company profile. Check exported summaries independently. |
| Rapid navigation could produce a server exception after a browser canceled a file request | Stream response events directly. Test early disconnects, genuine errors, headers and duplicate cookies. |
| New company creation returned to the directory | The successful save navigates once. Tested the new profile, reload and cancel paths. |
| Time drift delayed inbox updates | Compare queue deadlines with server timestamps. Verify the reply appears on screen after advancing the mail fixture clock. |
| Existing vault key or old schema could be mishandled during recovery | Test migration rollback, repeat initialization, missing key failure, wrong-key rejection, future versions and a new restore target. |
| A dependency audit flagged a build-only imaging package | Removed the dependency and used the existing icon pipeline. Checked lockfiles, notices and both audits again. |

### Build notes

The source installer encountered npm peer range warnings for eslint-plugin-import, eslint-plugin-jsx-a11y and eslint-plugin-react with ESLint 10. The locked installation, lint and production build passed. The [launcher tests](tests/test_bootstrap.py) check the diagnostic log, mixed warnings, unknown packages and actual installation failure handling.

The installed FastAPI test client emits an upstream Starlette deprecation warning about its httpx transport. This affects test tooling. PyInstaller reported two unavailable pycparser table modules during Windows analysis. The built executables started successfully and passed the native interaction checks. No code-signing, accessibility certification, hosted-provider acceptance or independent penetration test is implied.
