"use client";
import { zones, count } from "@/lib/i18n";
import { ReportButton } from "./reports";
import { useEffect, useState, type FormEvent } from "react";
import {
  ArrowLeft,
  CalendarClock,
  Check,
  ChevronRight,
  CirclePause,
  CirclePlay,
  Copy,
  FilePenLine,
  Inbox,
  MailCheck,
  Plus,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  Square,
  Trash2,
} from "lucide-react";
import {
  Badge,
  Btn,
  Company,
  Empty,
  Field,
  LinkBtn,
  Mark,
  Modal,
  NextLink,
  PageHead,
  StatusLine,
  Submit,
  Tabs,
  fmt,
  formData,
  go,
  names,
  request,
  sortedLeads,
  titleCase,
  useApp,
} from "./core";
import type { Campaign, Draft, Review, Message } from "./types";

export function Drafts() {
  const { data, id } = useApp();
  const [tab, set] = useState("all");
  const all = data.draft
    .filter((d) => !d.thread_id)
    .sort(
      (a, b) =>
        Number(a.approved) - Number(b.approved) || b.created - a.created,
    );
  const rows = all.filter(
    (r) => tab === "all" || (tab === "approved") === r.approved,
  );
  const current = rows.find((d) => d.id === id) || rows[0];
  return (
    <>
      <PageHead
        title="Drafts"
        subtitle="Write from company evidence. Review each message before enrollment."
      >
        <LinkBtn icon={Plus} kind="primary" href="#drafts/new">
          New draft
        </LinkBtn>
      </PageHead>
      {!all.length ? (
        <Empty
          title="Start with one company"
          icon={FilePenLine}
          action={
            <LinkBtn href={data.lead.length ? "#drafts/new" : "#discover"}>
              {data.lead.length ? "Create draft" : "Find companies"}
            </LinkBtn>
          }
        >
          Choose a prospect to create a draft with a local template or a
          connected model.
        </Empty>
      ) : (
        <div className="split-pane">
          <aside>
            <Tabs
              active={tab}
              select={set}
              options={[
                ["all", "All"],
                ["pending", "Review"],
                ["approved", "Approved"],
              ]}
            />
            <div className="split-list">
              {rows.map((d) => {
                const lead = names(data.lead, d.lead_id);
                return (
                  <a
                    key={d.id}
                    href={"#drafts/" + d.id}
                    aria-current={current?.id === d.id ? "page" : undefined}
                  >
                    <span className="row">
                      <Mark name={lead?.name || "?"} />
                      <strong>{lead?.name}</strong>
                    </span>
                    <p>{d.subject}</p>
                    <div className="row spread">
                      <small>{titleCase(d.provider)}</small>
                      <Badge value={d.approved ? "approved" : "review"} />
                    </div>
                  </a>
                );
              })}
            </div>
            {!rows.length && <p className="quiet">No matching drafts.</p>}
          </aside>
          {current && (
            <Composer
              draft={current}
              key={current.id + "-" + current.revision}
            />
          )}
        </div>
      )}
      {id === "new" && <CreateDraft />}
    </>
  );
}
function CreateDraft() {
  const { data, run, busy } = useApp(),
    s = data.workspace.settings;
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    const f = formData(e);
    const res = await run("draft", [f.lead], { prompt: f.prompt });
    if (res?.[0]) go("drafts/" + res[0].result.draft_id);
  };
  return (
    <Modal title="Create a draft" close={() => go("drafts")}>
      {!data.lead.length ? (
        <LinkBtn href="#discover">Find your first company</LinkBtn>
      ) : (
        <form onSubmit={submit} className="stack">
          <Field label="Prospect">
            <select required name="lead">
              {sortedLeads(data.lead).map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name} · {l.contact || "Team"}
                </option>
              ))}
            </select>
          </Field>
          <Field
            label={s.model === "template" ? "Local template" : "Instructions"}
            hint={
              s.model === "template"
                ? "Leave blank for the built-in introduction or use {first}, {company}, {service} and {offer}."
                : "The configured model receives selected prospect facts and your offer. Check all claims."
            }
          >
            <textarea
              name="prompt"
              maxLength={2000}
              rows={5}
              defaultValue={
                s.model === "template" && !s.prompt.includes("{")
                  ? ""
                  : s.prompt
              }
            />
          </Field>
          <div className="row spread wrap">
            <NextLink href="#settings/providers">{titleCase(s.model)}</NextLink>
            <Submit disabled={busy}>Generate draft</Submit>
          </div>
        </form>
      )}
    </Modal>
  );
}
function Composer({ draft: d }: { draft: Draft }) {
  const { data, act, run, busy } = useApp();
  const lead = names(data.lead, d.lead_id)!;
  const [subject, setSubject] = useState(d.subject),
    [body, setBody] = useState(d.body);
  const history = data.revision.filter((r) => r.draft_id === d.id);
  const other = data.draft.filter(
    (r) => !r.thread_id && r.id !== d.id && r.lead_id === d.lead_id,
  );
  const dirty = subject !== d.subject || body !== d.body;
  const save = async (e: FormEvent<HTMLFormElement>) => {
    const f = formData(e);
    const approve =
      (e.nativeEvent as SubmitEvent).submitter?.getAttribute("value") ===
      "approve";
    await act(
      "drafts/" + d.id,
      { ...f, approve, revision: d.revision },
      approve
        ? "Draft approved. Nothing has been sent."
        : "Changes saved for review.",
      "PUT",
    );
  };
  return (
    <section className="composer stack">
      <div className="row spread wrap">
        <Company lead={lead} />
        <Badge value={d.approved && !dirty ? "approved" : "review"} />
      </div>
      <form className="letter" onSubmit={save}>
        <div className="letter-field">
          <span>To</span>
          <span>
            {lead.email || (
              <NextLink href={"#prospects/" + lead.id}>
                Add a contact address
              </NextLink>
            )}
          </span>
        </div>
        <label className="letter-field">
          <span>Subject</span>
          <input
            name="subject"
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            maxLength={240}
            required
          />
        </label>
        <textarea
          aria-label="Message body"
          dir="auto"
          name="body"
          required
          maxLength={10000}
          rows={10}
          value={body}
          onChange={(e) => setBody(e.target.value)}
        />
        <div className="letter-footer row spread wrap">
          <small>
            {body.trim().split(/\s+/).filter(Boolean).length} words · v
            {d.revision}
          </small>
          <div className="actions">
            <Btn type="submit" disabled={busy || !dirty}>
              Save changes
            </Btn>
            {d.approved && !dirty ? (
              <LinkBtn
                kind="primary"
                href={"#campaigns/new/" + d.id}
                icon={Plus}
              >
                Use in campaign
              </LinkBtn>
            ) : (
              <Btn
                kind="primary"
                icon={Check}
                type="submit"
                value="approve"
                disabled={busy || !lead.email}
              >
                Approve draft
              </Btn>
            )}
          </div>
        </div>
      </form>
      {!lead.email && (
        <p className="r-note">
          A recipient address is required for approval.{" "}
          <NextLink href={"#prospects/" + lead.id}>Review contact</NextLink>
        </p>
      )}
      <div className="draft-notes">
        <div className="row spread wrap">
          <h3 className="inline">
            <Sparkles size={16} /> {d.model || titleCase(d.provider)}
          </h3>
          <Btn
            kind="small"
            disabled={busy || dirty}
            onClick={async () => {
              const jobs = await run("draft", [lead.id]);
              if (jobs?.[0]) go("drafts/" + jobs[0].result.draft_id);
            }}
            icon={Copy}
          >
            Create another version
          </Btn>
        </div>
        <p className="quiet">{d.reason}</p>
        {d.context && (
          <details>
            <summary>Research context & prompt</summary>
            <p>{d.context.description}</p>
            <p>{d.context.services.join(" · ")}</p>
            <p>{d.prompt}</p>
          </details>
        )}
        <NextLink href={"#prospects/" + lead.id}>
          Inspect company sources
        </NextLink>
      </div>
      {(other.length > 0 || history.length > 0) && (
        <details className="compare">
          <summary>Compare versions ({history.length + other.length})</summary>
          {other.map((r) => (
            <article key={r.id}>
              <NextLink href={"#drafts/" + r.id}>{r.subject}</NextLink>
              <p dir="auto">{r.body}</p>
            </article>
          ))}
          {history.map((r) => (
            <article key={r.id}>
              <b>
                v{r.revision} · {r.subject}
              </b>
              <p dir="auto">{r.body}</p>
            </article>
          ))}
        </details>
      )}
    </section>
  );
}
export function Campaigns() {
  const { data, id, sub } = useApp();
  const [status, setStatus] = useState("all");
  const [search, setSearch] = useState("");
  const shown = data.campaign.filter(
    (c) =>
      (status === "all" || c.status === status) &&
      c.name.toLowerCase().includes(search.trim().toLowerCase()),
  );
  if (id === "new") return <NewCampaign />;
  const item = data.campaign.find((c) => c.id === id);
  if (item)
    return sub === "edit" && item.status === "draft" ? (
      <NewCampaign editing={item} />
    ) : (
      <CampaignPage campaign={item} />
    );
  return (
    <>
      <PageHead
        title="Campaigns"
        subtitle="Schedule a sequence from approved messages."
      >
        <LinkBtn href="#campaigns/new" icon={Plus} kind="primary">
          New campaign
        </LinkBtn>
      </PageHead>
      {data.campaign.length ? (
        <>
          <CampaignActivity />
          <div className="row spread wrap campaign-filters">
            <h2>
              All campaigns <small>({shown.length})</small>
            </h2>
            <div className="actions">
              <input
                value={search}
                type="search"
                placeholder="Search campaigns"
                aria-label="Search campaigns"
                onChange={(e) => setSearch(e.target.value)}
              />
              <select
                aria-label="Campaign status"
                value={status}
                onChange={(e) => setStatus(e.target.value)}
              >
                {[
                  "all",
                  "draft",
                  "running",
                  "paused",
                  "stopped",
                  "completed",
                ].map((f) => (
                  <option key={f} value={f}>
                    {f === "all" ? "All statuses" : titleCase(f)}
                  </option>
                ))}
              </select>
            </div>
          </div>
          {shown.length ? (
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Campaign</th>
                    <th>Status</th>
                    <th>Recipients</th>
                    <th>Sent</th>
                    <th>Replies</th>
                    <th>Bounces</th>
                    <th>Start date</th>
                  </tr>
                </thead>
                <tbody>
                  {shown.map((c) => {
                    const messages = data.message.filter(
                      (m) =>
                        m.campaign_id === c.id && m.classification !== "test",
                    );
                    return (
                      <tr key={c.id}>
                        <td>
                          <a className="text-link" href={"#campaigns/" + c.id}>
                            {c.name}
                          </a>
                          <small>
                            {data.account.find((a) => a.id === c.account_id)
                              ?.email || "Disconnected"}
                          </small>
                        </td>
                        <td>
                          <Badge value={c.status} />
                        </td>
                        <td>{c.draft_ids.length}</td>
                        <td>
                          {messages.filter((m) => m.status === "sent").length}
                        </td>
                        <td>
                          {
                            messages.filter((m) => m.classification === "reply")
                              .length
                          }
                        </td>
                        <td>
                          {
                            messages.filter(
                              (m) => m.classification === "bounce",
                            ).length
                          }
                        </td>
                        <td>
                          {fmt(c.start, c.timezone)}
                          <small>{c.timezone}</small>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="quiet">No campaigns match these filters.</p>
          )}
        </>
      ) : (
        <Empty
          icon={Send}
          title="Ready when you are"
          action={<LinkBtn href="#drafts">Review drafts</LinkBtn>}
        >
          Choose your prospects, connect a mailbox and check the sender details
          before scheduling.
        </Empty>
      )}
    </>
  );
}
function NewCampaign({ editing }: { editing?: Campaign }) {
  const { data, act, sub } = useApp();
  const approved = data.draft.filter((d) => !d.thread_id && d.approved);
  const [ids, set] = useState<string[]>(
    editing
      ? editing.draft_ids.filter((id) => approved.some((d) => d.id === id))
      : sub
        ? [sub]
        : [],
  );
  const [steps, setSteps] = useState<Campaign["steps"]>(editing?.steps || []);
  const [zone, setZone] = useState(
    editing?.timezone || data.workspace.settings.timezone,
  );
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    const fields = formData(e);
    const result = await act<{ campaign: Campaign }>(
      editing ? "campaigns/" + editing.id : "campaigns",
      {
        ...fields,
        draft_ids: ids,
        steps,
        limit: Number(fields.limit),
        allow_unknown: !!fields.allow_unknown,
      },
      editing ? "Sequence updated for review." : undefined,
      editing ? "PUT" : "POST",
    );
    if (result) go("campaigns/" + result.campaign.id);
  };
  return (
    <>
      <LinkBtn href="#campaigns" kind="muted small" icon={ArrowLeft}>
        Campaigns
      </LinkBtn>
      <PageHead
        title={editing ? "Edit campaign" : "New campaign"}
        subtitle="Build your sequence, then review the exact recipients and launch details."
      />
      <form className="campaign-builder" onSubmit={submit}>
        <div className="stack spacious">
          <section className="section-block stack">
            <Field label="Campaign name">
              <input
                name="name"
                required
                maxLength={100}
                defaultValue={editing?.name}
                placeholder="Founders · January introductions"
              />
            </Field>
            <div className="row spread">
              <h2>Approved messages</h2>
              <small>{ids.length} selected</small>
            </div>
            {approved.length ? (
              <div className="draft-select">
                {approved.map((d) => {
                  const l = names(data.lead, d.lead_id)!;
                  return (
                    <label key={d.id}>
                      <input
                        type="checkbox"
                        checked={ids.includes(d.id)}
                        onChange={(e) =>
                          set(
                            e.target.checked
                              ? [...ids, d.id]
                              : ids.filter((x) => x !== d.id),
                          )
                        }
                      />
                      <Mark name={l.name} />
                      <div>
                        <b>{l.name}</b>
                        <p>{d.subject}</p>
                        <small>{d.to}</small>
                      </div>
                    </label>
                  );
                })}
              </div>
            ) : (
              <p className="r-note">
                Approve your first draft to select a recipient.
              </p>
            )}
            <NextLink href="#drafts">Review drafts</NextLink>
          </section>
          <section className="section-block stack">
            <h2>Sequence</h2>
            <div className="r-note">
              <strong>1 · Personalized introduction</strong>
              <p>Each recipient gets the message you approved for them.</p>
            </div>
            {steps.map((step, i) => (
              <div key={i} className="follow-up stack">
                <div className="row spread">
                  <h3>{i + 2} · Follow-up</h3>
                  <Btn
                    icon={Trash2}
                    kind="icon"
                    aria-label={"Remove follow-up " + (i + 1)}
                    onClick={() => setSteps(steps.filter((_, j) => i !== j))}
                  />
                </div>
                <Field label="Days after previous email">
                  <input
                    type="number"
                    value={step.delay_days || ""}
                    min={1}
                    max={90}
                    required
                    onChange={(e) =>
                      setSteps(
                        steps.map((s, j) =>
                          i === j
                            ? { ...s, delay_days: Number(e.target.value) }
                            : s,
                        ),
                      )
                    }
                  />
                </Field>
                <Field label="Message for all selected recipients">
                  <textarea
                    rows={4}
                    required
                    maxLength={5000}
                    value={step.body}
                    onChange={(e) =>
                      setSteps(
                        steps.map((s, j) =>
                          i === j ? { ...s, body: e.target.value } : s,
                        ),
                      )
                    }
                  />
                </Field>
              </div>
            ))}
            {steps.length < 4 && (
              <Btn
                icon={Plus}
                onClick={() =>
                  setSteps([...steps, { delay_days: 3, body: "" }])
                }
              >
                Add a follow-up
              </Btn>
            )}
            <small>
              Incoming replies and bounces stop later steps. Follow-ups require
              incoming mail sync.
            </small>
          </section>
        </div>
        <section className="section-block stack">
          <h2>Sending details</h2>
          {data.account.length ? (
            <Field label="From">
              <select
                name="account_id"
                defaultValue={editing?.account_id}
                required
              >
                {data.account.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.email}
                    {!a.tested ? " · Not tested" : ""}
                  </option>
                ))}
              </select>
            </Field>
          ) : (
            <NextLink href="#settings/mail">Connect a mailbox</NextLink>
          )}
          <Field label="Timezone">
            <input
              list="zones"
              name="timezone"
              value={zone}
              onChange={(e) => setZone(e.target.value)}
              required
            />
          </Field>
          <datalist id="zones">
            {zones.map((z) => (
              <option key={z}>{z}</option>
            ))}
          </datalist>
          <Field label="Start time" hint="Leave blank to start upon approval.">
            <input
              name="schedule"
              type="datetime-local"
              defaultValue={editing?.schedule}
            />
          </Field>
          <Field
            label="Emails per day"
            hint={
              "Workspace maximum · " +
              data.workspace.settings.daily_limit +
              "/day"
            }
          >
            <input
              type="number"
              name="limit"
              required
              defaultValue={Math.min(
                editing?.limit ?? 10,
                data.workspace.settings.daily_limit,
              )}
              min={1}
              max={data.workspace.settings.daily_limit}
            />
          </Field>
          <label className="check-line">
            <input
              type="checkbox"
              name="allow_unknown"
              defaultChecked={editing?.allow_unknown}
            />
            Include inconclusive checks. Risky, invalid and unchecked addresses
            stay blocked.
          </label>
          <Submit
            disabled={!ids.length || !data.account.length}
            icon={ShieldCheck}
          >
            Save for review
          </Submit>
          <small>Saving a campaign won’t send email.</small>
        </section>
      </form>
    </>
  );
}
function CampaignPage({ campaign: c }: { campaign: Campaign }) {
  const { data, act, notify, busy } = useApp();
  const [review, set] = useState<Review>();
  const [action, setAction] = useState("");
  const messages = data.message
    .filter((m) => m.campaign_id === c.id && m.classification !== "test")
    .sort((a, b) => b.date - a.date);
  const route = "campaigns/" + c.id;
  const demo = data.workspace.demo,
    active = c.status === "running",
    paused = c.status === "paused",
    ready = c.status === "draft" || paused;
  const confirm =
    action === "test"
      ? "TEST"
      : action === "stop"
        ? "STOP"
        : demo
          ? "SIMULATE"
          : "SEND " + c.draft_ids.length;
  const sender = data.account.find((a) => a.id === c.account_id);
  useEffect(() => {
    if (!ready) return;
    let done = false;
    request<Review>(route + "/review")
      .then((r) => {
        if (!done) set(r);
      })
      .catch(() =>
        notify("Could not load the preflight. Check your connection.", true),
      );
    return () => {
      done = true;
    };
  }, [route, ready, notify, c.updated]);
  const decide = async (e: FormEvent<HTMLFormElement>) => {
    const f = formData(e);
    if (
      await act(
        route + "/" + action,
        { confirm: f.confirm, signature: review?.signature || "" },
        action === "test"
          ? "Test queued. Check Activity for the result."
          : action === "stop"
            ? "Campaign stopped."
            : demo
              ? "Simulation started. No messages will leave the demo."
              : "Campaign activated.",
      )
    )
      setAction("");
  };
  return (
    <>
      <div className="row spread">
        <LinkBtn href="#campaigns" kind="muted small" icon={ArrowLeft}>
          Campaigns
        </LinkBtn>
        <ReportButton campaign={c} />
      </div>
      <PageHead
        title={c.name}
        subtitle={
          <>
            {sender?.email || "Disconnected"} · {fmt(c.start, c.timezone)}{" "}
            {c.timezone}
          </>
        }
      >
        <Badge value={c.status} />
        {c.status === "draft" && (
          <LinkBtn href={"#campaigns/" + c.id + "/edit"} icon={FilePenLine}>
            Edit sequence
          </LinkBtn>
        )}
        {(active || ready) && (
          <Btn icon={Square} onClick={() => setAction("stop")}>
            Stop
          </Btn>
        )}
        {active && (
          <Btn
            icon={CirclePause}
            onClick={() =>
              act(
                route + "/pause",
                {},
                "Campaign paused. A handoff already in progress may finish.",
              )
            }
          >
            Pause
          </Btn>
        )}
        {ready && (
          <>
            <Btn
              icon={MailCheck}
              onClick={() => setAction("test")}
              disabled={!sender?.tested}
            >
              Test to self
            </Btn>
            <Btn
              disabled={!review?.ready}
              kind="primary"
              icon={CirclePlay}
              onClick={() => setAction(paused ? "resume" : "launch")}
            >
              {paused ? "Resume" : demo ? "Run simulation" : "Launch campaign"}
            </Btn>
          </>
        )}
      </PageHead>
      <div className="stat-row plain">
        {[
          ["Recipients", c.draft_ids.length],
          ["Sent", messages.filter((m) => m.status === "sent").length],
          [
            "Replies",
            messages.filter((m) => m.classification === "reply").length,
          ],
          [
            "Bounces",
            messages.filter((m) => m.classification === "bounce").length,
          ],
        ].map(([label, n]) => (
          <div key={label}>
            <span>{label}</span>
            <strong>{n}</strong>
          </div>
        ))}
      </div>
      {ready && review && (
        <section className="section-block stack">
          <div className="row spread">
            <h2>Preflight</h2>
            <NextLink href="#settings">Sender settings</NextLink>
          </div>
          <div className="form-grid">
            {review.checks.map((check) => (
              <StatusLine key={check.label} ok={check.ok}>
                {check.label}
              </StatusLine>
            ))}
          </div>
          {review.items.map((item) => (
            <div key={item.draft_id} className="r-note">
              <div className="row spread wrap">
                <StatusLine ok={!item.errors.length}>
                  <b>{item.name}</b> {item.email}
                </StatusLine>
                <NextLink href={"#drafts/" + item.draft_id}>
                  Review draft
                </NextLink>
              </div>
              {!!item.errors.length && (
                <p className="quiet">
                  {item.errors.join(" · ")}{" "}
                  <NextLink
                    href={
                      "#prospects/" +
                      data.draft.find((d) => d.id === item.draft_id)?.lead_id
                    }
                  >
                    Fix contact
                  </NextLink>
                </p>
              )}
            </div>
          ))}
          <p>
            {c.allow_unknown
              ? "Confirmed and unknown results included"
              : "Confirmed mailboxes only"}{" "}
            · Limit {c.limit}/day
          </p>
          <details>
            <summary>Sequence and footer</summary>
            <Preview campaign={c} review={review} />
          </details>
        </section>
      )}
      {data.upcoming.some((j) => j.campaign_id === c.id) && (
        <Schedule campaign={c} />
      )}
      <section className="section-block stack">
        <h2>Delivery history</h2>
        {!messages.length && (
          <p className="quiet">
            No delivery recorded. Queued tasks appear in{" "}
            <a className="text-link" href="#activity">
              Activity
            </a>
            .
          </p>
        )}
        {messages.map((m) => (
          <div className="event-row" key={m.id}>
            <div>
              <Badge
                value={m.direction === "in" ? m.classification : m.status}
              />
              <small>{fmt(m.date)}</small>
            </div>
            <div>
              <strong>{m.subject}</strong>
              <p>{m.email}</p>
            </div>
            {m.status === "sent" ? (
              <RecordReply message={m} />
            ) : m.direction === "in" ? (
              <NextLink href={"#inbox/" + m.thread_id}>Open thread</NextLink>
            ) : null}
          </div>
        ))}
      </section>
      {action && (
        <Modal
          wide
          title={
            action === "test"
              ? "Test to sender"
              : action === "stop"
                ? "Stop campaign?"
                : demo
                  ? "Confirm simulation"
                  : "Confirm live sending"
          }
          close={() => setAction("")}
        >
          {action === "test" ? (
            <p>
              Only the first approved introduction goes to {sender?.email}.{" "}
              {demo ? "This is a simulation." : "This sends a real test email."}
            </p>
          ) : action === "stop" ? (
            <p>
              This ends all remaining steps. A message already handed to your
              provider cannot be recalled.
            </p>
          ) : (
            review && (
              <>
                <p>
                  {demo
                    ? "No real mail will be sent."
                    : "You are authorizing real messages. Confirm permission for each recipient, the sender identity and all follow-ups."}{" "}
                  From {sender?.email} ·{" "}
                  {count("recipient", c.draft_ids.length)} · up to{" "}
                  {count("message", c.draft_ids.length * (1 + c.steps.length))}.
                </p>
                <Preview campaign={c} review={review} />
              </>
            )
          )}
          <form className="stack" onSubmit={decide}>
            <Field label={"Type " + confirm + " to confirm"}>
              <input
                name="confirm"
                autoComplete="off"
                required
                pattern={confirm}
              />
            </Field>
            <Submit disabled={busy}>
              {action === "test"
                ? "Confirm test"
                : action === "stop"
                  ? "Stop sequence"
                  : demo
                    ? "Confirm simulation"
                    : "Activate live sending"}
            </Submit>
          </form>
        </Modal>
      )}
    </>
  );
}
function Preview({ campaign, review }: { campaign: Campaign; review: Review }) {
  const { data } = useApp();
  return (
    <div className="mail-preview">
      {campaign.draft_ids.map((id) => {
        const d = data.draft.find((x) => x.id === id);
        return (
          d && (
            <article key={id}>
              <small>To {d.to}</small>
              <h3>{d.subject}</h3>
              <p dir="auto">{d.body}</p>
            </article>
          )
        );
      })}
      {campaign.steps.map((s, i) => (
        <article key={i}>
          <strong>Follow-up after {count("day", s.delay_days)}</strong>
          <p dir="auto">{s.body}</p>
        </article>
      ))}
      <article>
        <strong>Appended to every email</strong>
        <p>{review.footer}</p>
      </article>
    </div>
  );
}
function RecordReply({ message: m }: { message: Message }) {
  const { act } = useApp();
  const [open, set] = useState(false);
  return (
    <>
      <Btn kind="small" onClick={() => set(true)}>
        Record response
      </Btn>
      {open && (
        <Modal title="Record response" close={() => set(false)}>
          <form
            className="stack"
            onSubmit={async (e) => {
              const f = formData(e);
              const row = await act<Message>(
                "messages/" + m.id + "/record",
                f,
                "Recorded. Later steps stopped.",
              );
              if (row) {
                set(false);
                go("inbox/" + row.thread_id);
              }
            }}
          >
            <Field
              label="Response type"
              hint="Bounces and opt-outs also suppress the address."
            >
              <select name="classification">
                {["reply", "bounce", "opt-out", "automatic"].map((v) => (
                  <option key={v} value={v}>
                    {titleCase(v)}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Message or delivery report">
              <textarea rows={5} name="body" required />
            </Field>
            <Submit>Record response</Submit>
          </form>
        </Modal>
      )}
    </>
  );
}
export function InboxView() {
  const { data, id, act } = useApp();
  const [filter, setFilter] = useState("All");
  const [q, setQ] = useState("");
  const [account, setAccount] = useState("");
  const syncable = data.account.filter(
    (a) => a.imap && (!account || a.id === account),
  );
  const threads = data.thread
    .map((t) => ({
      ...t,
      lead: names(data.lead, t.lead_id)!,
      messages: data.message
        .filter((m) => m.thread_id === t.id)
        .sort(
          (a, b) =>
            a.date - b.date ||
            a.created - b.created ||
            Number(a.direction === "in") - Number(b.direction === "in"),
        ),
    }))
    .filter(
      (t) =>
        (!account || t.account_id === account) &&
        (filter === "All" || t.status === filter) &&
        [
          t.lead.name,
          t.lead.email,
          t.lead.contact,
          ...t.messages.map((m) => m.subject),
        ]
          .join(" ")
          .toLowerCase()
          .includes(q.toLowerCase()),
    )
    .sort((a, b) => b.messages.at(-1)!.date - a.messages.at(-1)!.date);
  const active = threads.find((t) => t.id === id) || threads[0];
  const sync = async () => {
    for (const a of syncable) {
      await act(
        "accounts/" + a.id + "/sync",
        {},
        "Sync queued. Open Activity to see results.",
      );
    }
  };
  return (
    <>
      <PageHead
        title="Inbox"
        subtitle="Campaign conversations across connected mailboxes."
      >
        <select
          aria-label="Sending mailbox"
          value={account}
          onChange={(e) => setAccount(e.target.value)}
        >
          <option value="">All inboxes</option>
          {data.account.map((a) => (
            <option key={a.id} value={a.id}>
              {a.email}
            </option>
          ))}
        </select>
        {syncable.length ? (
          <Btn icon={RefreshCw} onClick={sync}>
            Sync inbox
          </Btn>
        ) : (
          <LinkBtn href="#settings/mail">Connect inbox</LinkBtn>
        )}
      </PageHead>
      {!data.thread.length ? (
        <Empty icon={Inbox} title="No replies yet">
          Sync a connected inbox or record an incoming response from a sent
          campaign.
        </Empty>
      ) : (
        <div className="split-pane inbox-pane">
          <aside>
            <input
              type="search"
              value={q}
              aria-label="Search inbox"
              placeholder="Search conversations"
              onChange={(e) => setQ(e.target.value)}
            />
            <Tabs
              active={filter}
              select={setFilter}
              options={["All", "Open", "Waiting", "Closed"].map((k) => [k, k])}
            />
            {!threads.length && (
              <p className="quiet">No threads match this filter.</p>
            )}
            <div className="split-list">
              {threads.map((t) => {
                const last = t.messages.at(-1)!;
                return (
                  <a
                    key={t.id}
                    href={"#inbox/" + t.id}
                    aria-current={t.id === active?.id ? "page" : undefined}
                  >
                    <div className="row">
                      <Mark name={t.lead.contact || t.lead.name} />
                      <div>
                        <strong>{t.lead.contact || t.lead.name}</strong>
                        <small>{t.lead.name}</small>
                      </div>
                    </div>
                    <p dir="auto">{last.body}</p>
                    <div className="row spread">
                      <Badge value={t.status} />
                      <small>{fmt(last.date)}</small>
                    </div>
                  </a>
                );
              })}
            </div>
          </aside>
          {active && (
            <section key={active.id} className="conversation stack">
              <div className="row spread wrap">
                <Company lead={active.lead} />
                <NextLink href={"#prospects/" + active.lead.id + "/checks"}>
                  Contact checks
                </NextLink>
              </div>
              <h2>{active.messages[0].subject}</h2>
              <form
                className="actions assign"
                onSubmit={async (e) => {
                  const f = formData(e);
                  await act(
                    "threads/" + active.id,
                    f,
                    "Conversation updated.",
                    "PUT",
                  );
                }}
              >
                <input
                  name="assignment"
                  aria-label="Assigned to"
                  defaultValue={active.assignment}
                  placeholder="Assigned to"
                  maxLength={100}
                />
                <select
                  aria-label="Conversation status"
                  name="status"
                  defaultValue={active.status}
                >
                  {["Open", "Waiting", "Closed"].map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
                <Submit kind="small" icon={Check}>
                  Update
                </Submit>
              </form>
              {active.messages.map((m) => (
                <article key={m.id} className={"bubble " + m.direction}>
                  <div className="row spread wrap">
                    <b>{m.direction === "in" ? m.email : "You"}</b>
                    <small>
                      {titleCase(m.classification)} · {fmt(m.date)}
                    </small>
                  </div>
                  <p dir="auto">{m.body}</p>
                </article>
              ))}
              <Respond
                messages={active.messages}
                key={active.messages.length}
              />
            </section>
          )}
        </div>
      )}
    </>
  );
}
function Respond({ messages }: { messages: Message[] }) {
  const { data, act, busy } = useApp();
  const inbound = messages.filter((m) => m.direction === "in").at(-1)!;
  const demo = data.workspace.demo;
  const subject = inbound.subject.toLowerCase().startsWith("re:")
    ? inbound.subject
    : "Re: " + inbound.subject;
  const [text, set] = useState(""),
    [open, show] = useState(false),
    [job, setJob] = useState("");
  const [suppress, confirm] = useState(false);
  const task = data.jobs.find((j) => j.id === job);
  const suggestion = data.draft.find((d) => d.id === task?.result.draft_id);
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    const f = formData(e);
    if (
      await act(
        "threads/" + inbound.thread_id + "/reply",
        {
          ...f,
          subject: subject.slice(0, 240),
          body: text,
          message_id: inbound.id,
        },
        "Response queued. Check Activity for delivery.",
      )
    ) {
      set("");
      show(false);
      setJob("");
    }
  };
  if (data.suppression.some((s) => s.email === inbound.email))
    return (
      <div className="r-note">
        Address suppressed. Replies and future outreach are blocked.
      </div>
    );
  if (inbound.classification !== "reply")
    return (
      <div className="r-note">
        Automated message. Review it in your mailbox.
      </div>
    );
  return (
    <>
      <div className="letter response">
        <textarea
          rows={4}
          aria-label="Your reply"
          value={text}
          onChange={(e) => set(e.target.value)}
          placeholder="Write a reply…"
        />
        <div className="letter-footer row spread wrap">
          <Btn
            icon={Sparkles}
            kind="muted small"
            disabled={busy}
            onClick={async () => {
              const result = await act<{ job: string }>(
                "threads/" + inbound.thread_id + "/suggest",
                {},
              );
              if (result) setJob(result.job);
            }}
          >
            {data.workspace.settings.model === "template"
              ? "Suggest template"
              : "Suggest with AI"}
          </Btn>
          <Btn
            icon={Send}
            kind="primary"
            disabled={!text.trim()}
            onClick={() => show(true)}
          >
            Review reply
          </Btn>
        </div>
      </div>
      {job && (
        <div className="r-note stack">
          {suggestion ? (
            <>
              <strong>Suggested reply</strong>
              <p dir="auto">{suggestion.body}</p>
              <small>{suggestion.reason}</small>
              <Btn
                onClick={() => {
                  set(suggestion.body);
                  setJob("");
                }}
              >
                Use suggestion
              </Btn>
            </>
          ) : (
            task?.error || "Preparing a suggestion…"
          )}
        </div>
      )}
      <Btn kind="muted small" onClick={() => confirm(true)}>
        Suppress this address
      </Btn>
      {suppress && (
        <Modal title="Suppress address?" close={() => confirm(false)}>
          <p>No future outreach will be allowed to {inbound.email}.</p>
          <Btn
            kind="danger"
            onClick={async () => {
              if (
                await act(
                  "suppressions",
                  { email: inbound.email },
                  "Address suppressed.",
                )
              )
                confirm(false);
            }}
          >
            Confirm suppression
          </Btn>
        </Modal>
      )}
      {open && (
        <Modal
          title={demo ? "Simulate a reply" : "Send this reply?"}
          close={() => show(false)}
        >
          <div className="mail-preview">
            <article>
              <small>To {inbound.email}</small>
              <h3>{subject}</h3>
              <p>{text}</p>
            </article>
          </div>
          <form className="stack" onSubmit={submit}>
            <Field
              label={"Type " + (demo ? "SIMULATE" : "REPLY") + " to confirm"}
            >
              <input
                name="confirm"
                required
                pattern={demo ? "SIMULATE" : "REPLY"}
              />
            </Field>
            <Submit>{demo ? "Confirm simulation" : "Send reply"}</Submit>
          </form>
        </Modal>
      )}
    </>
  );
}
function Schedule({ campaign }: { campaign?: Campaign }) {
  const { data } = useApp();
  const upcoming = data.upcoming.filter(
    (job) => !campaign || job.campaign_id === campaign.id,
  );
  return (
    <section className="section-block queue-preview">
      <div className="row spread">
        <h2>Next deliveries</h2>
        <span className="inline secondary">
          <CalendarClock size={15} />
          {upcoming.length} pending
        </span>
      </div>
      {upcoming.length ? (
        <>
          {upcoming.slice(0, 4).map((job) => {
            const c = data.campaign.find((c) => c.id === job.campaign_id);
            const lead = names(data.lead, job.lead_id);
            return (
              <a
                key={job.id}
                className="feed-row"
                href={
                  campaign
                    ? "#prospects/" + job.lead_id
                    : "#campaigns/" + job.campaign_id
                }
              >
                <Mark name={lead?.name || "?"} />
                <div>
                  <strong>{lead?.name || "Recipient"}</strong>
                  <p>
                    {c?.status === "paused"
                      ? "Paused"
                      : job.status === "queued"
                        ? fmt(job.due, c?.timezone) + " · " + c?.timezone
                        : titleCase(job.status)}{" "}
                    · {job.step ? "Follow-up " + job.step : "Introduction"}
                  </p>
                </div>
                <ChevronRight size={15} />
              </a>
            );
          })}
          <NextLink href="#activity">Open Activity</NextLink>
        </>
      ) : (
        <div className="queue-empty">
          <span>
            <CalendarClock size={23} />
          </span>
          <h3>No pending deliveries</h3>
          <p>
            Scheduled messages will appear here once you approve a campaign.
          </p>
          {data.draft.some((d) => d.approved && !d.thread_id) ? (
            <NextLink href="#campaigns/new">Build a sequence</NextLink>
          ) : (
            <NextLink href="#drafts">Review drafts</NextLink>
          )}
        </div>
      )}
    </section>
  );
}
function CampaignActivity() {
  const { data } = useApp();
  const [today] = useState(() => new Date());
  const daily = Array.from({ length: 7 }, (_, i) => {
    const day = new Date(
      today.getFullYear(),
      today.getMonth(),
      today.getDate() + i - 6,
    );
    const next = new Date(day.getFullYear(), day.getMonth(), day.getDate() + 1);
    const items = data.message.filter(
      (m) =>
        m.classification !== "test" &&
        m.campaign_id &&
        m.date >= day.getTime() / 1000 &&
        m.date < next.getTime() / 1000,
    );
    return {
      day,
      sent: items.filter((m) => m.status === "sent" && m.direction === "out")
        .length,
      replies: items.filter((m) => m.classification === "reply").length,
    };
  });
  const max = Math.max(1, ...daily.flatMap((d) => [d.sent, d.replies]));
  const label = (d: Date) =>
    d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  return (
    <div className="sequence-overview">
      <section className="section-block">
        <div className="row spread wrap">
          <h2>Campaign mail</h2>
          <small>
            {label(daily[0].day)} – {label(today)} · Local time
          </small>
        </div>
        <div className="series-key row wrap">
          <span>
            <i />
            {daily.reduce((n, v) => n + v.sent, 0)} sent
          </span>
          <span>
            <i />
            {count(
              "reply",
              daily.reduce((n, v) => n + v.replies, 0),
            )}
          </span>
        </div>
        <div
          className="volume-plot"
          role="list"
          aria-label="Daily sending and reply counts"
        >
          {daily.map((record) => (
            <div
              className="plot-day"
              key={record.day.getTime()}
              role="listitem"
              aria-label={
                label(record.day) +
                ", " +
                record.sent +
                " sent, " +
                record.replies +
                " replies"
              }
            >
              <div aria-hidden="true">
                {[record.sent, record.replies].map((n, i) => (
                  <span key={i} style={{ height: (n / max) * 78 + "%" }}>
                    {n > 0 && <b>{n}</b>}
                  </span>
                ))}
              </div>
              <small aria-hidden="true">
                {record.day.toLocaleDateString(undefined, { weekday: "short" })}
              </small>
            </div>
          ))}
        </div>
        <small>Includes manual replies. Excludes test messages.</small>
      </section>
      <Schedule />
    </div>
  );
}
