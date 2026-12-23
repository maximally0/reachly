"use client";
import { useState } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  CalendarClock,
  Check,
  ChevronRight,
  CircleDashed,
  Compass,
  Download,
  MessageCircle,
  Plus,
  Printer,
  RefreshCw,
  Send,
  ShieldCheck,
  UsersRound,
  Zap,
} from "lucide-react";
import {
  Badge,
  Btn,
  Company,
  Empty,
  LinkBtn,
  Mark,
  NextLink,
  PageHead,
  Plane,
  Tabs,
  day,
  fmt,
  money,
  names,
  sortedLeads,
  titleCase,
  useApp,
} from "./core";
import type { State } from "./types";

function totals(data: State) {
  const mail = data.message.filter((m) => m.classification !== "test");
  const sent = mail.filter((m) => m.status === "sent" && m.direction === "out");
  return {
    sent,
    suppressed: data.suppression.length,
    replies: mail.filter((m) => m.classification === "reply"),
    bounces: mail.filter((m) => m.classification === "bounce"),
    verified: data.lead.filter((l) => l.verification === "confirmed").length,
    researched: data.lead.filter((l) => l.researched).length,
    contacted: new Set(sent.map((m) => m.lead_id)).size,
  };
}
function Stats({ data }: { data: State }) {
  const t = totals(data);
  const stats = [
    {
      label: "Prospects",
      value: data.lead.length,
      icon: UsersRound,
      href: "#prospects",
      tone: "blue",
    },
    {
      label: "Verified",
      value: t.verified,
      icon: ShieldCheck,
      href: "#enrichment",
      tone: "green",
    },
    {
      label: "Emails sent",
      value: t.sent.length,
      icon: Send,
      href: "#campaigns",
      tone: "indigo",
    },
    {
      label: "Replies",
      value: t.replies.length,
      icon: MessageCircle,
      href: "#inbox",
      tone: "orange",
    },
  ];
  return (
    <div className="stat-row">
      {stats.map((s) => (
        <a key={s.label} href={s.href}>
          <span className={"stat-glyph " + s.tone}>
            <s.icon size={20} strokeWidth={1.9} />
          </span>
          <div>
            <span>{s.label}</span>
            <strong>{s.value.toLocaleString()}</strong>
          </div>
          <ArrowUpRight size={15} aria-hidden />
        </a>
      ))}
    </div>
  );
}
function GettingStarted() {
  const { data } = useApp();
  const s = data.workspace.settings;
  const steps = [
    [!!s.icp, "Describe your ideal customer", "#discover"],
    [!!data.lead.length, "Discover or import a prospect", "#discover"],
    [
      !!data.lead.find((l) => l.researched),
      "Read the source material",
      "#prospects",
    ],
    [!!data.verification.length, "Check a contact", "#enrichment"],
    [
      !!data.draft.find((d) => d.approved),
      "Write and approve a draft",
      "#drafts",
    ],
    [
      !!data.account.find((a) => a.tested),
      "Connect a sending account",
      "#settings/mail",
    ],
    [!!(s.sender && s.address), "Check your sender identity", "#settings"],
    [!!data.campaign.length, "Review your first campaign", "#campaigns/new"],
  ] as const;
  return (
    <section className="section-block">
      <div className="row spread">
        <h2>Get started</h2>
        <span className="secondary">
          {steps.filter(([ok]) => ok).length} of {steps.length}
        </span>
      </div>
      <div className="guide-list">
        {steps.map(([ok, label, href]) => (
          <a key={label} href={href}>
            {ok ? (
              <Check className="ok" aria-label="Complete" size={18} />
            ) : (
              <CircleDashed size={17} aria-label="To do" />
            )}
            {label}
            <ChevronRight size={15} />
          </a>
        ))}
      </div>
      <NextLink href="#settings/providers">
        Optional · Connect an AI model
      </NextLink>
    </section>
  );
}
export function Overview() {
  const { data } = useApp();
  const { settings, demo } = data.workspace;
  const review = data.draft.filter((d) => !d.thread_id && !d.approved).length;
  const open = data.thread.filter((t) => t.status === "Open").length;
  const rows = sortedLeads(data.lead).slice(0, 6);
  const [hour] = useState(() => new Date().getHours());
  const hello =
    hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  return (
    <>
      <div className="sky-banner">
        <div>
          <div className="sky-date">
            <CalendarClock size={15} />
            {new Intl.DateTimeFormat(undefined, {
              weekday: "long",
              month: "long",
              day: "numeric",
            }).format(new Date())}
          </div>
          <h1>
            {data.lead.length ? hello : "Welcome"}, {settings.name}.
          </h1>
          <p>
            {review || open ? (
              <>
                {review} {review === 1 ? "draft" : "drafts"} to review · {open}{" "}
                open {open === 1 ? "conversation" : "conversations"}
              </>
            ) : (
              "Start with a description of your ideal customer."
            )}
          </p>
          <div className="actions">
            <LinkBtn href="#discover" kind="light" icon={Compass}>
              Discover prospects
            </LinkBtn>
            <LinkBtn
              href={review ? "#drafts" : "#campaigns/new"}
              kind="sky-btn"
            >
              {review ? "Review drafts" : "New campaign"}
              <ArrowRight size={15} />
            </LinkBtn>
          </div>
        </div>
        <Plane />
      </div>
      <Stats data={data} />
      <div className="overview-grid">
        <section className="section-block">
          <div className="row spread">
            <h2>Prospect pipeline</h2>
            <NextLink href="#prospects">View all</NextLink>
          </div>
          {rows.length ? (
            <div className="table-scroll">
              <table className="preview-table">
                <thead>
                  <tr>
                    <th>Company</th>
                    <th>Verification</th>
                    <th>Stage</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((l) => (
                    <tr key={l.id}>
                      <td>
                        <Company lead={l} />
                      </td>
                      <td>
                        <Badge value={l.verification} />
                      </td>
                      <td>{l.stage}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <Empty
              icon={UsersRound}
              title="Your first list starts here"
              action={
                <LinkBtn icon={Plus} href="#prospects/import">
                  Import CSV
                </LinkBtn>
              }
            >
              Search for companies or bring a list you already have permission
              to use.
            </Empty>
          )}
          <div className="row spread bottom-note">
            <span>
              {demo
                ? "Sample companies · delivery simulated"
                : data.lead.length + " companies in this workspace"}
            </span>
            <NextLink href="#enrichment">Check contacts</NextLink>
          </div>
        </section>
        {demo || data.campaign.length ? (
          <div className="stack spacious">
            <section className="section-block">
              <div className="row spread">
                <h2>Latest replies</h2>
                <NextLink href="#inbox">Inbox</NextLink>
              </div>
              {!data.thread.length && (
                <p className="quiet">Incoming replies will appear here.</p>
              )}
              {data.message
                .filter((m) => m.classification === "reply")
                .sort((a, b) => b.date - a.date)
                .slice(0, 3)
                .map((m) => {
                  const lead = names(data.lead, m.lead_id);
                  return (
                    <a
                      className="feed-row"
                      key={m.id}
                      href={"#inbox/" + m.thread_id}
                    >
                      <Mark name={lead?.contact || lead?.name || m.email} />
                      <div>
                        <div className="row spread">
                          <strong>{lead?.contact || lead?.name}</strong>
                          <small>
                            {new Date(m.date * 1000).toLocaleTimeString(
                              undefined,
                              { hour: "numeric", minute: "2-digit" },
                            )}
                          </small>
                        </div>
                        <p>{m.body}</p>
                      </div>
                    </a>
                  );
                })}
            </section>
            <section className="section-block">
              <div className="row spread">
                <h2>Buying signals</h2>
                <NextLink href="#signals">View all</NextLink>
              </div>
              {data.signal.length ? (
                data.signal.slice(0, 3).map((sig) => (
                  <a
                    className="feed-row"
                    key={sig.id}
                    href={"#prospects/" + sig.lead_id}
                  >
                    <span className="stat-glyph orange">
                      <Zap size={16} />
                    </span>
                    <div>
                      <strong>{names(data.lead, sig.lead_id)?.name}</strong>
                      <p>{sig.title}</p>
                    </div>
                  </a>
                ))
              ) : (
                <p className="quiet">
                  Watch company news and hiring pages for changes.
                </p>
              )}
            </section>
          </div>
        ) : (
          <GettingStarted />
        )}
      </div>
    </>
  );
}

export function ActivityView() {
  const { data, refresh, notify } = useApp();
  const [tab, setTab] = useState("jobs");
  return (
    <>
      <PageHead
        title="Activity"
        subtitle="Follow background tasks and sensitive changes."
      >
        <Btn
          icon={RefreshCw}
          onClick={() =>
            refresh()
              .then(() => notify("Up to date."))
              .catch(() => notify("Could not refresh.", true))
          }
        >
          Refresh
        </Btn>
      </PageHead>
      <Tabs
        active={tab}
        select={setTab}
        options={[
          ["jobs", "Background jobs"],
          ["audit", "Audit log"],
        ]}
      />
      {tab === "jobs" ? (
        !data.jobs.length ? (
          <Empty icon={CalendarClock} title="The queue is clear">
            Search, research or verify a company to see jobs here.
          </Empty>
        ) : (
          <div className="table-scroll">
            <table>
              <caption>Last 70 jobs</caption>
              <thead>
                <tr>
                  <th>Task</th>
                  <th>Status</th>
                  <th>Attempts</th>
                  <th>Scheduled</th>
                  <th>Outcome</th>
                </tr>
              </thead>
              <tbody>
                {data.jobs.map((j) => (
                  <tr key={j.id}>
                    <td>
                      <strong>{titleCase(j.action)}</strong>
                    </td>
                    <td>
                      <Badge value={j.status} />
                    </td>
                    <td>{j.attempts}</td>
                    <td>{fmt(j.due)}</td>
                    <td className="wraptext">
                      {j.error ||
                        (j.result.draft_id ? (
                          <NextLink href={"#drafts/" + j.result.draft_id}>
                            Open draft
                          </NextLink>
                        ) : j.result.search_id ? (
                          <NextLink href={"#discover/" + j.result.search_id}>
                            View results
                          </NextLink>
                        ) : j.status === "done" ? (
                          "Completed"
                        ) : (
                          j.progress + "%"
                        ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      ) : (
        <div className="timeline">
          {[...data.audit]
            .sort((a, b) => b.at - a.at)
            .map((row) => (
              <div key={row.id}>
                <span className="timeline-dot" />
                <div>
                  <strong>{row.action}</strong>{" "}
                  <span className="secondary">· {row.actor}</span>
                  <p>{row.detail}</p>
                </div>
                <small>{fmt(row.created)}</small>
              </div>
            ))}
        </div>
      )}
    </>
  );
}

export function Analytics() {
  const { data } = useApp();
  const t = totals(data);
  const cost = data.usage.reduce((s, u) => s + (u.cost_usd || 0), 0);
  const unpriced = data.usage.filter((u) => u.cost_usd == null).length;
  const providers = Array.from(new Set(data.usage.map((u) => u.provider)));
  const stages = [
    ["Saved", data.lead.length],
    ["Researched", t.researched],
    ["Confirmed", t.verified],
    ["Contacted", t.contacted],
    ["Replied", new Set(t.replies.map((m) => m.lead_id)).size],
    [
      "Meeting or won",
      data.lead.filter((l) => ["Meeting", "Won"].includes(l.stage)).length,
    ],
  ] as const;
  return (
    <>
      <PageHead
        title="Analytics"
        subtitle={
          data.workspace.settings.name +
          " · All time · " +
          (data.workspace.demo ? "Demo data" : "Workspace records")
        }
      >
        <LinkBtn href="/api/export/messages.csv" icon={Download} download>
          Messages CSV
        </LinkBtn>
        <Btn icon={Printer} kind="primary" onClick={() => window.print()}>
          Print / PDF
        </Btn>
      </PageHead>
      <Stats data={data} />
      <div className="analytics-grid">
        <section className="section-block">
          <h2>Pipeline coverage</h2>
          {stages.map(([label, value]) => (
            <div className="meter-row" key={label}>
              <span>{label}</span>
              <meter
                max={Math.max(1, data.lead.length)}
                value={value}
                aria-label={label}
              />
              <b>{value}</b>
            </div>
          ))}
        </section>
        <section className="section-block">
          <h2>Contact checks</h2>
          {["confirmed", "risky", "invalid", "unknown", "unchecked"].map(
            (status) => (
              <div className="meter-row" key={status}>
                <Badge value={status} />
                <meter
                  max={Math.max(1, data.lead.length)}
                  value={
                    data.lead.filter((l) => l.verification === status).length
                  }
                  aria-label={status}
                />
                <b>
                  {data.lead.filter((l) => l.verification === status).length}
                </b>
              </div>
            ),
          )}
          <p className="secondary">
            {t.suppressed} suppressed addresses · {t.bounces.length} recorded
            bounces
          </p>
        </section>
      </div>
      <section className="section-block">
        <div className="row spread">
          <h2>Campaign performance</h2>
          <NextLink href="#campaigns">All campaigns</NextLink>
        </div>
        {!data.campaign.length ? (
          <p className="quiet">
            Campaign activity will appear after you create a sequence.
          </p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Campaign</th>
                  <th>Created</th>
                  <th>Recipients</th>
                  <th>Sent</th>
                  <th>Replies</th>
                  <th>Bounces</th>
                </tr>
              </thead>
              <tbody>
                {data.campaign.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <a className="text-link" href={"#campaigns/" + c.id}>
                        {c.name}
                      </a>
                    </td>
                    <td>{day(c.created)}</td>
                    <td>{c.draft_ids.length}</td>
                    {[t.sent, t.replies, t.bounces].map((rows, i) => (
                      <td key={i}>
                        {rows.filter((m) => m.campaign_id === c.id).length}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section className="section-block">
        <div className="row spread">
          <h2>Provider usage</h2>
          <NextLink href="/api/export/usage.csv">Export usage</NextLink>
        </div>
        <p className="quiet">
          {money(cost)} estimated for priced operations · {unpriced} unpriced.
          Excludes hosting and mailbox fees.
        </p>
        {providers.length > 0 && (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Provider</th>
                  <th>Operations</th>
                  <th>Input tokens</th>
                  <th>Output tokens</th>
                  <th>Credits</th>
                  <th>Estimate</th>
                </tr>
              </thead>
              <tbody>
                {providers.map((name) => {
                  const rows = data.usage.filter((u) => u.provider === name);
                  return (
                    <tr key={name}>
                      <td>
                        {name}
                        {rows.some((u) => u.estimated) ? " (estimated)" : ""}
                      </td>
                      <td>{rows.length}</td>
                      {(
                        ["input_tokens", "output_tokens", "credits"] as const
                      ).map((k) => (
                        <td key={k}>
                          {rows.some((u) => u[k] != null)
                            ? rows.reduce((s, u) => s + (u[k] || 0), 0)
                            : "—"}
                        </td>
                      ))}
                      <td>
                        {rows.some((u) => u.cost_usd == null)
                          ? "Unpriced"
                          : money(
                              rows.reduce((s, u) => s + (u.cost_usd || 0), 0),
                            )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
