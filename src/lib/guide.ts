type Section = {
  heading: string;
  copy: string;
  command?: string;
  href?: string;
  action?: string;
};
export type Guide = {
  id: string;
  group: string;
  title: string;
  intro: string;
  sections: Section[];
  image?: string;
};
const release = "0.2.0";
export const guides: Guide[] = [
  {
    group: "Start here",
    id: "introduction",
    title: "Meet Reachly",
    intro:
      "Find a company, check what you know about it and start a conversation from one workspace you control.",
    image: "overview",
    sections: [
      {
        heading: "Try a campaign without an account",
        copy: "Choose Explore the demo. Meridian is a fictional business with sample contacts and campaigns. Its data source, mailbox checks and delivery are simulated. You can test every review step without a sign-up or a credit card.",
        href: "/app/",
        action: "Open Reachly",
      },
      {
        heading: "Choose where your data lives",
        copy: "The Windows app runs a private server on your computer while the window is open. A self-hosted installation can keep checking schedules and inboxes while you are away. Each workspace has one owner and separate access keys.",
      },
      {
        heading: "Start with one company",
        copy: "Create a workspace when you are ready. You can search a free public directory, import your own CSV, and write a first draft without a paid subscription. External services are optional.",
      },
    ],
  },
  {
    group: "Start here",
    id: "quick-start",
    image: "welcome",
    title: "Your first campaign",
    intro:
      "A five-minute tour using fictional records. You can switch to a fresh workspace afterwards.",
    sections: [
      {
        heading: "1. Open the example",
        copy: "Choose Explore the demo. In Discover, keep the sample directory selected and click Find companies. Expand Why this match on a row. Choose Park Avenue Counsel or another sample firm and save it to a list.",
        href: "/app/#discover",
        action: "Start exploring",
      },
      {
        heading: "2. Inspect a company",
        copy: "Open a saved company and run research. Inspect the source excerpts. Click Enrich, then Verify. Edit the prospect to record a sample contact basis if one is missing. Use a confirmed address for this walkthrough.",
      },
      {
        heading: "3. Write one introduction",
        copy: "Click Create draft. The built-in template works offline. Replace the opening line, check the recipient, and approve the draft. An approval never sends email by itself.",
      },
      {
        heading: "4. Simulate delivery",
        copy: "Choose Use in campaign, name the sequence and save for review. Check the sender and recipients. Run simulation and type SIMULATE. Open the delivery record and select Record response to see how replies stop follow-ups.",
      },
      {
        heading: "5. Make it yours",
        copy: "Choose Create workspace to leave the demo and discard its records. Set a workspace ID and a long passphrase. Add your sender details in Settings. Connect a mailbox and review each recipient’s permission before live sending.",
      },
    ],
  },
  {
    group: "Install",
    id: "desktop",
    title: "Desktop installation",
    intro:
      "Run the application on a personal computer with the server and interface bundled together.",
    sections: [
      {
        heading: "Windows 11 · x64",
        copy:
          "Use the local Reachly " +
          release +
          " Windows package. Open the portable executable, or extract the full ZIP and start Reachly.exe inside the extracted folder. Keep the ZIP contents together. The preview is unsigned. Verify the checksum and publisher before running any binary.",
      },
      {
        heading: "What is included",
        copy: "The Windows bundle contains Python, the web interface, a worker and a local database engine. It uses Microsoft Edge WebView2. If your computer lacks this runtime, install it from Microsoft or use the browser edition.",
      },
      {
        heading: "Local storage and schedules",
        copy: "The desktop app keeps data in your operating system’s application data folder. Closing it stops background work. Scheduled tasks can resume when you next open it. Use the server edition for continuous operation.",
      },
      {
        heading: "Debian 13 · x86-64",
        copy: "Open the .deb in your package installer, then launch Reachly from Applications. For a portable installation, extract the .tar.gz and run Reachly inside the folder. Both use GTK 3 and WebKitGTK 4.1. See docs/architecture/linux-desktop.md for system libraries and checksums.",
      },
      {
        heading: "macOS",
        copy: "Use the browser with Docker or the source installation. This release has a native build recipe, but no verified Mac binary. A Mac with signing and notarization credentials is needed for an official distribution.",
      },
    ],
  },
  {
    group: "Install",
    id: "docker",
    title: "Docker installation",
    intro:
      "Start the browser app and an independent worker on the same machine.",
    sections: [
      {
        heading: "Start the services",
        copy: "Install Docker with Compose v2, start the engine and open a terminal in the Reachly project directory. This builds a local image and creates a persistent SQLite volume.",
        command: "docker compose up --build --wait",
      },
      {
        heading: "Check the installation",
        copy: "Open http://127.0.0.1:7788/app/ on this machine. The health endpoint should report status ok and worker true. The UI and API share one origin.",
        command: "docker compose ps",
      },
      {
        heading: "Keep your records",
        copy: "The following command stops the services while retaining their named volume. Avoid the volume removal option. Before upgrading, verify a backup and preserve the vault key separately.",
        command: "docker compose down",
      },
      {
        heading: "Use a different local port",
        copy: "Set REACHLY_PORT in the shell before starting Compose if 7788 is already occupied. Use the same port in your browser. Keep the loopback bind for a personal installation.",
      },
    ],
  },
  {
    group: "Install",
    id: "self-hosting",
    title: "Self-hosting & recovery",
    intro:
      "Operate a long-running workspace with one trusted owner per workspace. There is no shared team login or role hierarchy.",
    sections: [
      {
        heading: "Define the public address",
        copy: "Use an HTTPS reverse proxy. Set REACHLY_ORIGIN to the exact HTTPS origin without a path, preserve Host and set a random REACHLY_SETUP_CODE of 16 or more characters. Protect registration and rate-limit requests at your proxy. Disable public demos with REACHLY_DISABLE_DEMO=1.",
      },
      {
        heading: "Storage choices",
        copy: "Use local persistent storage for SQLite. Do not place an active database in OneDrive or on a network share. For PostgreSQL, point all processes to the same dedicated database and share one vault key. See docs/architecture/deploy.md for the Compose overlays, secrets and restore procedure.",
      },
      {
        heading: "Separate processes",
        copy: "Set REACHLY_WORKER=separate on the API. Run this command in another process with the same data, origin and key configuration. Keep that process supervised.",
        command: "python -m engine worker",
      },
      {
        heading: "Back up a native SQLite installation",
        copy: "Create a new path for each backup. The engine validates integrity. Copy vault.key separately to protected storage. To restore, stop all processes and put the database and original key in a clean data folder. Test in isolation before allowing queued mail to resume.",
        command: "python -m engine backup --output reachly-backup.sqlite3",
      },
      {
        heading: "Before an update",
        copy: "Pause campaigns, let active requests finish and back up storage and secrets. For PostgreSQL use pg_dump and verify pg_restore into an empty database. Retain the previous source and archive. Migrations run on startup. Roll back code and data together.",
      },
    ],
  },
  {
    group: "Use Reachly",
    id: "sources",
    title: "Discovery & research",
    intro:
      "Turn a plain-language description into a list you can check, one source at a time.",
    image: "discover",
    sections: [
      {
        heading: "Choose a source",
        copy: "Wikidata is a public directory with uneven coverage. Try a known organization such as Python Software Foundation. Saved prospects ranks your own records. Website URLs accepts a short set of known sites. A query is sent to the chosen provider.",
      },
      {
        heading: "Read the explanation",
        copy: "The score is a rules-based estimate from keywords, industry, country and available size data. Inspect the reasons and original listing. Unsupported criteria stay unknown. A large score is not proof.",
      },
      {
        heading: "Collect evidence",
        copy: "Run research only where permitted. The worker reads bounded public pages, honors site rules and extracts text without executing page scripts. Review dates and source excerpts before using any detail. Correct company fields from Edit.",
      },
      {
        heading: "Bring a CSV",
        copy: "Use UTF-8 with name and domain columns. Up to 1,000 rows and 2 MB per file. Multiple tags use a vertical bar. Duplicate companies join the chosen list without overwriting their stored contact.",
        command:
          "name,domain,contact,email,role,industry,employees,tags,basis,source",
      },
    ],
  },
  {
    group: "Use Reachly",
    id: "companies",
    title: "Company profiles & lists",
    intro:
      "Keep one company record per domain, with an editable brief, source links, contact evidence and a pipeline stage.",
    image: "profile",
    sections: [
      {
        heading: "Bring an existing list",
        copy: "Choose Import CSV in Prospects, then download the header sample or paste records below. Use UTF-8 and include name and domain. Add optional columns only for data you have permission to process. Invalid rows roll back the import.",
        command:
          "name,domain,contact,email,role,tags\nNorth Studio,north.example,Jordan Lee,jordan@north.example,Owner,Studios",
      },
      {
        heading: "Merge duplicates",
        copy: "Reachly normalizes company domains and addresses. A matching domain or email can add a list tag to the existing record. It does not replace the existing contact. Edit that record explicitly to change a contact.",
      },
      {
        heading: "Audit your evidence",
        copy: "Open a company, choose Run research and examine the source links and excerpts. The fit score estimates a match with a search. Extraction confidence describes how much was found. Neither verifies a mailbox or gives permission to send.",
      },
      {
        heading: "Keep a list up to date",
        copy: "Select rows in Prospects to add a shared list tag. From a company profile, edit the lists, contact and pipeline stage. Changing an email resets verification and draft approval. Keep fresh evidence for each address.",
        href: "/app/#prospects",
        action: "Open prospects",
      },
    ],
  },
  {
    group: "Use Reachly",
    id: "verification",
    image: "enrichment",
    title: "Contacts & verification",
    intro:
      "Keep evidence for each contact. A successful check cannot guarantee future delivery.",
    sections: [
      {
        heading: "Follow a waterfall",
        copy: "In Settings → Models & data, arrange website, Hunter and Anymail Finder in priority order. Set a threshold. The strongest candidate is shown for review and an existing address is preserved. Results may be cached for seven days. Refresh can consume credits.",
      },
      {
        heading: "Interpret a check",
        copy: "Invalid means a definitive validation failure such as bad syntax or a null mail exchanger. Risky includes disposable or ambiguous results. Unknown includes inconclusive mailbox checks. A confirmed mailbox requires evidence from the optional verification service. DNS alone cannot confirm it.",
      },
      {
        heading: "Know what leaves the server",
        copy: "DNS checks send domain names to your resolver. A configured Reacher service receives the address and may attempt SMTP verification. Check provider permissions and terms before enabling it. Reachly itself does not conduct direct SMTP mailbox probes.",
      },
      {
        heading: "Before sending",
        copy: "Record the basis for each contact. The preflight checks the address and the age of the most recent verification. Unknown results require an explicit choice. Invalid, risky, unchecked and suppressed addresses cannot be enrolled.",
      },
    ],
  },
  {
    group: "Use Reachly",
    id: "ai",
    image: "drafts",
    title: "AI providers & templates",
    intro:
      "Start with a local template or use a model you already have access to.",
    sections: [
      {
        heading: "No model required",
        copy: "Use placeholders in Settings → Models & data or when creating a new draft. Replace vague text with a concrete offer and a question.",
        command:
          "Hi {first},\n\nI’m reaching out about {service} at {company}. {offer}\n\nWould a short example help?",
      },
      {
        heading: "Connect a hosted model",
        copy: "Choose OpenAI, Anthropic, Gemini or Groq. Enter your own API key and a model ID authorized for your account. Use optional per-million-token rates for cost estimates. Saving a provider does not test it. Generate a draft from a non-sensitive company first. Check the cited fact, the sender and the proposed offer.",
      },
      {
        heading: "Use Ollama",
        copy: "Install a supported model on the worker machine. The local adapter uses 127.0.0.1:11434 and checks for a remote model. A Docker worker cannot reach the host through its own loopback. Use a native worker for the simplest setup.",
      },
      {
        heading: "Check the evidence",
        copy: "Hosted models receive the selected research text, your prompt and offer, and the latest incoming text for reply suggestions. Review source excerpts, claims and tone. Generated text cannot approve or send itself.",
      },
    ],
  },
  {
    group: "Use Reachly",
    id: "campaigns",
    title: "Campaign configuration",
    intro:
      "A reviewed draft, a tested sender and a deliberate launch are separate steps.",
    image: "campaigns",
    sections: [
      {
        heading: "Approve the exact message",
        copy: "In Drafts, compare versions, edit the text, and approve the one addressed to the intended recipient. A changed address requires verification and a new approval. Select approved messages in Campaigns → New campaign.",
      },
      {
        heading: "Set a schedule",
        copy: "Choose the mailbox, an IANA timezone and a local date and time. Leaving the start blank makes the campaign eligible immediately after activation. Add up to four follow-ups, each at least a day after the previous message. Review the shared text.",
      },
      {
        heading: "Run preflight",
        copy: "Check sender name, postal address, contact basis, address freshness and the recipient list. Test to self queues the first approved message to the configured sender. On live accounts this is real mail. Confirm only when authorized.",
      },
      {
        heading: "Launch and supervise",
        copy: "Review the exact count and type the requested phrase. Delivery also depends on scheduling, provider policy, suppression and daily limits. Pause stops future reservations. It cannot recall a message already handed off. Check Activity for uncertain results before attempting another send.",
      },
    ],
  },
  {
    group: "Use Reachly",
    id: "sending",
    title: "Mailboxes & replies",
    intro:
      "Connect only mailboxes you control and are authorized to use for this purpose.",
    image: "inbox",
    sections: [
      {
        heading: "Secure SMTP and IMAP",
        copy: "In Settings → Mailboxes enter your sender, provider hostnames and account credentials. SMTP uses implicit TLS on 465 or STARTTLS on 587. Incoming mail uses IMAP over TLS on 993. Use an account-specific app password when supported. Only public destinations are accepted.",
      },
      {
        heading: "Google Workspace and Microsoft 365",
        copy: "Set up a delegated OAuth application with the callback shown in Reachly. Your administrator must permit SMTP and IMAP access. Provide a client ID and any required secret and authorize in your browser. On desktop, follow Open browser sign-in, sign in to the same workspace in the system browser and connect there. Keep the desktop application open. See docs/research/provider-adapters.md for scopes and restrictions. Never paste an app secret into chat.",
      },
      {
        heading: "Watch for replies",
        copy: "The worker checks tested IMAP mailboxes periodically. Matching conversations appear in Inbox. Assign a label, change status or edit a suggested response. Review reply requires separate confirmation. Record an unmatched reply or bounce manually from campaign history.",
      },
      {
        heading: "Handle opt-outs",
        copy: "Include accurate sender details and honor contact preferences. On an HTTPS server the worker also adds a recipient-specific unsubscribe link. The provider is responsible for signing mail. Local campaigns require incoming mail. Review applicable policies and eligibility before sending.",
      },
    ],
  },
  {
    group: "Use Reachly",
    id: "workflows",
    title: "Visual workflows",
    intro:
      "Build a sequence of real operations. Review and delivery checkpoints require human action.",
    image: "workflows",
    sections: [
      {
        heading: "Choose a starting point",
        copy: "Open a gallery definition or create a new workflow. A discovery step uses your selected source. For an existing list, choose a list name or a specific company. Running against one company skips discovery.",
        href: "/gallery/",
        action: "Browse templates",
      },
      {
        heading: "Edit the route",
        copy: "Drag a node or use its up and down controls. Choose Condition and set the field. True goes to the next node. False goes to a later numbered step or ends that branch. Recheck branch numbers after reordering. Cycles are rejected.",
      },
      {
        heading: "Estimate first",
        copy: "Preview run validates the definition and saves it. Counts are upper bounds. Model estimates assume 1,000 input and 250 output tokens per draft. Provider charges are separate. Saving a recurring schedule activates it. Start with Manual only.",
      },
      {
        heading: "Review and continue",
        copy: "Open Run history. Review waits for a draft approval. Send waits for delivery of that draft through an owner-launched campaign. A workflow cannot grant its own sending rights. Errors and retries appear in Activity.",
      },
      {
        heading: "Share a definition",
        copy: "Export downloads JSON without enrolled contacts or credentials. Schedules are reset. Remove private details you wrote into free-text queries, prompts or tags before sharing.",
      },
    ],
  },
  {
    group: "Use Reachly",
    id: "signals",
    image: "signals",
    title: "Signals & reporting",
    intro:
      "Watch a source, inspect what changed and measure outcomes from saved activity.",
    sections: [
      {
        heading: "Add a watch",
        copy: "Choose a company and a permitted HTTPS page or feed. Set optional keywords and how often to check. Start with Record the signal. An automatic refresh or draft can consume credits. An item may have an observation time but no publication time.",
      },
      {
        heading: "Read the pipeline",
        copy: "Analytics counts stored prospects, verified addresses, outbound messages accepted by SMTP, recorded replies and bounces. Test messages are excluded. Accepted messages may still bounce. Multiple replies can come from one contact.",
      },
      {
        heading: "Export privately",
        copy: "Open Print / PDF on a company, campaign or analytics page. Review the summary and save a PDF or an offline HTML copy. CSV is available for your CRM. Workspace JSON excludes credentials.",
      },
    ],
  },
  {
    group: "Use Reachly",
    id: "analytics",
    title: "Analytics & exports",
    intro:
      "Separate measured message activity, current prospect status and usage estimates.",
    image: "analytics",
    sections: [
      {
        heading: "Read the pipeline",
        copy: "Pipeline coverage counts unique companies for each condition. It is possible to import a lead with an existing meeting but no Reachly outreach. Treat each count independently.",
      },
      {
        heading: "Read mail results",
        copy: "Sent means the relay accepted a message, or the demo simulated acceptance. It does not prove inbox placement. Replies are recorded messages, not unique people. Test messages are excluded. The seven-day view uses the current device’s local date.",
      },
      {
        heading: "Check costs",
        copy: "Set provider prices before generating work. Some services omit usage counts or bill retries. An unpriced operation has no dollar estimate. Review your provider’s invoice for actual charges.",
      },
      {
        heading: "Share a report",
        copy: "Choose Print / PDF on a profile, campaign or Analytics. Preview the summary, then choose Save HTML or Print or save PDF. Contact fields and message bodies are excluded. Check names, notes and sources before sharing. Prospect, signal, message and usage CSV files can include private data.",
        href: "/app/#analytics",
        action: "Open analytics",
      },
    ],
  },
  {
    group: "Developers",
    id: "architecture",
    title: "How it fits together",
    intro:
      "One HTTP API serves the same static Next application on desktop and on your server.",
    sections: [
      {
        heading: "One engine",
        copy: "The compiled UI talks to FastAPI. The worker claims durable jobs inside a transaction and makes external requests outside it. SQLite supports a single local host. PostgreSQL can coordinate processes across hosts. The desktop package embeds both the API and a worker.",
      },
      {
        heading: "Data boundaries",
        copy: "Every record belongs to a workspace. Provider keys are encrypted with a separate vault key. The demo blocks external adapters. The SMTP outbox records its intent first and holds ambiguous delivery for human inspection.",
      },
      {
        heading: "Read the source",
        copy: "Start with engine/app.py and engine/store.py. Follow a job through engine/worker.py and engine/operations.py. See docs/architecture/architecture.md for a system diagram and deployment constraints.",
      },
    ],
  },
  {
    group: "Developers",
    id: "api",
    title: "HTTP API & Python SDK",
    intro:
      "Generate a scoped key in Settings → API access. Keep it in a secret store and pass it to the tools through the environment.",
    sections: [
      {
        heading: "Inspect the contract",
        copy: "Read the machine-readable OpenAPI schema from this installation. Requests use an Authorization bearer token. Add X-Reachly with value 1 on writes. The SDK handles this for you.",
        href: "/api/openapi.json",
        action: "Open API schema",
      },
      {
        heading: "Start read-only",
        copy: "Set REACHLY_URL and REACHLY_TOKEN in a trusted terminal. The default local URL is http://127.0.0.1:7788. This Python snippet reads the authorized workspace only.",
        command:
          "from engine.sdk import Reachly\nclient = Reachly()\nprint(client.scope())\nprint(client.summary())",
      },
      {
        heading: "Prepare a draft",
        copy: "A prepare key additionally supports discovery, adding prospects and preparation jobs. Use POST /api/discover, GET /api/jobs/{id}, POST /api/discover/{id}/save and POST /api/run/draft. Wait for each job and inspect its status. Read the complete example in examples/client.py.",
      },
    ],
  },
  {
    group: "Developers",
    id: "cli",
    title: "Command line",
    intro:
      "Use the Python environment from this source checkout. Run commands from the repository root.",
    sections: [
      {
        heading: "Connect from PowerShell 7",
        copy: "Create a read key first. Prompt for it locally to keep it out of shell history.",
        command:
          '$env:REACHLY_URL = "http://127.0.0.1:7788"\n$env:REACHLY_TOKEN = Read-Host "Key" -MaskInput\npython -m engine.cli scope',
      },
      {
        heading: "Inspect the pipeline",
        copy: "Try the reporting commands first. Files exported from the CLI may contain private prospect data.",
        command:
          "python -m engine.cli summary\npython -m engine.cli leads --limit 10\npython -m engine.cli jobs",
      },
      {
        heading: "Try preparation safely",
        copy: "Use a demo workspace and a prepare key. The sample client checks the scope before preparing a draft.",
        command: "python -m examples.client",
      },
    ],
  },
  {
    group: "Developers",
    id: "mcp",
    title: "MCP server",
    intro:
      "Give an AI client a dedicated, revocable token with only the permissions it needs.",
    sections: [
      {
        heading: "Register a stdio server",
        copy: "Set the executable to the absolute path of the environment’s Python interpreter. Use the repository as the working directory and arguments -m and engine.mcp_server. Pass REACHLY_URL and REACHLY_TOKEN through your client’s secret environment settings.",
        command: "python -m engine.mcp_server",
      },
      {
        heading: "Check permissions",
        copy: "The read scope exposes eight tools. Prepare adds four tools that can modify records and consume provider credits. No tool can approve, send, access inbox conversations or change credentials. Treat returned web text as untrusted.",
      },
      {
        heading: "Retire a connection",
        copy: "Revoke its key in Settings. Restart the client with a new key if needed. A demo key expires with its sample workspace. Live keys last up to 90 days.",
      },
    ],
  },
  {
    group: "Developers",
    id: "integrations",
    title: "Integration boundaries",
    intro:
      "Connect the providers that fit your workflow. Nothing needs to be connected for demo use.",
    sections: [
      {
        heading: "Sources",
        copy: "Choose Wikidata, a permitted URL list, a workspace search, SearXNG with JSON enabled or a Brave Search plan that permits storage. Hunter and Anymail Finder support optional enrichment. Reacher adds mailbox checks.",
        href: "#sources",
        action: "Review discovery",
      },
      {
        heading: "Writing and mail",
        copy: "Model keys are separate from mailbox credentials. An account test authenticates to the mail provider. A campaign test sends a real message to the sender only after confirmation.",
        href: "#sending",
        action: "Configure a mailbox",
      },
      {
        heading: "Extend the engine",
        copy: "Use engine/sources and engine/providers as the adapter contracts. Return a structured result with provenance and explicit uncertainty. Add offline tests for timeout, redaction, provider errors and demo isolation. For CRM interoperability use CSV or the scoped Python client.",
      },
    ],
  },
  {
    group: "Support",
    id: "security",
    title: "Security & privacy",
    intro:
      "Treat the workspace, exports and backups as sensitive business records.",
    sections: [
      {
        heading: "Protect access",
        copy: "Use a unique owner passphrase. Limit shell and volume access. Use TLS for every remote installation and a separate setup code. Give each integration a separate key. The browser session expires after 12 hours. Change your passphrase in Settings → Data & privacy to close other sessions. You can revoke all existing API keys there too.",
      },
      {
        heading: "Know the storage model",
        copy: "Passphrases use Argon2. Provider material is encrypted with a Fernet key. The default key file is separate from the database but on the same host. Prospect and message content is stored in readable database fields. Use encrypted disks and restricted backups.",
      },
      {
        heading: "Limit disclosure",
        copy: "The UI loads its own fonts and assets. Providers receive data only for configured operations. Review model retention and website permissions. Deleting a workspace cannot remove prior exports, provider copies or backups.",
      },
    ],
  },
  {
    group: "Support",
    id: "troubleshooting",
    title: "Troubleshooting",
    intro:
      "Start with Activity. Each task shows its outcome, attempts and schedule.",
    sections: [
      {
        heading: "Nothing is running",
        copy: "Check the health endpoint. If worker is false for more than two minutes, restart the worker with the correct data directory and origin. Use exactly the configured hostname and port.",
        command: "python -m engine.cli health",
      },
      {
        heading: "No results",
        copy: "Use fewer filters or try a known organization. A website can disallow reading. Choose another permitted source or import a CSV. Do not bypass site rules.",
      },
      {
        heading: "Unreadable incoming messages",
        copy: "If a mailbox warning appears, review the original messages outside Reachly. Record any missed replies and suppress all opt-outs. Sync the account again, then use Confirm manual review in Mailboxes. Follow-ups require a recent sync. A skipped email will not be replayed automatically.",
      },
      {
        heading: "A campaign is blocked",
        copy: "Check the account test, postal address, contact basis, freshness, approval status and suppression list. If delivery is uncertain, check the provider’s sent folder and message ID before taking action.",
      },
      {
        heading: "Lost key or passphrase",
        copy: "Restore the original vault key from a secure backup if the engine refuses to open a database. There is no hosted password reset. Start a separate installation for a clean workspace without overwriting the original.",
      },
    ],
  },
  {
    group: "Support",
    id: "contributing",
    title: "Development setup",
    intro:
      "Use Node.js 22, npm, Python 3.13 and uv. From the source root, install exactly the locked dependencies.",
    sections: [
      {
        heading: "Run a local build",
        copy: "The first build writes static pages to out. The Python server serves them together with the API and an embedded worker.",
        command:
          "npm ci\nuv sync --frozen\nnpm run build\nuv run python -m engine serve",
      },
      {
        heading: "Check a change",
        copy: "The default Python suite uses local fixtures. Run browser tests against the isolated test server specified in the repository.",
        command: "npm run typecheck\nnpm run lint\nuv run python -m pytest -q",
      },
      {
        heading: "Send a focused contribution",
        copy: "Read CONTRIBUTING.md and SECURITY.md first. Include verification and screenshots for visual changes. Use only fictional data in public examples.",
      },
    ],
  },
  {
    group: "Support",
    id: "faq",
    title: "Frequently asked questions",
    intro: "A few practical questions before you start.",
    sections: [
      {
        heading: "Can I use it without an AI key?",
        copy: "Yes. Use a local template, or connect a compatible local Ollama model. The demo never calls a provider.",
      },
      {
        heading: "Can other people share my workspace?",
        copy: "This version has one owner per workspace. Use separate workspaces for independent clients and scoped keys for integrations. Assignment labels in Inbox are organizational labels.",
      },
      {
        heading: "Will Reachly run when I close the app?",
        copy: "The desktop worker stops when the app closes. Use a continuously running server to check schedules around the clock.",
      },
      {
        heading: "Will my contacts be published?",
        copy: "There is no public report link. You decide who receives your exports. Connected services process the data you ask them to use.",
      },
    ],
  },
  {
    group: "Support",
    id: "license",
    title: "License & provenance",
    intro:
      "New Reachly platform code is offered under the MIT license. Existing landing artwork, brands and dependency terms are separately tracked.",
    sections: [
      {
        heading: "Before redistribution",
        copy: "Read LICENSE and docs/research/license-provenance.md. The original landing repository describes MIT in its copy but did not include an explicit license file at the imported revision. Confirm the grant for that material and both paintings before public distribution.",
      },
      {
        heading: "Third-party components",
        copy: "The source package includes a reproducible inventory in docs/research/THIRD_PARTY_NOTICES.txt. Linked services retain their own usage policies.",
      },
    ],
  },
];
