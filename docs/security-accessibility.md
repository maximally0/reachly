# Security, privacy and accessibility review

**Reachly 0.2.0 · Local preview · 23 December 2026 UTC**

This review describes the implementation and tests in this checkout. It covers the local browser, desktop packaging, protected self-hosting path and controlled providers. It is an engineering record. An independent production security assessment, human assistive-technology study and formal WCAG determination are still outstanding.

[Reproduce the tests](../TEST_REPORT.md) · [Report privately](../SECURITY.md) · [Before launch](../RELEASE_CHECKLIST.md)

## Who can do what

| Actor | Available actions | Boundary |
| --- | --- | --- |
| Unauthenticated visitor | Open public pages, sign in, create a workspace if permitted, start a demo if enabled | Registration on HTTPS requires the operator's setup code. The HTTPS overlay disables new demos by default. |
| Demo owner | Research fictional businesses, draft, simulate delivery, explore reports and workflows | Separate expiring workspace. No configured provider access or real delivery path. Demo CSV rows and report headers identify sample data. Exit removes the sample workspace. |
| Private owner | Manage records, policies, providers, schedules and campaigns. Export or remove the workspace. | One authenticated owner. Removing a workspace requires its ID and the current passphrase. In-flight work blocks deletion. Assignment labels do not create a second identity. |
| Read client | Inspect approved data collections, job results and selected exports | A read credential can expose business and contact data. It cannot configure integrations, export the full database, approve drafts, launch or respond. |
| Prepare client | Read plus supported prospect, search and preparation work | May consume configured provider credits. Cannot record a new contact basis through the lead endpoint, approve, activate mail or elevate its own permissions. |
| Email recipient | Submit an opt-out with the opaque link from their mail | Limited to the issuing workspace and target address. A GET does not change state. Repeated POSTs are idempotent. The page needs no scripts, account or network assets. |
| Host administrator | Operate the database, key and worker | Must be trusted with the workspace. A host compromise can expose both records and provider credentials. |

## How data moves

Private data lives on this installation. A requested operation may still disclose specific data to a provider. For example, domain verification asks DNS about a domain. Connecting a remote verifier can expose the whole address. A model can receive the company, selected research and a reply. Sending discloses the message to a mail transport and its recipient.

The [data source matrix](research/data-adapters.md) and [provider reference](research/provider-adapters.md) describe each path. The local template requires no model request. Ollama targets a service on the worker's own loopback. Review the model's own configuration separately. There are no application analytics beacons in this build. Local fonts, script hashes and same-origin resources support offline demo use. The browser timing check flags any off-origin request it observes during the tested sequence.

## Controls and evidence

### Authentication and storage

- [Authentication middleware](../engine/auth.py) checks the configured host, browser origin, cross-site headers, a custom mutation header and request length. The public token-bound unsubscribe action uses its own authorization. Loopback HTTP is for local operation. Remote hosting needs a dedicated HTTPS origin and a setup code of at least 16 characters.
- Passwords are hashed with Argon2. Session and API tokens are opaque. The database stores token digests. Browser cookies use HttpOnly and SameSite Lax, with a secure host cookie on HTTPS. Sessions expire after 12 hours. Private API keys expire after 90 days. The owner can revoke keys. Creation reveals a key once.
- The server checks the expected workspace on application requests and the browser signals other open tabs when the session changes. Rate buckets cover authentication, token use and opt-out submissions. The standard server disables request access logs. Avoid reverse-proxy logging of authorization headers, callback URLs and opt-out paths.
- The [storage layer](../engine/store.py) encrypts provider credentials and temporary OAuth payloads with Fernet. Other records including research, addresses, contacts, audit details and message bodies are readable in the database. Protect the disk, backup files, logs and exports. Local key files are created with restricted file modes where supported. Check ACLs on Windows.
- Migrations run within a transaction. Gaps, future schemas, interrupted changes and an unavailable original key fail closed. Deleting a workspace cascades through its related database records. It cannot remove historical backups, exports or records already disclosed to another service.

### Untrusted material and external actions

- [Public HTTP transport](../engine/sources/transport.py) validates destination addresses, pins connections, bounds downloads and restricts redirects. The research path checks crawl rules. The adapters avoid executing downloaded scripts. A permitted URL still needs the operator's authority to use the result.
- Imported spreadsheets are schema checked before a batch is written. CSV output neutralizes formula-leading cells. Message contents, model output and source excerpts are rendered as text. Report downloads serialize a small summary with a restrictive document policy. Free-text descriptions, source paths and names can still identify people. Review before sharing.
- [Model adapters](../engine/providers/writing.py) treat content as untrusted input, expose no tools and check structured output and supporting quotes. Matching an excerpt does not prove the message's conclusions. Model errors, invented claims and malicious embedded instructions still require human review.
- [Campaign preflight](../engine/campaigns.py) checks recipient identity, reviewed text, tested sender, opt-outs, documented contact basis, address status, duplicate recipients and sender information. An inconclusive address needs a deliberate override. Verification expires after 30 days. A typed action is required for delivery. A test message is addressed to the configured sender.
- [Dispatch](../engine/delivery.py) rechecks conditions, reserves the job before handoff and enforces daily limits and mailbox spacing. Uncertain outcomes require manual reconciliation. A pause or suppression cannot recall an SMTP handoff already under way. Monitor the inbox and review sync warnings before resuming.
- The [controlled mail test](research/mail-check.md) exercises real TLS, SMTP and IMAP with an isolated local peer. The [Ollama check](research/ollama-check.md) exercises actual local inference. Credentialed hosted provider behavior needs separate acceptance with approved accounts.

### Deployment boundaries

Use [the deployment guide](architecture/deploy.md) to configure origin, setup code, protected volumes and a separate key backup. Keep the owner account and signing host private. Do not run competing restores against a live worker. Check worker health before assuming that jobs will progress. Avoid exposing a development server. A single SQLite host or modest PostgreSQL installation is the current evaluation target. Large multi-tenant installations need workload, abuse and incident-response testing.

Dedicated checks cover [workspace isolation](../tests/test_workspace.py), [data recovery](../tests/test_migrations.py), [delivery races](../tests/test_delivery_safety.py), [provider transport](../tests/test_providers_transport.py), [public source safety](../tests/test_sources_security.py), [scoped clients](../tests/test_interfaces.py) and the [container recovery drill](../tests/docker_smoke.py). Dependency audits and source checks are point-in-time signals. They do not review the entire OS, browser, model weights or all possible dependency behavior.

## Accessibility review

The target is [WCAG 2.2 AA](https://www.w3.org/TR/WCAG22/). The implementation uses native controls and dialogs, a skip link, a keyboard search shortcut, labelled fields and errors, active navigation, focus outlines, reduced motion, text status labels and explicit controls for changing workflow order. Relevant pages can be used without dragging. Wide data tables have a bounded scroll region. The recipient page is usable with JavaScript disabled.

| Check | Method and observation |
| --- | --- |
| Core routes | The [inspection script](../scripts/inspect.mjs) visits 23 rendered states at each of 1440, 768, 390 and 320 CSS pixels. It checks page width, samples clipping, records console errors and runs Axe for desktop and phone widths. |
| Private setup and errors | The [browser test](../tests/browser/accessibility.spec.ts) exercises invalid credentials, registration, first run, empty states, mail and model dialogs and lost connectivity. It checks dialog focus return. |
| Keyboard | The browser generated real key events for Tab, Enter, Escape, Control+K and workflow order controls. Reviewers inspected screenshots. The test caught a search overlay reopening and focus loss when a dialog unmounted. Both received regression coverage. |
| Reflow and translation | A 640 × 400 CSS viewport represents the space available at 200% on a 1280 × 800 window. Additional 320 px checks cover search, long identifiers, bidirectional company names and report previews. The [display checks](../tests/browser/display.spec.ts) add touch input, forced colors, wider tracking, word spacing, line height and paragraph spacing. These are browser simulations. A physical pinch-zoom test is pending. |
| Reports | The [report tests](../tests/browser/reports.spec.ts) exercise company, campaign and analytics previews, standalone phone-width HTML, keyboard-accessible controls and Chromium's tagged PDF output. Sample A4 renders were inspected. No PDF/UA claim is made. |
| Internationalization | [The typed catalog](../src/lib/i18n.ts) covers first run, primary navigation, dates, money and counts. Locale-aware time formatting and automatic direction are used for business content. English is the shipping language. Inline labels, documentation, server errors and full bidirectional layout require more work for a second language. |

### Human review handoff

The following manual assistive-technology checks are **pending**. Record platform, browser, input device, assistive technology and exact step for every finding.

1. With NVDA and Windows Chrome or Edge, create a workspace, induce a sign-in error and confirm the explanation, field hint, error recovery and new page name are announced once.
2. With VoiceOver on macOS or iOS and TalkBack on Android, explore a company, inspect evidence, edit a draft and return from a modal. Verify reading order, shortcut alternatives and the distinction between simulated and live actions.
3. On a physical touch device and with a switch or keyboard, reorder two workflow nodes, set a condition, verify the false destination and run a preview. Confirm the order change is announced.
4. At 200% and 400% browser zoom, increased text spacing, forced colors and reduced motion, inspect the launch confirmation, long tables, contact checks and recovery errors. Confirm focused controls are never obscured.
5. Read an exported document with a screen reader. Verify headings, order, list associations, status labels and source references. Try the unsubscribe path without scripts and inspect the final confirmation.

See [the verification record](../TEST_REPORT.md) for final counts, build hardware, timing measurements and known gaps.
