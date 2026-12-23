"use client";
import { signalDate, companies, count } from "@/lib/i18n";
import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  Activity,
  ArrowDown,
  ArrowUp,
  BookOpen,
  Clock,
  Compass,
  Download,
  FilePenLine,
  GitBranch,
  Globe,
  GripVertical,
  Network,
  Pause,
  Play,
  Plus,
  RefreshCw,
  Save,
  Send,
  ShieldCheck,
  Tag,
  Trash2,
  Upload,
  UsersRound,
  X,
  Zap,
  type LucideIcon,
} from "lucide-react";
import { templates } from "@/lib/templates";
import {
  Badge,
  Btn,
  Empty,
  Field,
  LinkBtn,
  Mark,
  Modal,
  NextLink,
  PageHead,
  Source,
  Submit,
  Tabs,
  download,
  fmt,
  formData,
  go,
  money,
  names,
  sortedLeads,
  tags,
  titleCase,
  useApp,
} from "./core";
import type { Definition, Estimate, FlowNode, NodeKind } from "./types";

export function Signals() {
  const { id, data, act, busy } = useApp();
  const [open, set] = useState(!!id),
    [kind, filter] = useState("");
  const [lead, select] = useState(id || sortedLeads(data.lead)[0]?.id || "");
  const [remove, ask] = useState("");
  const signals = data.signal
    .filter((r) => !kind || r.kind === kind)
    .sort((a, b) => Date.parse(b.observed) - Date.parse(a.observed));
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    const f = formData(e);
    if (
      await act(
        "watches",
        {
          ...f,
          keywords: f.keywords
            .split(",")
            .map((x) => x.trim())
            .filter(Boolean),
          interval: Number(f.interval),
        },
        "Watch added. First check queued.",
      )
    )
      set(false);
  };
  return (
    <>
      <PageHead
        title="Buying signals"
        subtitle="Follow public news, hiring and company updates. Review the source before acting."
      >
        <LinkBtn href="/api/export/signals.csv" icon={Download} download>
          CSV
        </LinkBtn>
        <Btn kind="primary" icon={Plus} onClick={() => set(true)}>
          Add watch
        </Btn>
      </PageHead>
      <div className="profile-grid">
        <section className="section-block">
          <div className="row spread wrap">
            <h2>Signal feed</h2>
            <select
              aria-label="Filter signals"
              value={kind}
              onChange={(e) => filter(e.target.value)}
            >
              <option value="">All categories</option>
              {Array.from(new Set(data.signal.map((s) => s.kind))).map((s) => (
                <option key={s} value={s}>
                  {titleCase(s)}
                </option>
              ))}
            </select>
          </div>
          {!signals.length && (
            <Empty icon={Zap} title="See what changes">
              Watch a permitted news feed or company page. New matching items
              will appear here.
            </Empty>
          )}
          {signals.map((s) => {
            const company = names(data.lead, s.lead_id);
            return (
              <article className="signal-card" key={s.id}>
                <div className="row spread wrap">
                  <a className="row" href={"#prospects/" + s.lead_id}>
                    <Mark name={company?.name || "Company"} />
                    <b>{company?.name}</b>
                  </a>
                  <Badge value={s.kind} />
                </div>
                <h3 dir="auto">{s.title}</h3>
                <div className="row spread wrap">
                  <Source url={s.url} />
                  <small>
                    {s.published
                      ? "Published " + signalDate(s.published)
                      : "Observed " + signalDate(s.observed)}
                  </small>
                </div>
              </article>
            );
          })}
        </section>
        <aside className="section-block stack">
          <h2>Watchlist</h2>
          {!data.watch.length && (
            <p className="quiet">
              Choose an RSS feed or public page, how often to check it and what
              to do with new results.
            </p>
          )}
          {data.watch.map((w) => (
            <div className="stack watch" key={w.id}>
              <div>
                <strong>{names(data.lead, w.lead_id)?.name}</strong>
                <br />
                <Source url={w.url}>{w.url}</Source>
              </div>
              <small>
                Every {w.interval}h ·{" "}
                {w.trigger === "none" ? "Record only" : titleCase(w.trigger)}
                <br />
                Next check {fmt(w.next)}
              </small>
              {w.keywords.length > 0 && <p>{w.keywords.join(", ")}</p>}
              <div className="row spread">
                <Btn
                  icon={RefreshCw}
                  disabled={busy}
                  kind="small"
                  onClick={() =>
                    act("watches/" + w.id + "/check", {}, "Watch queued.")
                  }
                >
                  Check now
                </Btn>
                <Btn
                  icon={Trash2}
                  kind="icon"
                  aria-label="Remove watch"
                  onClick={() => ask(w.id)}
                />
              </div>
            </div>
          ))}
        </aside>
      </div>
      {remove && (
        <Modal title="Remove this watch?" close={() => ask("")}>
          <p>
            Past signals stay available. No future checks will be scheduled.
          </p>
          <Btn
            kind="danger"
            onClick={async () => {
              if (
                await act("watches/" + remove, {}, "Watch removed.", "DELETE")
              )
                ask("");
            }}
          >
            Remove watch
          </Btn>
        </Modal>
      )}
      {open && (
        <Modal title="Watch a company" close={() => set(false)}>
          {lead ? (
            <form className="stack" onSubmit={submit}>
              <Field label="Company">
                <select
                  name="lead_id"
                  value={lead}
                  onChange={(e) => select(e.target.value)}
                >
                  {sortedLeads(data.lead).map((l) => (
                    <option value={l.id} key={l.id}>
                      {l.name}
                    </option>
                  ))}
                </select>
              </Field>
              <Field
                label="Public page or RSS feed"
                hint={
                  data.workspace.demo
                    ? "Simulated checks only. No website will be contacted."
                    : "Only use permitted public HTTPS sources."
                }
              >
                <input
                  type="url"
                  key={lead}
                  name="url"
                  required
                  defaultValue={names(data.lead, lead)?.website}
                />
              </Field>
              <Field label="Keywords (optional)">
                <input
                  name="keywords"
                  placeholder="funding, hiring, partnership"
                />
              </Field>
              <Field label="Check every (hours)">
                <input
                  name="interval"
                  type="number"
                  min={1}
                  max={720}
                  defaultValue={24}
                  required
                />
              </Field>
              <Field
                label="When a new item appears"
                hint="Automatic research or drafting can use connected provider credits."
              >
                <select name="trigger">
                  <option value="none">Record the signal</option>
                  <option value="research">Refresh research</option>
                  <option value="draft">Create an unapproved draft</option>
                </select>
              </Field>
              <Submit>Start watching</Submit>
            </form>
          ) : (
            <LinkBtn href="#discover">Add a company first</LinkBtn>
          )}
        </Modal>
      )}
    </>
  );
}

const kinds: Record<
  NodeKind,
  { icon: LucideIcon; label: string; detail: string; tone: string }
> = {
  discover: {
    icon: Compass,
    label: "Discover",
    detail: "Find matching companies",
    tone: "blue",
  },
  research: {
    icon: Globe,
    label: "Research",
    detail: "Gather public evidence",
    tone: "blue",
  },
  enrich: {
    icon: UsersRound,
    label: "Enrich",
    detail: "Find a business contact",
    tone: "indigo",
  },
  verify: {
    icon: ShieldCheck,
    label: "Verify",
    detail: "Check the selected address",
    tone: "green",
  },
  condition: {
    icon: GitBranch,
    label: "Condition",
    detail: "Branch on a field",
    tone: "orange",
  },
  tag: {
    icon: Tag,
    label: "Add to list",
    detail: "Save a matching prospect",
    tone: "blue",
  },
  draft: {
    icon: FilePenLine,
    label: "Personalize",
    detail: "Write an unapproved draft",
    tone: "indigo",
  },
  review: {
    icon: Pause,
    label: "Review",
    detail: "Wait for owner approval",
    tone: "orange",
  },
  send: {
    icon: Send,
    label: "Send",
    detail: "Wait for approved campaign delivery",
    tone: "green",
  },
  analyze: {
    icon: Activity,
    label: "Analyze",
    detail: "Log activity and replies",
    tone: "blue",
  },
};
const conditions: Record<string, string> = {
  has_email: "Has email",
  confirmed: "Confirmed mailbox",
  has_research: "Has research",
  score: "Minimum score",
  signal: "Has signals",
};
const clean = (f: Definition): Definition => ({
  name: f.name,
  query: f.query,
  tag: f.tag,
  interval: f.interval,
  limit: f.limit,
  min_score: f.min_score,
  nodes: f.nodes,
});
const blank: Definition = {
  name: "New workflow",
  query: "",
  tag: "",
  interval: 0,
  limit: 5,
  min_score: 0,
  nodes: [{ op: "research" }, { op: "draft" }, { op: "review" }],
};
function definitionLabel(n: FlowNode) {
  return n.op === "condition"
    ? conditions[n.field || "confirmed"]
    : n.op === "tag"
      ? n.text
      : n.op === "enrich"
        ? "Stop at " + (n.threshold || 80) + "% confidence"
        : kinds[n.op].detail;
}
export function Flows() {
  const { data, id, sub, act, notify, busy } = useApp();
  const existing = id ? data.flow.find((f) => f.id === id) : data.flow[0];
  const library = templates.find((t) => t.slug === sub)?.definition;
  const [flow, setFlow] = useState<Definition>(() =>
    existing
      ? clean(existing)
      : library || (id === "new" ? blank : templates[3].definition),
  );
  const [selected, select] = useState<number | null>(null),
    [drag, setDrag] = useState<number | null>(null);
  const [dialog, show] = useState(""),
    [tab, switchTab] = useState("editor");
  const [lead, choose] = useState("");
  const [estimate, setEstimate] = useState<Estimate>();
  const [saved, remember] = useState(existing?.id || "");
  const [dirty, mark] = useState(!existing);
  const change = (patch: Partial<Definition>) => {
    setFlow({ ...flow, ...patch });
    mark(true);
    setEstimate(undefined);
  };
  const modify = (idx: number, patch: Partial<FlowNode>) =>
    change({
      nodes: flow.nodes.map((n, i) => (idx === i ? { ...n, ...patch } : n)),
    });
  const graph = useRef<HTMLDivElement>(null);
  const [announcement, announce] = useState("");
  const jump = (position: number, focus = true) => {
    select(position);
    requestAnimationFrame(() => {
      const el =
        graph.current?.querySelectorAll<HTMLButtonElement>(".node-main")[
          position
        ];
      if (focus) el?.focus({ preventScroll: true });
      el?.scrollIntoView({ block: "nearest", inline: "nearest" });
    });
  };
  const reorder = (list: FlowNode[]) => {
    if (list.some((n, i) => n.op === "discover" && i !== 0)) {
      notify("Discovery needs to stay at the beginning.", true);
      return false;
    }
    let reset = false;
    const nodes = list.map((n, i) => {
      if (n.op !== "condition" || !n.otherwise) return n;
      const target = list.indexOf(flow.nodes[n.otherwise - 1]);
      if (target <= i) {
        reset = true;
        return { ...n, otherwise: 0 };
      }
      return { ...n, otherwise: target + 1 };
    });
    if (reset)
      notify(
        "A branch lost its destination and now ends. Check it before saving.",
        true,
      );
    change({ nodes });
    return true;
  };
  const move = (from: number, to: number) => {
    if (to < 0 || to >= flow.nodes.length || to === from) return;
    const list = [...flow.nodes];
    const [node] = list.splice(from, 1);
    list.splice(to, 0, node);
    if (reorder(list)) {
      announce(kinds[node.op].label + " moved to step " + (to + 1));
      jump(to);
    }
  };
  const remove = (idx: number) => {
    reorder(flow.nodes.filter((_, i) => i !== idx));
    select(null);
  };
  const add = (op: NodeKind) => {
    change({
      nodes: [
        ...flow.nodes,
        { op, ...(op === "tag" ? { text: flow.tag || "Qualified" } : {}) },
      ],
    });
    jump(flow.nodes.length);
    show("");
  };
  const save = async () => {
    if (!dirty && saved) return saved;
    const result = await act<Definition & { id: string }>(
      "flows" + (saved ? "/" + saved : ""),
      flow,
      "Workflow saved.",
      saved ? "PUT" : "POST",
    );
    if (result) {
      remember(result.id);
      setFlow(clean(result));
      mark(false);
      window.history.replaceState(
        window.history.state,
        "",
        "#workflows/" + result.id,
      );
      return result.id;
    }
  };
  const run = async (preview: boolean) => {
    if (preview && dirty && flow.interval > 0) {
      notify("Save this schedule explicitly before testing it.", true);
      return;
    }
    const key = await save();
    if (!key) return;
    const result = await act<Estimate>(
      "flows/" + key + "/run",
      { preview, ids: lead ? [lead] : [] },
      preview ? undefined : "Workflow queued. Follow the run below.",
    );
    if (result) {
      setEstimate(result);
      if (!preview) {
        show("");
        switchTab("runs");
      } else show("run");
    }
  };
  const importFile = async (file?: File) => {
    if (!file) return;
    try {
      if (file.size > 65000) throw Error();
      const parsed = JSON.parse(await file.text());
      if (
        !Array.isArray(parsed.nodes) ||
        !parsed.nodes.every((n: FlowNode) => Object.hasOwn(kinds, n.op))
      )
        throw Error();
      const result = await act<Definition & { id: string }>(
        "flows",
        { ...parsed, interval: 0 },
        "Imported with scheduling disabled.",
      );
      if (result) go("workflows/" + result.id);
    } catch {
      notify("Choose a Reachly workflow JSON file under 65 KB.", true);
    }
  };
  const node = selected !== null ? flow.nodes[selected] : null;
  const waiting = data.log.filter(
    (l) => l.status === "waiting" && (!saved || l.flow_id === saved),
  ).length;
  const snapshot = data.flow.find((f) => f.id === saved);
  const [fresh, updateFresh] = useState(0);
  const openNew = () => {
    if (id === "new") {
      remember("");
      setFlow(blank);
      select(null);
      mark(true);
      setEstimate(undefined);
      choose("");
      switchTab("editor");
      updateFresh(fresh + 1);
    }
    go("workflows/new");
  };
  return (
    <>
      <PageHead
        title="Workflows"
        subtitle="Connect research steps. Keep review and delivery in your hands."
      >
        <LinkBtn href="/gallery/" icon={BookOpen}>
          Templates
        </LinkBtn>
        <Btn icon={Upload} onClick={() => show("import")}>
          Import
        </Btn>
        <Btn icon={Plus} kind="primary" onClick={openNew}>
          New workflow
        </Btn>
      </PageHead>
      <div className="row spread wrap">
        <select
          aria-label="Open saved workflow"
          value={saved}
          onChange={(e) => go("workflows/" + e.target.value)}
        >
          <option value="" disabled>
            Unsaved workflow
          </option>
          {data.flow.map((f) => (
            <option key={f.id} value={f.id}>
              {f.name}
            </option>
          ))}
        </select>
        <Tabs
          options={[
            ["editor", "Editor"],
            [
              "runs",
              waiting ? "Run history · " + waiting + " waiting" : "Run history",
            ],
          ]}
          active={tab}
          select={switchTab}
        />
      </div>
      <span className="sr-only" role="status">
        {announcement}
      </span>
      {tab === "editor" ? (
        <div className="designer" key={fresh}>
          <div className="designer-tools row spread wrap">
            <div className="row gap-sm">
              <Network size={17} />
              <strong>{flow.name || "Untitled"}</strong>
              {dirty && <small>Unsaved</small>}
            </div>
            <div className="actions">
              <Btn
                kind="icon"
                aria-label="Export workflow JSON"
                title="Export JSON"
                icon={Download}
                onClick={() =>
                  download(
                    "reachly-workflow.json",
                    JSON.stringify({ ...flow, interval: 0 }, null, 2),
                  )
                }
              />
              <Btn kind="small" icon={Save} disabled={busy} onClick={save}>
                Save
              </Btn>
              <Btn
                kind="primary small"
                icon={Play}
                disabled={busy}
                onClick={() => run(true)}
              >
                Preview run
              </Btn>
            </div>
          </div>
          <div className="designer-body">
            <div
              className="graph"
              ref={graph}
              role="region"
              aria-label="Workflow steps"
            >
              <BranchPaths nodes={flow.nodes} selected={selected} />
              <button className="graph-start" onClick={() => select(null)}>
                <Clock size={14} />
                {flow.interval
                  ? "Every " + flow.interval + "h"
                  : "Manual trigger"}
              </button>
              {flow.nodes.map((n, i) => {
                const spec = kinds[n.op];
                return (
                  <div
                    key={i}
                    className={
                      "graph-line" +
                      (selected === i ? " chosen" : "") +
                      (drag === i ? " dragging" : "")
                    }
                  >
                    <div className="graph-arrow">
                      <ArrowDown size={15} />
                    </div>
                    <div
                      className="r-node"
                      draggable
                      onDragStart={(e) => {
                        e.dataTransfer.setData("text/plain", String(i));
                        setDrag(i);
                      }}
                      onDragEnd={() => setDrag(null)}
                      onDragOver={(e) => e.preventDefault()}
                      onDrop={(e) => {
                        e.preventDefault();
                        if (drag !== null) move(drag, i);
                        setDrag(null);
                      }}
                    >
                      <GripVertical aria-hidden size={16} className="handle" />
                      <button
                        onClick={() => jump(i, false)}
                        aria-pressed={selected === i}
                        className="node-main"
                      >
                        <span className={"stat-glyph " + spec.tone}>
                          <spec.icon size={19} />
                        </span>
                        <span>
                          <b>
                            {i + 1}. {spec.label}
                          </b>
                          <small>{definitionLabel(n)}</small>
                        </span>
                      </button>
                      <div className="node-arrows">
                        <Btn
                          kind="icon"
                          disabled={i === 0}
                          icon={ArrowUp}
                          aria-label={"Move step " + (i + 1) + " up"}
                          onClick={() => move(i, i - 1)}
                        />
                        <Btn
                          kind="icon"
                          disabled={i === flow.nodes.length - 1}
                          icon={ArrowDown}
                          aria-label={"Move step " + (i + 1) + " down"}
                          onClick={() => move(i, i + 1)}
                        />
                      </div>
                    </div>
                    {n.op === "condition" && (
                      <div className="branch">
                        {i + 1 < flow.nodes.length ? (
                          <button onClick={() => jump(i + 1)}>Yes ↓</button>
                        ) : (
                          <span>Yes → End</span>
                        )}
                        {n.otherwise ? (
                          <button onClick={() => jump((n.otherwise ?? 1) - 1)}>
                            No → Step {n.otherwise}
                          </button>
                        ) : (
                          <span>No → End</span>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
              <div className="graph-arrow">
                <ArrowDown size={15} />
              </div>
              <Btn
                icon={Plus}
                disabled={flow.nodes.length >= 25}
                onClick={() => show("add")}
              >
                Add step
              </Btn>
            </div>
            <aside className="graph-inspector stack">
              {node && selected !== null ? (
                <>
                  <div className="row spread">
                    <h2>
                      Step {selected + 1} · {kinds[node.op].label}
                    </h2>
                    <Btn
                      kind="icon"
                      icon={X}
                      aria-label="Back to workflow settings"
                      onClick={() => select(null)}
                    />
                  </div>
                  <p>{kinds[node.op].detail}.</p>
                  {node.op === "condition" && (
                    <>
                      <Field label="Continue if">
                        <select
                          value={node.field || "confirmed"}
                          onChange={(e) =>
                            modify(selected, { field: e.target.value })
                          }
                        >
                          {Object.entries(conditions).map(([key, value]) => (
                            <option key={key} value={key}>
                              {value}
                            </option>
                          ))}
                        </select>
                      </Field>
                      <Field label="Otherwise">
                        <select
                          value={node.otherwise || 0}
                          onChange={(e) =>
                            modify(selected, {
                              otherwise: Number(e.target.value),
                            })
                          }
                        >
                          <option value={0}>End this branch</option>
                          {flow.nodes.map(
                            (n, i) =>
                              i > selected && (
                                <option key={i} value={i + 1}>
                                  Step {i + 1} · {kinds[n.op].label}
                                </option>
                              ),
                          )}
                        </select>
                      </Field>
                    </>
                  )}
                  {(node.op === "enrich" || node.field === "score") && (
                    <Field label="Threshold (%)">
                      <input
                        type="number"
                        min={1}
                        max={100}
                        value={node.threshold ?? 80}
                        onChange={(e) =>
                          modify(selected, {
                            threshold: Number(e.target.value),
                          })
                        }
                      />
                    </Field>
                  )}
                  {["tag", "draft"].includes(node.op) && (
                    <Field
                      label={
                        node.op === "tag"
                          ? "List name"
                          : "Prompt or local template"
                      }
                    >
                      <textarea
                        rows={5}
                        value={node.text || ""}
                        onChange={(e) =>
                          modify(selected, { text: e.target.value })
                        }
                      />
                    </Field>
                  )}
                  {["review", "send", "discover"].includes(node.op) ? (
                    <div className="r-note">
                      {node.op === "discover"
                        ? "Set your query and minimum fit in workflow settings."
                        : "This is a human checkpoint. Only the owner can approve a draft or launch a campaign."}
                    </div>
                  ) : (
                    <Field
                      label="If this step fails"
                      hint="Transient provider errors retry twice before this rule applies."
                    >
                      <select
                        value={node.on_error || "stop"}
                        onChange={(e) =>
                          modify(selected, { on_error: e.target.value })
                        }
                      >
                        <option value="stop">Stop this branch</option>
                        <option value="continue">Continue to next step</option>
                      </select>
                    </Field>
                  )}
                  <Btn
                    kind="danger"
                    icon={Trash2}
                    disabled={flow.nodes.length === 1}
                    onClick={() => remove(selected)}
                  >
                    Remove step
                  </Btn>
                  <Btn onClick={() => select(null)}>Workflow settings</Btn>
                </>
              ) : (
                <>
                  <h2>Workflow settings</h2>
                  <Field label="Name">
                    <input
                      value={flow.name}
                      onChange={(e) => change({ name: e.target.value })}
                      maxLength={100}
                    />
                  </Field>
                  {flow.nodes[0].op === "discover" && (
                    <>
                      <Field label="Discovery query">
                        <textarea
                          rows={4}
                          value={flow.query}
                          onChange={(e) => change({ query: e.target.value })}
                        />
                      </Field>
                      <Field label="Minimum fit (%)">
                        <input
                          type="number"
                          min={0}
                          max={100}
                          value={flow.min_score}
                          onChange={(e) =>
                            change({ min_score: Number(e.target.value) })
                          }
                        />
                      </Field>
                    </>
                  )}
                  <Field
                    label={
                      flow.nodes[0].op === "discover"
                        ? "Save to list"
                        : "Use prospects from list"
                    }
                  >
                    <input
                      list="flow-tags"
                      value={flow.tag}
                      onChange={(e) => change({ tag: e.target.value })}
                    />
                  </Field>
                  <datalist id="flow-tags">
                    {tags(data.lead).map((t) => (
                      <option key={t}>{t}</option>
                    ))}
                  </datalist>
                  <Field label="Companies per run">
                    <input
                      type="number"
                      value={flow.limit || ""}
                      onChange={(e) =>
                        change({ limit: Number(e.target.value) })
                      }
                      min={1}
                      max={30}
                    />
                  </Field>
                  <Field
                    label="Manual run target"
                    hint="A specific company skips discovery."
                  >
                    <select
                      value={lead}
                      onChange={(e) => {
                        choose(e.target.value);
                        setEstimate(undefined);
                      }}
                    >
                      <option value="">Use workflow settings</option>
                      {sortedLeads(data.lead).map((l) => (
                        <option key={l.id} value={l.id}>
                          {l.name}
                        </option>
                      ))}
                    </select>
                  </Field>
                  <Field
                    label="Schedule"
                    hint="Saving a schedule enables recurring provider use. It never approves mail."
                  >
                    <select
                      value={flow.interval}
                      onChange={(e) =>
                        change({ interval: Number(e.target.value) })
                      }
                    >
                      <option value={0}>Manual only</option>
                      <option value={6}>Every 6 hours</option>
                      <option value={24}>Daily</option>
                      <option value={168}>Weekly</option>
                    </select>
                  </Field>
                  {snapshot?.next && !dirty ? (
                    <small>Next run · {fmt(snapshot.next)}</small>
                  ) : null}
                  {saved && (
                    <Btn kind="danger small" onClick={() => show("delete")}>
                      Delete saved workflow
                    </Btn>
                  )}
                </>
              )}
            </aside>
          </div>
        </div>
      ) : (
        <History flow={saved} />
      )}
      {dialog === "add" && (
        <Modal title="Add a step" close={() => show("")}>
          <div className="node-palette">
            {(Object.keys(kinds) as NodeKind[]).map((op) => {
              const spec = kinds[op];
              if (op === "discover")
                return (
                  <button
                    key={op}
                    disabled={flow.nodes.some((n) => n.op === "discover")}
                    onClick={() => {
                      reorder([{ op }, ...flow.nodes]);
                      show("");
                      select(null);
                    }}
                  >
                    <spec.icon size={18} />
                    Start with discovery
                  </button>
                );
              return (
                <button key={op} onClick={() => add(op)}>
                  <spec.icon size={18} />
                  {spec.label}
                </button>
              );
            })}
          </div>
        </Modal>
      )}
      {dialog === "import" && (
        <Modal title="Import workflow" close={() => show("")}>
          <p>
            Import a JSON definition. The schedule will be turned off. Review
            steps before running.
          </p>
          <Field label="Workflow JSON">
            <input
              type="file"
              accept=".json,application/json"
              onChange={(e) => importFile(e.target.files?.[0])}
            />
          </Field>
        </Modal>
      )}
      {dialog === "delete" && (
        <Modal title="Delete workflow?" close={() => show("")}>
          <p>
            Removing this definition stops future scheduled starts. Existing
            runs keep their original steps.
          </p>
          <Btn
            kind="danger"
            onClick={async () => {
              if (
                await act("flows/" + saved, {}, "Definition removed.", "DELETE")
              ) {
                show("");
                remember("");
                setFlow(blank);
                mark(true);
                go("workflows/new");
              }
            }}
          >
            Remove definition
          </Btn>
        </Modal>
      )}
      {dialog === "run" && estimate && (
        <Modal title="Dry run" close={() => show("")}>
          <p>
            No providers called. Your definition is saved. This run covers up to{" "}
            {companies(estimate.count)}.
          </p>
          <div className="r-note">
            {estimate.operations.map((s) => titleCase(s)).join(" → ")}
          </div>
          <p>
            Up to {count("draft", estimate.drafts)} ·{" "}
            {count("lookup", estimate.enrichment_calls)} ·{" "}
            {money(estimate.estimated_usd)} model estimate.
          </p>
          <small>
            Based on 1,000 input and 250 output tokens per draft. Connected
            sources may charge separately. No email can leave a workflow without
            a reviewed campaign.
          </small>
          {!estimate.count ? (
            <p>Choose a company or a saved list to continue.</p>
          ) : (
            <Btn
              kind="primary"
              icon={Play}
              disabled={busy}
              onClick={() => run(false)}
            >
              Run workflow
            </Btn>
          )}
        </Modal>
      )}
    </>
  );
}
function History({ flow }: { flow: string }) {
  const { data } = useApp();
  const logs = data.log.filter((l) => !flow || l.flow_id === flow);
  if (!logs.length)
    return (
      <Empty icon={Network} title="No steps recorded">
        Preview your workflow and start a run. Jobs in progress are listed in
        Activity.
      </Empty>
    );
  return (
    <div className="timeline">
      {logs.map((l) => {
        const run = data.run.find((r) => r.id === l.run_id);
        return (
          <div key={l.id}>
            <Badge value={l.status} />
            <div>
              <strong>
                {names(data.lead, l.lead_id)?.name ||
                  run?.definition.name ||
                  "Discovery"}
              </strong>
              <p>
                Step {l.position + 1} · {l.detail}
              </p>
              {l.status === "waiting" && (
                <NextLink
                  href={
                    run?.definition.nodes[l.position]?.op === "send"
                      ? "#campaigns/new/" + l.draft_id
                      : "#drafts/" + l.draft_id
                  }
                >
                  Continue review
                </NextLink>
              )}
            </div>
            <small>{fmt(l.created)}</small>
          </div>
        );
      })}
    </div>
  );
}
// A connector layer only. Visible branch buttons remain the keyboard/screen-reader interface.
function BranchPaths({
  nodes,
  selected,
}: {
  nodes: FlowNode[];
  selected: number | null;
}) {
  const svg = useRef<SVGSVGElement>(null);
  const [paths, setPaths] = useState<{ from: number; d: string }[]>([]);
  useEffect(() => {
    const box = svg.current?.parentElement;
    if (!box || !svg.current) return;
    const draw = () => {
      const cards = [...box.querySelectorAll<HTMLElement>(".r-node")];
      const anchors = cards.map((el) => el.getBoundingClientRect());
      const area = box.getBoundingClientRect();
      const routes: { from: number; d: string }[] = [];
      for (const [i, n] of nodes.entries()) {
        if (n.op !== "condition" || !n.otherwise) continue;
        const target = anchors[n.otherwise - 1],
          origin = anchors[i];
        if (!target || !origin || target.top <= origin.top) continue;
        const x = origin.right - area.left,
          y = origin.top - area.top + box.scrollTop + origin.height * 0.5;
        const end = target.top - area.top + box.scrollTop + target.height * 0.5;
        const gap = area.width - x - 17;
        if (gap < 15) continue;
        const reach = Math.min(gap, 42 + (routes.length % 4) * 13);
        const turn = Math.min(14, reach * 0.7);
        routes.push({
          from: i,
          d:
            "M " +
            x +
            " " +
            y +
            " h " +
            (reach - turn) +
            " q " +
            turn +
            " 0 " +
            turn +
            " " +
            turn +
            " V " +
            (end - turn) +
            " q 0 " +
            turn +
            " -" +
            turn +
            " " +
            turn +
            " H " +
            (x + 2) +
            " m 7 -5 -7 5 7 5",
        });
      }
      setPaths(routes);
    };
    const tracker = new ResizeObserver(draw);
    tracker.observe(box);
    box.querySelectorAll(".graph-line").forEach((el) => tracker.observe(el));
    draw();
    return () => tracker.disconnect();
  }, [nodes]);
  return (
    <svg ref={svg} className="branch-paths" aria-hidden="true">
      {paths.map((path) => (
        <path
          key={path.from}
          d={path.d}
          className={selected === path.from ? "active" : ""}
        />
      ))}
    </svg>
  );
}
