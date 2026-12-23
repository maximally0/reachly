"use client";
import { useState, type FormEvent } from "react";
import {
  ArrowDown,
  ArrowUp,
  BookOpen,
  Copy,
  Download,
  KeyRound,
  LockKeyhole,
  Mail,
  Plus,
  RefreshCw,
  Save,
  ShieldCheck,
  Trash2,
  Unplug,
} from "lucide-react";
import {
  Badge,
  Btn,
  Empty,
  Field,
  LinkBtn,
  Modal,
  NextLink,
  PageHead,
  Submit,
  Tabs,
  day,
  fmt,
  formData,
  go,
  titleCase,
  useApp,
} from "./core";

const models: Record<string, string> = {
  openai: "gpt-5-mini",
  anthropic: "claude-sonnet-4-6",
  gemini: "gemini-3.5-flash-lite",
  groq: "openai/gpt-oss-20b",
  ollama: "llama3.2",
};
const labels: Record<string, string> = {
  template: "Local template",
  openai: "OpenAI",
  anthropic: "Anthropic",
  gemini: "Google Gemini",
  groq: "Groq",
  ollama: "Ollama",
  searxng: "SearXNG",
  brave: "Brave Search",
  reacher: "Reacher",
  hunter: "Hunter",
  anymail: "Anymail Finder",
  website: "Company website",
  sample: "Sample directory",
  wikidata: "Wikidata",
  workspace: "Saved prospects",
  urls: "Website URLs",
};
export function SettingsView() {
  const { data, id } = useApp();
  const demo = data.workspace.demo;
  const active = id || "workspace";
  return (
    <>
      <PageHead
        title="Settings"
        subtitle={
          demo
            ? "Explore settings safely. Credentials and external calls are disabled in this demo."
            : "Manage this installation’s workspace, sending limits and credentials."
        }
      >
        <LinkBtn icon={BookOpen} href="/docs/#integrations">
          Integration guides
        </LinkBtn>
      </PageHead>
      <Tabs
        label="Settings"
        active={active}
        select={(key) => go("settings/" + key)}
        options={[
          ["workspace", "Workspace"],
          ["providers", "Models & data"],
          ["mail", "Mailboxes"],
          ["suppression", "Suppression"],
          ["access", "API access"],
          ["data", "Data & privacy"],
        ]}
      />
      <div className="settings-form">
        {active === "providers" ? (
          <Providers />
        ) : active === "mail" ? (
          <Accounts />
        ) : active === "access" ? (
          <Access />
        ) : active === "data" ? (
          <Privacy />
        ) : active === "suppression" ? (
          <Suppression />
        ) : (
          <Preferences />
        )}
      </div>
    </>
  );
}
function Preferences() {
  const { data, act } = useApp(),
    s = data.workspace.settings;
  const save = async (e: FormEvent<HTMLFormElement>) => {
    const f = formData(e);
    await act(
      "settings",
      { ...s, ...f, daily_limit: Number(f.daily_limit) },
      "Workspace settings saved.",
      "PUT",
    );
  };
  return (
    <form className="stack spacious" onSubmit={save}>
      <section className="section-block stack">
        <h2>Workspace details</h2>
        <div className="form-grid">
          <Field label="Name">
            <input name="name" defaultValue={s.name} required maxLength={80} />
          </Field>
          <Field label="Workspace ID">
            <input value={data.workspace.slug} readOnly />
          </Field>
          <Field label="Ideal customer profile" className="span2">
            <textarea
              name="icp"
              defaultValue={s.icp}
              maxLength={2000}
              rows={3}
            />
          </Field>
          <Field
            label="What do you offer?"
            className="span2"
            hint="Your drafting model or template can use this text."
          >
            <textarea
              name="offer"
              defaultValue={s.offer}
              maxLength={1200}
              rows={3}
              placeholder="We help…"
            />
          </Field>
        </div>
      </section>
      <section className="section-block stack">
        <h2>Sending policy</h2>
        <p className="secondary">
          Messages include the sender, postal address and opt-out instructions.
          Changing your identity pauses active campaigns for review.
        </p>
        <div className="form-grid">
          <Field label="Sender or organization">
            <input
              name="sender"
              defaultValue={s.sender}
              maxLength={120}
              placeholder="Name and organization"
            />
          </Field>
          <Field label="Business postal address">
            <input name="address" defaultValue={s.address} maxLength={400} />
          </Field>
          <Field
            label="Workspace daily limit"
            hint="Includes tests and manual responses."
          >
            <input
              name="daily_limit"
              type="number"
              min={1}
              max={500}
              defaultValue={s.daily_limit}
              required
            />
          </Field>
          <Field label="Timezone">
            <input
              name="timezone"
              list="zones"
              defaultValue={s.timezone}
              required
            />
            <datalist id="zones">
              {["UTC", ...Intl.supportedValuesOf("timeZone")].map((z) => (
                <option value={z} key={z} />
              ))}
            </datalist>
          </Field>
        </div>
        <NextLink href="/docs/#campaigns">Review the launch checklist</NextLink>
      </section>
      <div className="actions end">
        <Submit icon={Save}>Save settings</Submit>
      </div>
    </form>
  );
}

function Providers() {
  const { data, act } = useApp();
  const { demo, settings: s } = data.workspace;
  const [edit, set] = useState(""),
    [remove, ask] = useState("");
  const has = (name: string) => data.providers.some((p) => p.provider === name);
  const search = [
    "wikidata",
    "workspace",
    "urls",
    ...["brave", "searxng"].filter(has),
  ];
  const [order, setOrder] = useState(s.waterfall);
  const move = (i: number, dir: number) => {
    const next = [...order];
    next.splice(i + dir, 0, ...next.splice(i, 1));
    setOrder(next);
  };
  const save = async (e: FormEvent<HTMLFormElement>) => {
    const f = formData(e);
    await act(
      "settings",
      { ...s, ...f, waterfall: order, threshold: Number(f.threshold) },
      "Provider preferences saved.",
      "PUT",
    );
  };
  return (
    <div className="stack spacious">
      {!demo && (
        <section className="section-block stack">
          <h2>Connect a provider</h2>
          <p className="secondary">
            Keys are encrypted at rest. Saving a key does not test connectivity
            or spend credits. Search and model connections become the default
            when saved.
          </p>
          <div className="connections">
            {[
              ...Object.keys(models),
              "searxng",
              "brave",
              "reacher",
              "hunter",
              "anymail",
            ].map((name) => (
              <div key={name} className="row spread">
                <div>
                  <b>{labels[name]}</b>
                  <small>
                    {models[name]
                      ? "Text model"
                      : name === "reacher"
                        ? "Mailbox check"
                        : ["hunter", "anymail"].includes(name)
                          ? "Enrichment"
                          : "Discovery"}
                  </small>
                </div>
                <div className="row gap-sm">
                  {has(name) && (
                    <Btn
                      icon={Unplug}
                      kind="icon"
                      aria-label={"Disconnect " + labels[name]}
                      onClick={() => ask(name)}
                    />
                  )}
                  <Btn
                    kind="small"
                    aria-label={
                      (has(name) ? "Replace " : "Connect ") + labels[name]
                    }
                    onClick={() => set(name)}
                  >
                    {has(name) ? "Replace" : "Connect"}
                  </Btn>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
      <form className="stack spacious" onSubmit={save}>
        <section className="section-block stack">
          <h2>Drafting & discovery</h2>
          <div className="form-grid">
            <Field label="Writing provider">
              <select name="model" defaultValue={s.model}>
                {["template", ...Object.keys(models).filter(has)].map((m) => (
                  <option key={m} value={m}>
                    {labels[m]}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Discovery source">
              <select name="search" defaultValue={s.search}>
                {(demo ? ["sample"] : search).map((m) => (
                  <option key={m} value={m}>
                    {labels[m]}
                  </option>
                ))}
              </select>
            </Field>
            <Field
              label="Default instructions or template"
              className="span2"
              hint="The local template expects placeholders such as {first}, {company}, {service} or {offer}. Otherwise it uses a built-in message."
            >
              <textarea
                rows={5}
                name="prompt"
                maxLength={2000}
                defaultValue={s.prompt}
              />
            </Field>
          </div>
        </section>
        <section className="section-block stack">
          <h2>Enrichment waterfall</h2>
          <p className="secondary">
            Try providers from top to bottom. Stop when a candidate meets the
            threshold. A match never replaces an existing address automatically.
          </p>
          {order.map((p, i) => (
            <div key={p} className="row spread r-note">
              <strong>
                {i + 1} · {labels[p]}
              </strong>
              <div className="actions">
                <Btn
                  icon={ArrowUp}
                  kind="icon"
                  aria-label={"Move " + p + " up"}
                  disabled={!i}
                  onClick={() => move(i, -1)}
                />
                <Btn
                  icon={ArrowDown}
                  kind="icon"
                  aria-label={"Move " + p + " down"}
                  disabled={i === order.length - 1}
                  onClick={() => move(i, 1)}
                />
                <Btn
                  icon={Trash2}
                  kind="icon"
                  aria-label={"Remove " + p}
                  disabled={order.length === 1}
                  onClick={() => setOrder(order.filter((k) => k !== p))}
                />
              </div>
            </div>
          ))}
          <div className="actions">
            {["website", "hunter", "anymail"]
              .filter((p) => !order.includes(p) && (p === "website" || has(p)))
              .map((p) => (
                <Btn
                  icon={Plus}
                  key={p}
                  onClick={() => setOrder([...order, p])}
                >
                  {labels[p]}
                </Btn>
              ))}
          </div>
          <Field label="Confidence threshold (%)">
            <input
              name="threshold"
              type="number"
              min={1}
              max={100}
              required
              defaultValue={s.threshold}
            />
          </Field>
        </section>
        <div className="actions end">
          <Submit icon={Save}>Save preferences</Submit>
        </div>
      </form>
      {edit && <ProviderForm name={edit} close={() => set("")} />}
      {remove && (
        <Modal
          title={"Disconnect " + labels[remove] + "?"}
          close={() => ask("")}
        >
          <p>Stored credentials will be removed. Existing records are kept.</p>
          <Btn
            kind="danger"
            onClick={async () => {
              if (
                await act(
                  "providers/" + remove,
                  {},
                  "Provider disconnected.",
                  "DELETE",
                )
              ) {
                setOrder(
                  order.filter((p) => p !== remove).length
                    ? order.filter((p) => p !== remove)
                    : ["website"],
                );
                ask("");
              }
            }}
          >
            Disconnect
          </Btn>
        </Modal>
      )}
    </div>
  );
}
function ProviderForm({ name, close }: { name: string; close: () => void }) {
  const { data, act } = useApp();
  const current = data.providers.find((p) => p.provider === name);
  const save = async (e: FormEvent<HTMLFormElement>) => {
    const f = formData(e);
    const obj = Object.fromEntries(
      Object.entries(f).filter(([, v]) => v !== ""),
    );
    if (
      await act(
        "providers/" + name,
        { ...obj, storage_rights: !!f.storage_rights },
        "Provider saved. Run a task to check it.",
        "PUT",
      )
    )
      close();
  };
  return (
    <Modal title={"Connect " + labels[name]} close={close}>
      <form className="stack" onSubmit={save}>
        {name === "ollama" ? (
          <p>
            Reachly connects to 127.0.0.1:11434 on the server. Install your
            chosen model there first.
          </p>
        ) : (
          name !== "searxng" && (
            <Field
              label={"API key" + (name === "reacher" ? " (optional)" : "")}
            >
              <input
                autoComplete="off"
                name="api_key"
                type="password"
                required={name !== "reacher"}
              />
            </Field>
          )
        )}
        {models[name] && (
          <>
            <Field label="Model ID">
              <input
                name="model"
                defaultValue={current?.model || models[name]}
                required
              />
            </Field>
            <div className="form-grid">
              <Field label="USD / million input tokens">
                <input
                  name="input_per_million"
                  type="number"
                  min={0}
                  step="any"
                  defaultValue={current?.input_per_million}
                />
              </Field>
              <Field label="USD / million output tokens">
                <input
                  name="output_per_million"
                  type="number"
                  min={0}
                  step="any"
                  defaultValue={current?.output_per_million}
                />
              </Field>
            </div>
            <small>
              Optional rates are for estimates only. Use your provider’s current
              prices.
            </small>
          </>
        )}
        {["reacher", "searxng"].includes(name) && (
          <Field label="Public HTTPS base URL">
            <input
              type="url"
              name="endpoint"
              defaultValue={current?.endpoint}
              required
            />
          </Field>
        )}
        {["hunter", "anymail"].includes(name) && (
          <Field label="USD per enrichment credit (optional)">
            <input
              type="number"
              name="credit_cost"
              step="any"
              min={0}
              defaultValue={current?.credit_cost}
            />
          </Field>
        )}
        {name === "brave" && (
          <label className="check-line">
            <input type="checkbox" name="storage_rights" required />
            My plan permits storing search results.
          </label>
        )}
        <Submit icon={LockKeyhole}>Save securely</Submit>
      </form>
    </Modal>
  );
}

function Accounts() {
  const { data, act } = useApp(),
    demo = data.workspace.demo;
  const [open, set] = useState(false),
    [remove, ask] = useState("");
  const [reviewed, review] = useState("");
  const selected = data.account.find((a) => a.id === reviewed);
  return (
    <section className="section-block stack">
      <div className="row spread">
        <h2>Sending accounts</h2>
        {!demo && (
          <Btn kind="primary" icon={Plus} onClick={() => set(true)}>
            Connect account
          </Btn>
        )}
      </div>
      {!data.account.length ? (
        <Empty icon={Mail} title="Connect your own mailbox">
          Use Google Workspace, Microsoft 365 or a TLS-enabled SMTP and IMAP
          server.
        </Empty>
      ) : (
        data.account.map((a) => (
          <div key={a.id} className="account-row stack">
            <div className="row spread wrap">
              <div>
                <strong>{a.email}</strong>
                <p className="secondary">
                  {titleCase(a.provider)} · {a.daily_limit}/day
                </p>
              </div>
              <Badge value={a.tested ? "connected" : "pending"} />
            </div>
            <div className="row spread wrap">
              <small>
                {a.imap
                  ? "Incoming mail · " + fmt(a.last_sync)
                  : "Outgoing only"}
              </small>
              {!demo && (
                <div className="actions">
                  <Btn
                    icon={RefreshCw}
                    kind="small"
                    onClick={() =>
                      act(
                        "accounts/" + a.id + "/test",
                        {},
                        "Check queued. See Activity for results.",
                      )
                    }
                  >
                    Test connection
                  </Btn>
                  <Btn kind="small" onClick={() => ask(a.id)}>
                    Disconnect
                  </Btn>
                </div>
              )}
            </div>
            {a.review_inbox && (
              <div className="error-note stack">
                <p>
                  Some messages could not be read. Follow-ups are blocked.
                  Inspect this mailbox in your mail client and record any
                  missing replies or opt-outs.
                </p>
                <div className="actions">
                  <Btn
                    onClick={() =>
                      act("accounts/" + a.id + "/sync", {}, "Sync queued.")
                    }
                  >
                    Sync again
                  </Btn>
                  <Btn onClick={() => review(a.id)}>Confirm manual review</Btn>
                </div>
              </div>
            )}
          </div>
        ))
      )}
      <p className="secondary">
        Reachly reads matching campaign replies. Account tests check
        authentication without sending email. Delivery tests require
        confirmation inside a campaign.
      </p>
      <NextLink href="/docs/#sending">Mailbox setup guide</NextLink>
      {open && <AccountForm close={() => set(false)} />}
      {selected && (
        <Modal title="Confirm inbox review" close={() => review("")}>
          <p>
            Before unblocking later follow-ups, inspect the original mailbox.
            Record missed replies, bounces and opt-outs, then sync the mailbox.
            Skipped sends are never replayed.
          </p>
          <form
            className="stack"
            onSubmit={async (e) => {
              if (
                await act(
                  "accounts/" + selected.id + "/acknowledge",
                  { ...formData(e), review_id: selected.review_id },
                  "Mailbox review recorded.",
                )
              )
                review("");
            }}
          >
            <Field label={"Type " + selected.email + " to confirm"}>
              <input name="confirm" type="email" required />
            </Field>
            <Submit>Confirm review</Submit>
          </form>
        </Modal>
      )}
      {remove && (
        <Modal title="Disconnect this account?" close={() => ask("")}>
          <p>
            Stop any active campaigns using it first. Past messages stay in this
            workspace.
          </p>
          <Btn
            kind="danger"
            onClick={async () => {
              if (
                await act(
                  "accounts/" + remove,
                  {},
                  "Mailbox disconnected.",
                  "DELETE",
                )
              )
                ask("");
            }}
          >
            Remove account
          </Btn>
        </Modal>
      )}
    </section>
  );
}
function AccountForm({ close }: { close: () => void }) {
  const { act, sessionDesktop } = useApp();
  const shell = sessionDesktop && "pywebview" in window;
  const [provider, set] = useState("smtp");
  const save = async (e: FormEvent<HTMLFormElement>) => {
    const f = formData(e);
    const result = await act<{ url?: string }>(
      "accounts",
      {
        ...f,
        daily_limit: Number(f.daily_limit),
        ...(f.smtp_port ? { smtp_port: Number(f.smtp_port) } : {}),
      },
      "Checking connection. See Activity for results.",
    );
    if (result?.url) window.location.assign(result.url);
    else if (result) close();
  };
  return (
    <Modal title="Connect a mailbox" close={close} wide>
      <form className="form-grid" onSubmit={save}>
        <Field label="Provider" className="span2">
          <select
            name="provider"
            value={provider}
            onChange={(e) => set(e.target.value)}
          >
            <option value="smtp">SMTP / IMAP</option>
            <option value="google">Google Workspace</option>
            <option value="microsoft">Microsoft 365</option>
          </select>
        </Field>
        <Field label="From name">
          <input required name="name" autoComplete="off" />
        </Field>
        <Field label="Email">
          <input required name="email" type="email" autoComplete="off" />
        </Field>
        {provider === "smtp" ? (
          <>
            <Field label="SMTP host">
              <input name="smtp_host" required placeholder="smtp.example.org" />
            </Field>
            <Field label="Port">
              <select name="smtp_port">
                <option value="587">587 · STARTTLS</option>
                <option value="465">465 · TLS</option>
              </select>
            </Field>
            <Field label="Username (defaults to email)">
              <input name="username" autoComplete="off" />
            </Field>
            <Field label="App password">
              <input
                name="password"
                type="password"
                required
                autoComplete="off"
              />
            </Field>
            <Field
              label="IMAP host (optional)"
              hint="TLS port 993. Required for local sending and automatic follow-ups."
            >
              <input name="imap_host" placeholder="imap.example.org" />
            </Field>
          </>
        ) : (
          <>
            <div className="span2 r-note wraptext">
              Register the callback URL{" "}
              <code>{window.location.origin}/api/oauth/callback</code>.{" "}
              {shell ? (
                <>
                  <p>
                    Use your system browser for OAuth. Sign in to this workspace
                    there, then choose Connect account. Keep the desktop app
                    open.
                  </p>
                  <a
                    href="/app/#settings/mail"
                    className="text-link"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    Open browser sign-in
                  </a>
                </>
              ) : (
                "You will continue to your provider for authorization."
              )}
            </div>
            <Field label="Client ID">
              <input name="client_id" required />
            </Field>
            <Field label="Client secret">
              <input
                name="client_secret"
                type="password"
                autoComplete="off"
                required={provider === "google"}
              />
            </Field>
            {provider === "microsoft" && (
              <Field label="Tenant">
                <input name="tenant" defaultValue="organizations" />
              </Field>
            )}
            <Field
              label={
                shell
                  ? "Existing refresh token"
                  : "Existing refresh token (optional)"
              }
              hint={
                shell
                  ? "Alternatively, connect here using a token you already obtained."
                  : "Leave blank for browser authorization."
              }
            >
              <input
                name="refresh_token"
                type="password"
                required={shell}
                autoComplete="off"
              />
            </Field>
          </>
        )}
        <Field label="Daily limit">
          <input
            name="daily_limit"
            type="number"
            min={1}
            max={500}
            defaultValue={10}
            required
          />
        </Field>
        <small className="span2">
          Connecting an existing address replaces its saved credentials. Verify
          provider policies before sending.
        </small>
        <div className="actions end span2">
          <Submit>Connect and test</Submit>
        </div>
      </form>
    </Modal>
  );
}
function Suppression() {
  const { data, act } = useApp();
  const add = async (e: FormEvent<HTMLFormElement>) => {
    const form = e.currentTarget;
    const f = formData(e);
    if (await act("suppressions", f, "Address blocked.")) form.reset();
  };
  return (
    <section className="section-block stack">
      <h2>Suppression list</h2>
      <p>
        Opt-outs and bounces are added automatically. Suppressed addresses
        cannot receive campaign messages or manual replies.
      </p>
      <form className="form-grid" onSubmit={add}>
        <Field label="Address">
          <input name="email" type="email" required />
        </Field>
        <Field label="Reason">
          <input name="reason" required placeholder="Requested by recipient" />
        </Field>
        <div>
          <Submit icon={ShieldCheck}>Suppress address</Submit>
        </div>
      </form>
      {data.suppression.length === 0 ? (
        <p className="quiet">No addresses suppressed yet.</p>
      ) : (
        data.suppression.map((s) => (
          <div className="row spread wrap" key={s.id}>
            <b>{s.email}</b>
            <span>{s.reason}</span>
            <small>{fmt(s.created)}</small>
          </div>
        ))
      )}
    </section>
  );
}
function Access() {
  const { data, act, notify } = useApp();
  const [token, set] = useState(""),
    [remove, ask] = useState("");
  return (
    <section className="section-block stack">
      <h2>Scoped API keys</h2>
      <p>
        Read keys expose prospect records, drafts and campaign summaries.
        Prepare keys can also add leads, run research and use configured
        provider credits. Neither can approve or send mail.
      </p>
      <form
        className="form-grid"
        onSubmit={async (e) => {
          const f = formData(e);
          const r = await act<{ token: string }>("keys", f);
          if (r) set(r.token);
        }}
      >
        <Field label="Key name">
          <input
            name="label"
            placeholder="Local MCP client"
            maxLength={60}
            required
          />
        </Field>
        <Field label="Scope">
          <select name="scope">
            <option value="read">Read</option>
            <option value="prepare">Read & prepare</option>
          </select>
        </Field>
        <div>
          <Submit icon={KeyRound}>Generate key</Submit>
        </div>
      </form>
      {token && (
        <Modal title="Save this key now" close={() => set("")}>
          <p>
            This is the only time the full key is shown. Never paste it into
            chat.
          </p>
          <code>{token}</code>
          <Btn
            icon={Copy}
            onClick={() =>
              navigator.clipboard
                .writeText(token)
                .then(() => notify("Key copied."))
                .catch(() => notify("Select and copy the key manually.", true))
            }
          >
            Copy key
          </Btn>
          <Btn onClick={() => set("")}>Done</Btn>
        </Modal>
      )}
      {data.keys.map((k) => (
        <div className="row spread wrap" key={k.id}>
          <b>{k.label}</b>
          <span>
            {k.scope} · expires {day(k.expires)}
          </span>
          <Btn kind="small" onClick={() => ask(k.id)}>
            Revoke
          </Btn>
        </div>
      ))}
      <NextLink href="/docs/#mcp">Configure an MCP client</NextLink>
      {remove && (
        <Modal title="Revoke this key?" close={() => ask("")}>
          <p>Connected clients will lose access immediately.</p>
          <Btn
            kind="danger"
            onClick={async () => {
              if (await act("keys/" + remove, {}, "Key revoked.", "DELETE"))
                ask("");
            }}
          >
            Revoke key
          </Btn>
        </Modal>
      )}
    </section>
  );
}
function Privacy() {
  const { data, act, logout } = useApp();
  const [open, set] = useState(false);
  return (
    <div className="stack spacious">
      <section className="section-block stack">
        <h2>Export your data</h2>
        <p>
          Download a private copy of your records, drafts and activity. API keys
          and provider credentials are excluded. Keep this file somewhere safe.
        </p>
        <div className="actions">
          <LinkBtn href="/api/export" icon={Download} download>
            Workspace JSON
          </LinkBtn>
          <LinkBtn href="/api/export/leads.csv" icon={Download} download>
            Prospects CSV
          </LinkBtn>
        </div>
        <NextLink href="/docs/#self-hosting">Backups and recovery</NextLink>
      </section>
      {!data.workspace.demo && <PasswordSettings />}
      <section className="section-block stack">
        <h2>{data.workspace.demo ? "Leave demo" : "Delete workspace"}</h2>
        {data.workspace.demo ? (
          <>
            <p>
              Signing out deletes this sample workspace. Start fresh without
              copying fictional contacts.
            </p>
            <Btn onClick={() => logout(true)}>Create private workspace</Btn>
          </>
        ) : (
          <>
            <p>
              Removes all workspace data, credentials and pending jobs from this
              installation. Copies in backups or provider mailboxes remain.
            </p>
            <Btn kind="danger" icon={Trash2} onClick={() => set(true)}>
              Delete workspace
            </Btn>
          </>
        )}
      </section>
      {open && (
        <Modal title="Permanently delete workspace?" close={() => set(false)}>
          <form className="stack" onSubmit={(e) => act("delete", formData(e))}>
            <Field label={"Type " + data.workspace.slug + " to confirm"}>
              <input name="confirm" required pattern={data.workspace.slug} />
            </Field>
            <Field label="Passphrase">
              <input
                type="password"
                name="password"
                required
                autoComplete="current-password"
              />
            </Field>
            <Submit icon={Trash2} kind="danger">
              Delete permanently
            </Submit>
          </form>
        </Modal>
      )}
    </div>
  );
}
function PasswordSettings() {
  const { act, notify } = useApp();
  const [open, show] = useState(false);
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    const f = formData(e);
    if (f.new !== f.confirm) {
      notify("The new passphrases do not match.", true);
      return;
    }
    if (
      await act(
        "passphrase",
        { current: f.current, new: f.new, revoke_keys: !!f.revoke_keys },
        "Passphrase changed. Other sessions have ended.",
      )
    )
      show(false);
  };
  return (
    <section className="section-block stack">
      <h2>Sign-in security</h2>
      <p>
        Changing your passphrase closes your other sessions and cancels pending
        mailbox sign-ins.
      </p>
      <div>
        <Btn icon={LockKeyhole} onClick={() => show(true)}>
          Change passphrase
        </Btn>
      </div>
      {open && (
        <Modal title="Change passphrase" close={() => show(false)}>
          <form className="stack" onSubmit={submit}>
            <Field label="Current passphrase">
              <input
                type="password"
                autoComplete="current-password"
                name="current"
                required
                maxLength={256}
              />
            </Field>
            <Field
              label="New passphrase"
              hint="Use a different passphrase of at least 12 characters."
            >
              <input
                type="password"
                autoComplete="new-password"
                name="new"
                required
                minLength={12}
                maxLength={256}
              />
            </Field>
            <Field label="Repeat new passphrase">
              <input
                type="password"
                autoComplete="new-password"
                name="confirm"
                required
                minLength={12}
                maxLength={256}
              />
            </Field>
            <label className="check-line">
              <input type="checkbox" name="revoke_keys" />
              Also revoke every API key for this workspace
            </label>
            <Submit>Save new passphrase</Submit>
          </form>
        </Modal>
      )}
    </section>
  );
}
