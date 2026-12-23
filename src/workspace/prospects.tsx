"use client";
import { signalDate, companies, count } from "@/lib/i18n";
import { ReportButton } from "./reports";
import { useState, type FormEvent } from "react";
import {
  ArrowLeft,
  ArrowRight,
  BookmarkPlus,
  BookOpen,
  Check,
  Compass,
  Download,
  FilePenLine,
  Globe,
  ListPlus,
  LoaderCircle,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Upload,
  UsersRound,
  X,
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
  split,
  tags,
  titleCase,
  useApp,
} from "./core";
import type { Prospect, Search as SearchResult, Contact } from "./types";

const inputExample =
  "US immigration law firms with 5–30 employees working on O-1 and EB-1A visas";
function toggle(list: string[], id: string) {
  return list.includes(id) ? list.filter((x) => x !== id) : [...list, id];
}
export function Discover() {
  const { data, id, act, busy } = useApp();
  const demo = data.workspace.demo;
  const [job, setJob] = useState("");
  const current = data.jobs.find((j) => j.id === job);
  const prior = data.search.find((r) => r.id === id);
  const [query, setQuery] = useState(
    prior?.criteria.query ?? data.workspace.settings.icp,
  );
  const [source, setSource] = useState(
    prior &&
      (["wikidata", "urls", "workspace", "sample"].includes(prior.provider) ||
        data.providers.some((p) => p.provider === prior.provider))
      ? prior.provider
      : data.workspace.settings.search,
  );
  const waiting = !!current && ["running", "queued"].includes(current.status);
  const found =
    data.search.find((r) => r.id === (current?.result.search_id || id)) ||
    data.search[0];
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    const f = formData(e);
    const res = await act<{ job: string }>("discover", {
      query,
      provider: source,
      limit: Number(f.limit),
    });
    if (res) setJob(res.job);
  };
  return (
    <>
      <PageHead
        title="Discover prospects"
        subtitle="Describe a business, a location and the signs of a good fit."
      >
        <LinkBtn href="#prospects/import" icon={Upload}>
          Import CSV
        </LinkBtn>
      </PageHead>
      <div className="discover-sky">
        <form onSubmit={submit} className="searchbox">
          <label htmlFor="icp">
            <Sparkles size={17} />{" "}
            {source === "urls" ? "Company websites" : "Ideal customer profile"}
          </label>
          <textarea
            id="icp"
            name="query"
            aria-describedby="source-hint"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={
              source === "urls"
                ? "https://example.org, https://example.com"
                : inputExample
            }
            required
            minLength={2}
            maxLength={2000}
            rows={3}
          />
          <div className="row spread wrap">
            <div className="row gap-sm wrap">
              <select
                aria-label="Data source"
                value={source}
                onChange={(e) => setSource(e.target.value)}
              >
                {demo ? (
                  <option value="sample">Sample directory</option>
                ) : (
                  <>
                    <option value="wikidata">Wikidata</option>
                    <option value="workspace">My prospects</option>
                    <option value="urls">Website URLs</option>
                    {data.providers
                      .filter((p) => ["brave", "searxng"].includes(p.provider))
                      .map((p) => (
                        <option key={p.provider} value={p.provider}>
                          {titleCase(p.provider)}
                        </option>
                      ))}
                  </>
                )}
              </select>
              <select
                aria-label="Maximum results"
                name="limit"
                defaultValue="10"
              >
                {[5, 10, 20, 30].map((n) => (
                  <option key={n} value={n}>
                    Up to {n}
                  </option>
                ))}
              </select>
            </div>
            <Btn
              kind="primary"
              type="submit"
              icon={waiting ? LoaderCircle : Search}
              disabled={busy || waiting}
            >
              {waiting ? "Searching…" : "Find companies"}
            </Btn>
          </div>
        </form>
        <div id="source-hint">
          {demo
            ? "Fictional sample directory · no network access"
            : source === "wikidata"
              ? "Public directory · eligible records with official sites. Coverage varies."
              : source === "urls"
                ? "Enter public HTTPS company links you are permitted to use."
                : source === "workspace"
                  ? "Rank your saved companies against this description."
                  : "This search uses your configured provider."}
        </div>
      </div>
      <div className="actions query-examples">
        <span>Try</span>
        {[
          ["Immigration law", inputExample],
          [
            "B2B software",
            "B2B SaaS companies building tools for growth teams",
          ],
          ["Recruitment", "Recruitment agencies for engineering teams"],
        ].map(([label, value]) => (
          <Btn
            kind="small"
            key={label}
            onClick={() => {
              setQuery(value);
              if (source === "urls") setSource("wikidata");
            }}
          >
            {label}
          </Btn>
        ))}
        {!demo && (
          <NextLink href="#settings/providers">Connect a source</NextLink>
        )}
      </div>
      {waiting ? (
        <div className="r-note" role="status">
          Checking the directory and ranking matching records.{" "}
          <NextLink href="#activity">View progress</NextLink>
        </div>
      ) : job && !current ? (
        <p role="status" className="r-note">
          This search is outside the recent jobs list. Check Activity or choose
          a recent search.
        </p>
      ) : current?.status === "failed" ? (
        <p role="alert" className="error-note">
          {current.error}
        </p>
      ) : found ? (
        <Results result={found} key={found.id} />
      ) : (
        <section className="discover-intro">
          <div>
            <Globe />
            <h3>Review the evidence</h3>
            <p>
              Every match links back to a source. Unknown headcounts stay
              unknown.
            </p>
          </div>
          <div>
            <ListPlus />
            <h3>Build a reusable list</h3>
            <p>Choose the companies you want. Reachly merges repeat domains.</p>
          </div>
          <div>
            <FilePenLine />
            <h3>Start a conversation</h3>
            <p>
              Research a site, check a contact and edit a first draft before you
              approve it.
            </p>
          </div>
        </section>
      )}
      {data.search.length > 1 && (
        <details>
          <summary>Recent searches</summary>
          <div className="stack">
            {data.search.map((r) => (
              <button
                className="text-link"
                key={r.id}
                onClick={() => {
                  setJob("");
                  setQuery(r.criteria.query);
                  go("discover/" + r.id);
                }}
              >
                {r.criteria.query} · {r.results.length}
              </button>
            ))}
          </div>
        </details>
      )}
    </>
  );
}
function Results({ result: r }: { result: SearchResult }) {
  const { data, act } = useApp();
  const [selected, set] = useState<string[]>([]);
  const c = r.criteria;
  const [tag, setTag] = useState(c.industry || "New prospects");
  const save = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const res = await act<{ ids: string[]; added: number }>(
      "discover/" + r.id + "/save",
      { ids: selected, tag },
      "Selection saved. Existing domains were merged.",
    );
    if (res)
      go(
        res.ids.length === 1
          ? "prospects/" + res.ids[0]
          : "prospects/list/" + encodeURIComponent(tag),
      );
  };
  if (!r.results.length)
    return (
      <Empty icon={Compass} title="No companies matched">
        Try fewer conditions, a company name or a different source.
      </Empty>
    );
  return (
    <section className="section-block results">
      <div className="row spread">
        <h2>{companies(r.results.length)}</h2>
        <small>
          {titleCase(r.provider)} · {fmt(r.created)}
        </small>
      </div>
      <p className="quiet">{c.query}</p>
      <div className="actions">
        {[
          c.industry,
          c.country,
          c.min_employees
            ? c.min_employees + "–" + (c.max_employees ?? "any") + " employees"
            : "",
          ...c.keywords.slice(0, 5),
        ]
          .filter(Boolean)
          .map((v, i) => (
            <span className="r-tag" key={i}>
              {v}
            </span>
          ))}
      </div>
      <form onSubmit={save} className="list-toolbar row spread wrap">
        <label className="row gap-sm">
          <input
            type="checkbox"
            checked={selected.length === r.results.length}
            onChange={(e) =>
              set(e.target.checked ? r.results.map((x) => x.domain) : [])
            }
          />
          Select all
        </label>
        <div className="actions">
          <input
            aria-label="List name"
            placeholder="List name"
            value={tag}
            maxLength={80}
            onChange={(e) => setTag(e.target.value)}
            required
          />
          <Submit disabled={!selected.length} icon={BookmarkPlus}>
            Save {selected.length || ""} to list
          </Submit>
        </div>
      </form>
      {r.results.map((x) => (
        <div className="result-entry" key={x.domain}>
          <input
            type="checkbox"
            aria-label={"Select " + x.company}
            checked={selected.includes(x.domain)}
            onChange={() => set(toggle(selected, x.domain))}
          />
          <Mark name={x.company} size={38} />
          <div>
            <h3>
              {x.company}{" "}
              {data.lead.some((l) => l.domain === x.domain) && (
                <small>· Saved</small>
              )}
            </h3>
            <Source url={x.source}>{x.domain}</Source>
            <p>{x.description || x.industry}</p>
            <details>
              <summary>Why this match</summary>
              <ul>
                {x.reasons.map((reason, i) => (
                  <li key={i}>{reason}</li>
                ))}
              </ul>
              <Source url={x.source} />
            </details>
          </div>
          <div className="match">
            <strong>{x.score}</strong>
            <small> / 100</small>
            <span>Fit estimate</span>
          </div>
        </div>
      ))}
    </section>
  );
}
function Import({ close }: { close: () => void }) {
  const { act, notify } = useApp();
  const [csv, set] = useState("");
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    const f = formData(e);
    const res = await act<{ added: number; duplicates: number }>("import", {
      csv,
      tag: f.tag,
    });
    if (res) {
      notify(
        res.added +
          " companies added · " +
          res.duplicates +
          " duplicates merged",
      );
      close();
    }
  };
  return (
    <Modal title="Import companies" close={close}>
      <p className="quiet">
        Include name and domain headers. Add contact, email, role, tags and
        basis if available. Use only records you have permission to process.
      </p>
      <form className="stack" onSubmit={submit}>
        <Btn
          kind="muted small"
          icon={Download}
          onClick={() =>
            download(
              "reachly-import.csv",
              "name,domain,contact,email,role,location,industry,employees,tags,basis,source\n",
              "text/csv",
            )
          }
        >
          Download CSV header
        </Btn>
        <Field label="CSV file" hint="UTF-8 · up to 1,000 rows or 2 MB">
          <input
            type="file"
            accept=".csv,text/csv"
            onChange={async (e) => {
              const file = e.target.files?.[0];
              if (file) {
                if (file.size > 2000000)
                  return notify("Use a file under 2 MB.", true);
                set(await file.text());
              }
            }}
          />
        </Field>
        <Field label="Or paste CSV">
          <textarea
            rows={5}
            required
            value={csv}
            onChange={(e) => set(e.target.value)}
            placeholder="name,domain,contact,email"
          />
        </Field>
        <Field label="Add to list">
          <input name="tag" maxLength={80} placeholder="Optional list name" />
        </Field>
        <Submit icon={Upload}>Import companies</Submit>
      </form>
    </Modal>
  );
}
const stages = [
  "New",
  "Research",
  "Qualified",
  "Review",
  "Contacted",
  "Replied",
  "Meeting",
  "Won",
  "Closed",
];
function Edit({
  lead,
  close,
  contact,
}: {
  lead?: Prospect;
  close: () => void;
  contact?: Contact;
}) {
  const { act, notify } = useApp();
  const [address, setAddress] = useState(contact?.email ?? lead?.email ?? "");
  const addressChanged =
    !!lead && address.trim().toLowerCase() !== lead.email.toLowerCase();
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    const f = formData(e);
    const payload = {
      ...f,
      employees: f.employees ? Number(f.employees) : null,
      tags: split(f.tags),
      services: split(f.services),
    };
    if (lead) {
      const res = await act(
        "leads/" + lead.id,
        payload,
        "Prospect updated.",
        "PATCH",
      );
      if (res) close();
    } else {
      const res = await act<{ lead: Prospect; added: boolean }>(
        "leads",
        payload,
      );
      if (res) {
        notify(
          res.added
            ? "Prospect added."
            : "This company was already in your workspace.",
        );
        // Navigating unmounts the add dialog. Its cancel action returns to the directory.
        go("prospects/" + res.lead.id);
      }
    }
  };
  return (
    <Modal title={lead ? "Edit prospect" : "Add a prospect"} close={close} wide>
      <form onSubmit={submit} className="form-grid">
        <Field label="Company">
          <input
            name="name"
            required
            defaultValue={lead?.name}
            maxLength={180}
          />
        </Field>
        <Field label="Domain">
          <input
            name="domain"
            required
            defaultValue={lead?.domain}
            readOnly={!!lead}
            placeholder="company.com"
          />
        </Field>
        <Field label="Contact">
          <input
            name="contact"
            defaultValue={contact ? contact.name : lead?.contact}
          />
        </Field>
        <Field label="Business email">
          <input
            name="email"
            type="email"
            value={address}
            onChange={(e) => setAddress(e.target.value)}
          />
        </Field>
        <Field label="Role">
          <input
            name="role"
            defaultValue={contact ? contact.role : lead?.role}
          />
        </Field>
        <Field label="Stage">
          <select name="stage" defaultValue={lead?.stage}>
            {stages.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </Field>
        <Field
          label="Basis for contact"
          className="span2"
          hint={
            addressChanged
              ? "Changing the recipient resets verification and draft approvals. Record fresh evidence for the new address."
              : "Record the permission or other applicable basis, with the date and evidence. Required before sending."
          }
        >
          <input
            key={String(addressChanged)}
            name="basis"
            defaultValue={addressChanged ? "" : lead?.basis}
            maxLength={500}
          />
        </Field>
        <Field label="Lists (comma separated)">
          <input name="tags" defaultValue={lead?.tags.join(", ")} />
        </Field>
        <Field label="Source">
          <input name="source" defaultValue={contact?.source ?? lead?.source} />
        </Field>
        <details className="span2" open={!!lead && !contact}>
          <summary>Company details</summary>
          <div className="form-grid">
            <Field label="Industry">
              <input name="industry" defaultValue={lead?.industry} />
            </Field>
            <Field label="Employees">
              <input
                name="employees"
                type="number"
                min={1}
                defaultValue={lead?.employees ?? ""}
              />
            </Field>
            <Field label="Location">
              <input name="location" defaultValue={lead?.location} />
            </Field>
            <Field label="Country">
              <input name="country" defaultValue={lead?.country} />
            </Field>
            <Field label="Description" className="span2">
              <textarea
                name="description"
                rows={3}
                defaultValue={lead?.description}
              />
            </Field>
            <Field label="Services (comma separated)" className="span2">
              <input name="services" defaultValue={lead?.services.join(", ")} />
            </Field>
            <Field label="Positioning" className="span2">
              <textarea name="positioning" defaultValue={lead?.positioning} />
            </Field>
          </div>
        </details>
        <div className="actions span2 end">
          <Btn onClick={close}>Cancel</Btn>
          <Submit icon={Check}>Save prospect</Submit>
        </div>
      </form>
    </Modal>
  );
}

export function Prospects() {
  const { data, id, sub } = useApp();
  const lead = names(data.lead, id);
  if (lead) return <Profile lead={lead} />;
  return (
    <Directory initial={id === "list" ? decodeList(sub) : ""} dialog={id} />
  );
}
function decodeList(value: string) {
  try {
    return decodeURIComponent(value);
  } catch {
    return "";
  }
}
export function Enrichment() {
  return <Directory enrichment />;
}
function Directory({
  enrichment = false,
  initial = "",
  dialog = "",
}: {
  enrichment?: boolean;
  initial?: string;
  dialog?: string;
}) {
  const { data, run, act, busy } = useApp();
  const [q, setQ] = useState(""),
    [tag, setTag] = useState(initial),
    [sort, setSort] = useState("company");
  const [filter, setFilter] = useState("all"),
    [selected, set] = useState<string[]>([]),
    [page, setPage] = useState(0);
  const [list, setList] = useState(false);
  const rows = sortedLeads(data.lead).filter(
    (l) =>
      (!tag || l.tags.includes(tag)) &&
      [l.name, l.domain, l.contact, l.email, l.industry, ...l.tags]
        .join(" ")
        .toLowerCase()
        .includes(q.toLowerCase()),
  );
  if (sort === "score") rows.sort((a, b) => (b.score ?? -1) - (a.score ?? -1));
  if (sort === "recent") rows.sort((a, b) => b.created - a.created);
  const subset =
    filter === "all" ? rows : rows.filter((l) => l.verification === filter);
  const displayed = subset.slice(page * 20, page * 20 + 20);
  const isAll =
    displayed.length > 0 && displayed.every((l) => selected.includes(l.id));
  const reset = () => {
    setPage(0);
    set([]);
  };
  const close = () => go("prospects");
  return (
    <>
      <PageHead
        title={enrichment ? "Enrichment" : "Prospects"}
        subtitle={
          enrichment
            ? "Find business contacts, review their sources and check addresses."
            : companies(data.lead.length) +
              " · " +
              count("list", tags(data.lead).length)
        }
      >
        {enrichment ? (
          <LinkBtn href="#settings/providers" icon={SlidersHorizontal}>
            Edit waterfall
          </LinkBtn>
        ) : (
          <>
            <LinkBtn href="/api/export/leads.csv" icon={Download} download>
              Export CSV
            </LinkBtn>
            <LinkBtn href="#prospects/import" icon={Upload}>
              Import
            </LinkBtn>
            <LinkBtn href="#prospects/new" kind="primary" icon={Plus}>
              Add prospect
            </LinkBtn>
          </>
        )}
      </PageHead>
      {enrichment && (
        <div className="waterfall-strip">
          <div className="row wrap">
            {data.workspace.settings.waterfall.map((p, i) => (
              <span className="row" key={p}>
                {i > 0 && <ArrowRight size={14} />}
                <b>{i + 1}</b>
                {titleCase(p)}
              </span>
            ))}
            <ArrowRight size={14} />
            <span>Stop at {data.workspace.settings.threshold}% confidence</span>
          </div>
          <small>
            Enrichment finds candidates. Verification is a separate check.
          </small>
        </div>
      )}
      {!data.lead.length ? (
        <Empty
          icon={UsersRound}
          title="Build your first list"
          action={
            <LinkBtn kind="primary" href="#discover">
              Discover companies
            </LinkBtn>
          }
        >
          Start with a customer description or import a CSV.
        </Empty>
      ) : (
        <>
          <div className="row spread wrap">
            <div className="actions">
              <label className="filter-q">
                <Search size={16} />
                <input
                  aria-label="Search prospects"
                  placeholder="Search prospects"
                  value={q}
                  onChange={(e) => {
                    setQ(e.target.value);
                    reset();
                  }}
                />
              </label>
              <select
                aria-label="Filter by list"
                value={tag}
                onChange={(e) => {
                  setTag(e.target.value);
                  reset();
                }}
              >
                <option value="">All lists</option>
                {tags(data.lead).map((t) => (
                  <option key={t}>{t}</option>
                ))}
              </select>
            </div>
            <select
              aria-label="Sort prospects"
              value={sort}
              onChange={(e) => {
                setSort(e.target.value);
                reset();
              }}
            >
              <option value="company">Company A–Z</option>
              <option value="recent">Newest first</option>
              <option value="score">Highest fit</option>
            </select>
          </div>
          <Tabs
            label="Verification filter"
            active={filter}
            select={(f) => {
              setFilter(f);
              reset();
            }}
            options={[
              "all",
              "confirmed",
              "unknown",
              "risky",
              "invalid",
              "unchecked",
            ].map((key) => [
              key,
              titleCase(key) +
                " " +
                (key === "all"
                  ? rows
                  : rows.filter((l) => l.verification === key)
                ).length,
            ])}
          />
          {selected.length > 0 && (
            <div className="actions r-note selection">
              <strong>{selected.length} selected</strong>
              <Btn icon={ListPlus} onClick={() => setList(true)}>
                Add to list
              </Btn>
              {["research", "enrich", "verify", "draft"].map((op) => (
                <Btn
                  key={op}
                  disabled={busy || selected.length > 100}
                  onClick={() => run(op, selected)}
                >
                  {titleCase(op)}
                </Btn>
              ))}
              <Btn
                kind="icon"
                icon={X}
                aria-label="Clear selection"
                onClick={() => set([])}
              />
              {selected.length > 100 && (
                <small>Run tasks on up to 100 companies at once.</small>
              )}
            </div>
          )}
          {!displayed.length ? (
            <Empty title="No matching prospects">
              Try a different search or filter.
            </Empty>
          ) : (
            <div
              className="table-scroll"
              role="region"
              aria-label="Prospect list"
              tabIndex={0}
            >
              <table className={"lead-table" + (enrichment ? " enriched" : "")}>
                <thead>
                  <tr>
                    <th>
                      <input
                        aria-label="Select this page"
                        type="checkbox"
                        checked={isAll}
                        onChange={() =>
                          set(
                            isAll
                              ? selected.filter(
                                  (id) => !displayed.some((l) => l.id === id),
                                )
                              : Array.from(
                                  new Set([
                                    ...selected,
                                    ...displayed.map((l) => l.id),
                                  ]),
                                ),
                          )
                        }
                      />
                    </th>
                    <th>Company</th>
                    <th>Contact</th>
                    <th>{enrichment ? "Provider" : "Research"}</th>
                    <th>Verification</th>
                    <th>{enrichment ? "Action" : "Stage"}</th>
                  </tr>
                </thead>
                <tbody>
                  {displayed.map((l) => {
                    const last = data.enrichment.find(
                      (e) => e.lead_id === l.id,
                    );
                    return (
                      <tr
                        key={l.id}
                        className={selected.includes(l.id) ? "selected" : ""}
                      >
                        <td>
                          <input
                            type="checkbox"
                            aria-label={"Select " + l.name}
                            checked={selected.includes(l.id)}
                            onChange={() => set(toggle(selected, l.id))}
                          />
                        </td>
                        <td>
                          <Company lead={l} />
                        </td>
                        <td>
                          {l.contact || "—"}
                          <small>{l.email || "No email"}</small>
                        </td>
                        <td>
                          {enrichment ? (
                            last ? (
                              <>
                                <span>
                                  {titleCase(last.provider)} · {last.confidence}
                                  %
                                </span>
                                <small>
                                  {last.error
                                    ? "Needs review"
                                    : last.cached
                                      ? "Cached"
                                      : money(last.cost_usd)}
                                </small>
                              </>
                            ) : (
                              <span className="secondary">Not run</span>
                            )
                          ) : l.researched ? (
                            <span className="inline ok">
                              <Check size={15} />
                              Complete
                            </span>
                          ) : (
                            <Btn
                              kind="small"
                              disabled={busy}
                              onClick={() => run("research", [l.id])}
                            >
                              Research
                            </Btn>
                          )}
                        </td>
                        <td>
                          <a href={"#prospects/" + l.id + "/checks"}>
                            <Badge value={l.verification} />
                          </a>
                        </td>
                        <td>
                          {enrichment ? (
                            <div className="row gap-sm">
                              <Btn
                                kind="small"
                                disabled={busy}
                                onClick={() => run("enrich", [l.id])}
                              >
                                Enrich
                              </Btn>
                              <Btn
                                kind="small"
                                disabled={!l.email || busy}
                                onClick={() => run("verify", [l.id])}
                              >
                                Verify
                              </Btn>
                            </div>
                          ) : (
                            l.stage
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
          <div className="row spread">
            <span className="secondary">
              Showing {displayed.length} of {subset.length}
            </span>
            {subset.length > 20 && (
              <div className="actions">
                <Btn disabled={page === 0} onClick={() => setPage(page - 1)}>
                  Previous
                </Btn>
                <Btn
                  disabled={(page + 1) * 20 >= subset.length}
                  onClick={() => setPage(page + 1)}
                >
                  Next
                </Btn>
              </div>
            )}
          </div>
        </>
      )}
      {dialog === "import" && <Import close={close} />}
      {dialog === "new" && <Edit close={close} />}
      {list && (
        <Modal title="Add to list" close={() => setList(false)}>
          <form
            className="stack"
            onSubmit={async (e) => {
              const f = formData(e);
              if (
                await act("lists", { tag: f.tag, ids: selected }, "List saved.")
              ) {
                setList(false);
                reset();
              }
            }}
          >
            <Field label="New or existing list">
              <input name="tag" list="lists" maxLength={80} required />
            </Field>
            <datalist id="lists">
              {tags(data.lead).map((t) => (
                <option key={t}>{t}</option>
              ))}
            </datalist>
            <Submit>Add prospects</Submit>
          </form>
        </Modal>
      )}
    </>
  );
}
function Profile({ lead: l }: { lead: Prospect }) {
  const { data, run, busy, sub, act } = useApp();
  const [edit, setEdit] = useState<Contact | boolean>(false);
  const [suppress, setSuppress] = useState(false);
  const tab = sub || "research";
  const blocked = data.suppression.some((s) => s.email === l.email);
  const checks = data.verification.filter((v) => v.lead_id === l.id);
  const attempts = data.enrichment.filter((e) => e.lead_id === l.id);
  const drafts = data.draft.filter((d) => d.lead_id === l.id && !d.thread_id);
  const signals = data.signal.filter((s) => s.lead_id === l.id);
  const write = async () => {
    const result = await run("draft", [l.id]);
    if (result?.[0]) go("drafts/" + result[0].result.draft_id);
  };
  return (
    <>
      <div className="row spread wrap">
        <LinkBtn kind="muted small" href="#prospects" icon={ArrowLeft}>
          Prospects
        </LinkBtn>
        <div className="actions">
          <ReportButton lead={l} />
          <Btn icon={Pencil} onClick={() => setEdit(true)}>
            Edit
          </Btn>
          <Btn
            kind="primary"
            icon={FilePenLine}
            disabled={busy || blocked}
            onClick={write}
          >
            Create draft
          </Btn>
        </div>
      </div>
      <div className="profile-title">
        <Mark name={l.name} size={64} />
        <div>
          <h1 dir="auto">{l.name}</h1>
          <div className="actions">
            <Source url={l.website}>{l.domain}</Source>
            <span>
              {[
                l.industry,
                l.location || l.country,
                l.employees && l.employees + " employees",
              ]
                .filter(Boolean)
                .join(" · ")}
            </span>
          </div>
        </div>
        <Badge value={l.stage} />
      </div>
      <div className="profile-grid">
        <div className="stack spacious">
          <Tabs
            active={tab}
            select={(key) => go("prospects/" + l.id + "/" + key)}
            options={[
              ["research", "Research"],
              ["checks", "Contact checks"],
              ["signals", "Signals · " + signals.length],
              ["drafts", "Drafts · " + drafts.length],
            ]}
          />
          {tab === "research" && (
            <>
              <section className="section-block stack">
                <div className="row spread">
                  <h2>Company brief</h2>
                  <Btn
                    icon={RefreshCw}
                    kind="small"
                    disabled={busy}
                    onClick={() => run("research", [l.id], { refresh: true })}
                  >
                    {l.researched ? "Refresh research" : "Run research"}
                  </Btn>
                </div>
                <p className="brief-copy">
                  {l.description ||
                    "Read permitted public pages to collect company information and potential contacts."}
                </p>
                {l.services.length > 0 && (
                  <div>
                    <div className="overline">Products & services</div>
                    <ul className="bullets">
                      {l.services.map((x, i) => (
                        <li key={i}>{x}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {l.positioning && l.positioning !== l.services[0] && (
                  <div>
                    <div className="overline">Positioning</div>
                    <p className="quiet">{l.positioning}</p>
                  </div>
                )}
                {l.researched > 0 && (
                  <div className="row spread wrap">
                    <small>Researched {fmt(l.researched)}</small>
                    <small>{l.confidence}% extraction confidence</small>
                  </div>
                )}
                {l.score !== null && (
                  <details>
                    <summary>Estimated fit · {l.score}/100</summary>
                    <ul className="bullets">
                      {l.reasons.map((v, i) => (
                        <li key={i}>{v}</li>
                      ))}
                    </ul>
                  </details>
                )}
              </section>
              <section className="section-block stack">
                <h2>Source material</h2>
                {l.source && (
                  <div className="row wrap">
                    <span className="secondary">Original source</span>
                    <Source url={l.source} />
                  </div>
                )}
                {l.sources.map((source, i) => (
                  <div className="source-entry" key={i}>
                    <BookOpen size={17} />
                    <div>
                      <Source url={source.url}>
                        {source.title || source.url}
                      </Source>
                      <p dir="auto" className="quiet">
                        {source.excerpt}
                      </p>
                    </div>
                  </div>
                ))}
                {!!Object.keys(l.provenance).length && (
                  <details>
                    <summary>Field history</summary>
                    {Object.entries(l.provenance).map(([field, value]) => (
                      <div className="row spread wrap" key={field}>
                        <strong>{titleCase(field)}</strong>
                        <Source url={value} />
                      </div>
                    ))}
                  </details>
                )}
                {!l.source && !l.sources.length && (
                  <p className="quiet">No public sources collected.</p>
                )}
              </section>
            </>
          )}
          {tab === "checks" && (
            <>
              <section className="section-block stack">
                <h2>Verification history</h2>
                <p className="quiet">
                  DNS records alone cannot confirm a mailbox. A confirmed result
                  still cannot guarantee delivery.
                </p>
                {checks.map((v) => (
                  <div key={v.id} className="r-note stack">
                    <div className="row spread wrap">
                      <span>{v.email}</span>
                      <Badge value={v.status} />
                    </div>
                    {Object.entries(v.checks).map(([k, val]) => (
                      <div key={k} className="row spread wrap">
                        <span>{k}</span>
                        <b>{String(val)}</b>
                      </div>
                    ))}
                    <small>
                      {v.reason} · {v.provider} · {fmt(v.created)}
                    </small>
                  </div>
                ))}
                {!checks.length && <span>No checks yet.</span>}
              </section>
              <section className="section-block stack">
                <h2>Enrichment attempts</h2>
                {attempts.map((a) => (
                  <div key={a.id} className="stack">
                    <div className="row spread wrap">
                      <strong>
                        {titleCase(a.provider)} · {a.confidence}%
                      </strong>
                      <small>
                        {a.cached ? "Cached" : money(a.cost_usd)} ·{" "}
                        {fmt(a.created)}
                      </small>
                    </div>
                    <p>{a.error || a.email || "No match"}</p>
                    <Source url={a.source} />
                  </div>
                ))}
                <Btn
                  icon={RefreshCw}
                  onClick={() => run("enrich", [l.id], { refresh: true })}
                  disabled={busy}
                >
                  Run waterfall without cache
                </Btn>
              </section>
            </>
          )}
          {tab === "signals" && (
            <section className="section-block stack">
              <h2>Attributed signals</h2>
              {signals.map((s) => (
                <div key={s.id}>
                  <Source url={s.url}>{s.title}</Source>
                  <p>
                    {s.kind} · {signalDate(s.published || s.observed)}
                  </p>
                </div>
              ))}
              <NextLink href={"#signals/" + l.id}>Add watch</NextLink>
            </section>
          )}
          {tab === "drafts" && (
            <section className="section-block stack">
              <h2>Drafts</h2>
              {drafts.map((d) => (
                <NextLink key={d.id} href={"#drafts/" + d.id}>
                  {d.subject} · {d.approved ? "Approved" : "Review"}
                </NextLink>
              ))}
              {!drafts.length && <p>No drafts yet.</p>}
            </section>
          )}
        </div>
        <aside className="section-block stack">
          <div className="row spread">
            <h2>Contact</h2>
            <Btn
              kind="small"
              icon={Sparkles}
              disabled={busy}
              onClick={() => run("enrich", [l.id])}
            >
              Enrich
            </Btn>
          </div>
          <div className="wraptext">
            <h3>{l.contact || "No contact selected"}</h3>
            <p className="secondary">{l.role}</p>
            <p>{l.email}</p>
          </div>
          <div className="row spread wrap">
            <Badge value={blocked ? "suppressed" : l.verification} />
            <Btn
              kind="small"
              icon={ShieldCheck}
              disabled={busy || !l.email || blocked}
              onClick={async () => {
                if (await run("verify", [l.id]))
                  go("prospects/" + l.id + "/checks");
              }}
            >
              Verify
            </Btn>
          </div>
          {l.contacts.length > 0 && (
            <details>
              <summary>Source contacts · {l.contacts.length}</summary>
              {l.contacts.map((c, i) => (
                <div className="candidate" key={i}>
                  <b>{c.name}</b>
                  <p>{c.email}</p>
                  <Source url={c.source} />
                  <Btn kind="small" onClick={() => setEdit(c)}>
                    Review contact
                  </Btn>
                </div>
              ))}
            </details>
          )}
          <div>
            <div className="overline">Basis for contact</div>
            <p className="quiet wraptext">
              {l.basis || "Add evidence before enrolling this person."}
            </p>
          </div>
          {!l.basis && <Btn onClick={() => setEdit(true)}>Record basis</Btn>}
          <div className="actions">
            {l.tags.map((t) => (
              <a
                key={t}
                className="r-tag"
                href={"#prospects/list/" + encodeURIComponent(t)}
              >
                {t}
              </a>
            ))}
          </div>
          {l.email && !blocked && (
            <Btn kind="danger small" onClick={() => setSuppress(true)}>
              Suppress address
            </Btn>
          )}
        </aside>
      </div>
      {edit && (
        <Edit
          lead={l}
          close={() => setEdit(false)}
          contact={typeof edit === "object" ? edit : undefined}
        />
      )}
      {suppress && (
        <Modal title="Suppress this address?" close={() => setSuppress(false)}>
          <p>
            Future campaign and reply sends to {l.email} will be blocked across
            this workspace.
          </p>
          <Btn
            kind="danger"
            onClick={async () => {
              if (
                await act(
                  "suppressions",
                  { email: l.email },
                  "Address suppressed.",
                )
              )
                setSuppress(false);
            }}
          >
            Confirm suppression
          </Btn>
        </Modal>
      )}
    </>
  );
}
