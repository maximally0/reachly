"use client";
import { messages } from "@/lib/i18n";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";
import {
  Activity,
  ArrowLeft,
  ArrowRight,
  BookOpen,
  ChartNoAxesCombined,
  Check,
  ChevronRight,
  CircleAlert,
  ClipboardList,
  Compass,
  FilePenLine,
  Globe,
  Inbox,
  LayoutGrid,
  LoaderCircle,
  LogOut,
  Menu,
  Network,
  Search,
  Send,
  Settings2,
  ShieldCheck,
  Sparkles,
  UsersRound,
  X,
  Zap,
} from "lucide-react";
import Link from "next/link";
import { BrandLockup } from "@/components/brand";
import {
  Btn,
  Ctx,
  Field,
  LinkBtn,
  Modal,
  Plane,
  formData,
  go,
  request,
  titleCase,
  useApp,
  useNativeDialog,
  type Act,
} from "./core";
import type { State, Job, Session } from "./types";
import { Overview, ActivityView, Analytics } from "./overview";
import { Discover, Prospects, Enrichment } from "./prospects";
import { Drafts, Campaigns, InboxView } from "./outreach";
import { Signals, Flows } from "./automation";
import { SettingsView } from "./settings";

const { entry: entryCopy, navigation, sections } = messages;
const nav = [
  {
    path: "overview",
    label: navigation.overview,
    icon: LayoutGrid,
    view: Overview,
  },
  {
    path: "discover",
    label: navigation.discover,
    icon: Compass,
    view: Discover,
    group: sections.prospecting,
  },
  {
    path: "prospects",
    label: navigation.prospects,
    icon: UsersRound,
    view: Prospects,
  },
  {
    path: "enrichment",
    label: navigation.enrichment,
    icon: ShieldCheck,
    view: Enrichment,
  },
  { path: "signals", label: navigation.signals, icon: Zap, view: Signals },
  {
    path: "drafts",
    label: navigation.drafts,
    icon: FilePenLine,
    view: Drafts,
    group: sections.outreach,
  },
  {
    path: "campaigns",
    label: navigation.campaigns,
    icon: Send,
    view: Campaigns,
  },
  { path: "inbox", label: navigation.inbox, icon: Inbox, view: InboxView },
  {
    path: "workflows",
    label: navigation.workflows,
    icon: Network,
    view: Flows,
    group: sections.workspace,
  },
  {
    path: "analytics",
    label: navigation.analytics,
    icon: ChartNoAxesCombined,
    view: Analytics,
  },
  {
    path: "activity",
    label: navigation.activity,
    icon: Activity,
    view: ActivityView,
  },
  {
    path: "settings",
    label: navigation.settings,
    icon: Settings2,
    view: SettingsView,
  },
];
const textError = (e: unknown) =>
  e instanceof Error ? e.message : "Something went wrong. Try again.";
async function waitForJob(id: string) {
  for (let i = 0; i < 100; i++) {
    await new Promise((r) => setTimeout(r, i < 5 ? 400 : 1500));
    const job = await request<Job>("jobs/" + id);
    if (!["running", "queued", "sending"].includes(job.status)) {
      if (job.status !== "done")
        throw Error(job.error || "Open Activity for details.");
      return job;
    }
    // A retry deadline is relative to the worker update, independent of the device clock.
    if (job.status === "queued" && job.due > job.updated + 10)
      throw Error("This task is scheduled. Follow it in Activity.");
  }
  throw Error("Still working. Open Activity to check the result.");
}

export function Workspace() {
  const [data, setData] = useState<State | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [busy, setBusy] = useState(false),
    [location, setLocation] = useState("overview");
  const [welcome, setWelcome] = useState("welcome");
  const [notice, setNotice] = useState<{ text: string; error: boolean } | null>(
    null,
  );
  const pending = useRef(false),
    seq = useRef(0);
  const channel = useRef<BroadcastChannel | null>(null);
  const signedOut = useRef(false);
  const notify = useCallback(
    (text: string, error = false) => setNotice({ text, error }),
    [],
  );
  const refresh = useCallback(async () => {
    if (signedOut.current) return;
    const tag = ++seq.current;
    const next = await request<State>("state");
    if (seq.current === tag) {
      setData(next);
    }
  }, []);
  useEffect(() => {
    function leave() {
      signedOut.current = true;
      seq.current++;
      setData(null);
      setWelcome("login");
      setBusy(false);
    }
    function navigate() {
      const path = window.location.hash.slice(1);
      if (path === "main") {
        document.getElementById("main")?.focus();
        return;
      }
      setLocation(path || "overview");
      const page = nav.find((n) => n.path === path.split("/")[0]);
      document.title = (page?.label || "Workspace") + " · Reachly";
    }
    navigate();
    if (typeof BroadcastChannel !== "undefined") {
      const bus = new BroadcastChannel("reachly-session");
      channel.current = bus;
      bus.onmessage = (event) => {
        if (event.data !== "changed") return;
        leave();
        notify(
          "Your session changed in another tab. Sign in again or reload this page.",
          true,
        );
      };
    }
    const resume = (event: PageTransitionEvent) => {
      if (event.persisted) window.location.reload();
    };
    window.addEventListener("pageshow", resume);
    window.addEventListener("hashchange", navigate);
    window.addEventListener("reachly:logout", leave);
    let ignore = false;
    request<Session>("session")
      .then(async (info) => {
        if (ignore) return;
        if (info.authenticated) await refresh();
        setSession(info);
      })
      .catch(() => {
        if (!ignore) {
          setSession({
            authenticated: false,
            remote: false,
            setup_required: false,
            desktop: false,
          });
          notify(
            "Could not reach the server. Check that Reachly is running, then reload.",
            true,
          );
        }
      });
    return () => {
      ignore = true;
      channel.current?.close();
      channel.current = null;
      window.removeEventListener("pageshow", resume);
      window.removeEventListener("hashchange", navigate);
      window.removeEventListener("reachly:logout", leave);
    };
  }, [refresh, notify]);
  useEffect(() => {
    if (!notice || notice.error) return;
    const timer = setTimeout(() => setNotice(null), 4100);
    return () => clearTimeout(timer);
  }, [notice]);
  const active = data?.jobs.some(
    (j) =>
      j.status === "running" ||
      j.status === "sending" ||
      (j.status === "queued" && j.due <= data.server_time + 5),
  );
  const wid = data?.workspace.id;
  useEffect(() => {
    if (!wid) return;
    const update = () => {
      if (
        (active || document.visibilityState === "visible") &&
        !pending.current
      )
        refresh().catch(() => {
          if (!signedOut.current)
            notify("Connection interrupted. Retrying…", true);
        });
    };
    // The worker checks its queue every half second. Catch quick jobs on the
    // next pass, then back off for longer network requests.
    const quick = active ? setTimeout(update, 540) : undefined;
    const interval = setInterval(update, active ? 2400 : 20000);
    document.addEventListener("visibilitychange", update);
    return () => {
      clearInterval(interval);
      clearTimeout(quick);
      document.removeEventListener("visibilitychange", update);
    };
  }, [wid, active, refresh, notify]);
  const act: Act = async <T,>(
    path: string,
    body?: unknown,
    success?: string,
    method?: string,
  ) => {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setNotice(null);
    try {
      const res = await request<T>(path, body, method);
      if (
        [
          "login",
          "register",
          "demo",
          "logout",
          "passphrase",
          "delete",
        ].includes(path)
      ) {
        signedOut.current = ["logout", "delete"].includes(path);
        channel.current?.postMessage("changed");
      }
      if (path === "logout") {
        seq.current++;
        setData(null);
        return res;
      }
      if (path === "delete") {
        seq.current++;
        setData(null);
        setWelcome("welcome");
        go("overview");
        return res;
      }
      if (
        ["login", "demo", "register"].includes(path) &&
        location === "overview"
      )
        go("overview");
      await refresh();
      if (success) notify(success);
      return res;
    } catch (e) {
      notify(textError(e), true);
    } finally {
      pending.current = false;
      setBusy(false);
    }
  };
  async function run(op: string, ids: string[], extra = {}) {
    if (!ids.length) return;
    const res = await act<{ jobs: string[] }>("run/" + op, { ids, ...extra });
    if (!res) return;
    if (ids.length > 5) {
      notify(ids.length + " tasks queued. Follow them in Activity.");
      return [];
    }
    setBusy(true);
    pending.current = true;
    try {
      const result = await Promise.all(res.jobs.map(waitForJob));
      await refresh();
      const j = result[0]?.result;
      notify(
        ids.length > 1
          ? "Updated " + ids.length + " prospects."
          : op === "enrich"
            ? j?.applied
              ? "Contact added. Verify before sending."
              : j?.matched
                ? "Candidate saved for review."
                : "No matching contact found."
            : op === "verify"
              ? "Verification · " + titleCase(j.status)
              : op === "draft"
                ? "Draft ready for review."
                : "Research updated.",
      );
      return result;
    } catch (e) {
      notify(textError(e), true);
      await refresh().catch(() => {});
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }
  const logout = async (create = false) => {
    if (await act("logout", {})) {
      setWelcome(create ? "register" : "welcome");
      go("overview");
    }
  };
  const [route, id = "", sub = ""] = location.split("/");
  if (!session)
    return (
      <main id="main" className="app-loading">
        <BrandLockup />
        <LoaderCircle className="spin" aria-hidden />
        <span role="status" className="sr-only">
          Opening Reachly
        </span>
      </main>
    );
  if (!data)
    return (
      <Welcome
        act={act}
        busy={busy}
        error={notice?.error ? notice.text : ""}
        session={session}
        first={welcome}
        dismiss={() => setNotice(null)}
        key={welcome}
      />
    );
  return (
    <Ctx.Provider
      value={{
        data,
        route,
        id,
        sub,
        act,
        busy,
        refresh,
        run,
        notify,
        notice,
        logout,
        sessionDesktop: session.desktop,
      }}
    >
      <Shell key={data.workspace.id} dismiss={() => setNotice(null)} />
    </Ctx.Provider>
  );
}

function Welcome({
  act,
  busy,
  error,
  session,
  first,
  dismiss,
}: {
  dismiss: () => void;
  act: Act;
  busy: boolean;
  error: string;
  session: Session;
  first: string;
}) {
  const [screen, setScreen] = useState(first),
    [slug, setSlug] = useState(""),
    [custom, setCustom] = useState(false);
  const set = (next: string) => {
    dismiss();
    setScreen(next);
  };
  const login = screen === "login";
  const handle = (e: FormEvent<HTMLFormElement>) => {
    const fields = formData(e);
    void act(screen, fields);
  };
  return (
    <main id="main" className="reach welcome">
      <section className="welcome-art">
        <Link href="/" className="r-brand">
          <BrandLockup iconSize={18} />
        </Link>
        <Plane />
        <div className="welcome-words">
          <h2>
            Your outbound
            <br />
            engine.
          </h2>
          <p>{entryCopy.tagline}</p>
        </div>
      </section>
      <section className="welcome-form">
        <div className="welcome-center">
          {screen === "welcome" ? (
            <>
              <span className="overline">
                <span className="green-dot" />{" "}
                {session.desktop
                  ? entryCopy.desktop
                  : session.remote
                    ? entryCopy.privateHost
                    : entryCopy.local}
              </span>
              <h1>{entryCopy.title}</h1>
              <p>
                {session.demo_enabled === false
                  ? entryCopy.privateIntroduction
                  : entryCopy.introduction}
              </p>
              <div className="stack">
                {session.demo_enabled !== false && (
                  <button
                    disabled={busy}
                    className="welcome-choice primary"
                    onClick={() => act("demo", {})}
                  >
                    <span>
                      <Sparkles size={23} />
                    </span>
                    <span>
                      <strong>{entryCopy.demo}</strong>
                      <small>{entryCopy.demoHint}</small>
                    </span>
                    <ArrowRight size={20} />
                  </button>
                )}
                <button
                  disabled={busy}
                  className="welcome-choice"
                  onClick={() => set("register")}
                >
                  <span>
                    <UsersRound size={23} />
                  </span>
                  <span>
                    <strong>{entryCopy.create}</strong>
                    <small>{entryCopy.createHint}</small>
                  </span>
                  <ChevronRight size={20} />
                </button>
              </div>
              <div className="row middle">
                {entryCopy.already}{" "}
                <button className="text-link" onClick={() => set("login")}>
                  {entryCopy.signIn}
                </button>
              </div>
            </>
          ) : (
            <>
              <Btn
                icon={ArrowLeft}
                kind="muted small"
                onClick={() => set("welcome")}
              >
                {entryCopy.back}
              </Btn>
              <h1>{login ? entryCopy.welcomeBack : entryCopy.newOwner}</h1>
              <p>{login ? entryCopy.signInHint : entryCopy.privateHint}</p>
              <form className="stack" onSubmit={handle}>
                {!login && (
                  <Field label={entryCopy.name}>
                    <input
                      name="name"
                      required
                      maxLength={80}
                      placeholder="Northstar Studio"
                      onChange={(e) => {
                        if (!custom)
                          setSlug(
                            e.target.value
                              .toLowerCase()
                              .replace(/[^a-z0-9]+/g, "-")
                              .replace(/^-|-$/g, "")
                              .slice(0, 46),
                          );
                      }}
                    />
                  </Field>
                )}
                <Field
                  label={entryCopy.identifier}
                  hint={!login ? entryCopy.idHint : null}
                >
                  <input
                    autoComplete="username"
                    required
                    pattern="[a-z0-9][a-z0-9\-]{1,45}"
                    maxLength={46}
                    name="slug"
                    value={slug}
                    onChange={(e) => {
                      setCustom(true);
                      setSlug(e.target.value.toLowerCase());
                    }}
                    placeholder="northstar"
                  />
                </Field>
                <Field
                  label={entryCopy.passphrase}
                  hint={!login ? entryCopy.passwordHint : null}
                >
                  <input
                    type="password"
                    required
                    name="password"
                    minLength={12}
                    maxLength={256}
                    autoComplete={login ? "current-password" : "new-password"}
                  />
                </Field>
                {!login && session.setup_required && (
                  <Field label={entryCopy.setupCode}>
                    <input
                      type="password"
                      autoComplete="off"
                      required
                      name="setup_code"
                    />
                  </Field>
                )}
                {!login && (
                  <Field label={entryCopy.who}>
                    <input
                      name="icp"
                      placeholder="e.g. Independent design studios in Berlin"
                      maxLength={1000}
                    />
                  </Field>
                )}
                <Btn
                  kind="primary large"
                  type="submit"
                  disabled={busy}
                  icon={busy ? LoaderCircle : ArrowRight}
                >
                  {login ? entryCopy.signIn : entryCopy.register}
                </Btn>
              </form>
            </>
          )}
          {error && (
            <div role="alert" className="error-note">
              {error}
              {error.toLowerCase().includes("reload") && (
                <button
                  type="button"
                  className="text-link"
                  onClick={() => window.location.reload()}
                >
                  {" "}
                  Reload
                </button>
              )}
            </div>
          )}
          <div className="welcome-help">
            <a href="/docs/#desktop">Desktop</a>
            <a href="/docs/#self-hosting">Self-hosting</a>
            <a href="/docs/">Help center</a>
          </div>
        </div>
      </section>
    </main>
  );
}

function Navigation({ close }: { close?: () => void }) {
  const { data, route, logout } = useApp();
  const demo = data.workspace.demo;
  return (
    <>
      <div className="row spread">
        <a href="#overview" className="r-brand" onClick={close}>
          <BrandLockup iconSize={17} />
        </a>
        {close && (
          <Btn
            icon={X}
            kind="icon muted"
            aria-label="Close navigation"
            onClick={close}
          />
        )}
      </div>
      <nav className="sidenav" aria-label="Workspace">
        {nav.map((n) => {
          const badge =
            n.path === "inbox"
              ? data.thread.filter((t) => t.status === "Open").length
              : n.path === "drafts"
                ? data.draft.filter((d) => !d.approved && !d.thread_id).length
                : 0;
          return (
            <div key={n.path}>
              {n.group && <div className="navgroup">{n.group}</div>}
              <a
                href={"#" + n.path}
                aria-current={n.path === route ? "page" : undefined}
                onClick={close}
              >
                <n.icon size={17} strokeWidth={1.8} aria-hidden />
                {n.label}
                {badge > 0 && <span>{badge}</span>}
              </a>
            </div>
          );
        })}
      </nav>
      <div className="side-bottom">
        <a href="/docs/" className="r-help" target="_blank" rel="noopener">
          <BookOpen size={16} />
          Help center
        </a>
        <div className="workspace-id">
          <div aria-hidden>{data.workspace.settings.name[0].toUpperCase()}</div>
          <a href="#settings" onClick={close}>
            <b>{data.workspace.settings.name}</b>
            <small>{demo ? "Demo workspace" : data.workspace.slug}</small>
          </a>
          <Btn
            kind="muted icon"
            aria-label={demo ? "Exit demo" : "Sign out"}
            title={demo ? "Exit demo" : "Sign out"}
            icon={LogOut}
            onClick={() => logout()}
          />
        </div>
      </div>
    </>
  );
}

function Shell({ dismiss }: { dismiss: () => void }) {
  const { data, route, id, sub, notice, busy, logout } = useApp();
  const [mode, set] = useState("");
  const entry = nav.find((n) => n.path === route) ?? nav[0];
  const main = useRef<HTMLElement>(null);
  useEffect(() => {
    // Focus the newly mounted view, after closing the previous route's dialog.
    if (!document.querySelector("dialog[open]")) {
      main.current?.focus({ preventScroll: true });
      window.scrollTo({ top: 0, behavior: "instant" });
    }
  }, [route, id, sub]);
  useEffect(() => {
    const hotkey = (e: KeyboardEvent) => {
      if (document.querySelector("dialog[open]")) return;
      if (e.key.toLowerCase() === "k" && (e.ctrlKey || e.metaKey)) {
        e.preventDefault();
        set("find");
      }
    };
    window.addEventListener("keydown", hotkey);
    return () => window.removeEventListener("keydown", hotkey);
  }, []);
  return (
    <div
      className="reach studio"
      data-wid={data.workspace.id}
      data-demo={data.workspace.demo}
    >
      <aside className="sidebar">
        <Navigation />
      </aside>
      {mode === "menu" && <MobileNav close={() => set("")} />}
      {mode === "find" && <Find close={() => set("")} />}
      <div className="content">
        <header className="appbar">
          <Btn
            icon={Menu}
            kind="muted icon small-only"
            aria-label="Open navigation"
            onClick={() => set("menu")}
          />
          <div className="crumbs">
            <entry.icon size={16} aria-hidden />
            <span>{entry.label}</span>
          </div>
          <div className="row header-tools">
            <Btn
              kind="quickfind"
              icon={Search}
              aria-label="Search"
              aria-keyshortcuts="Control+k Meta+k"
              onClick={() => set("find")}
            >
              <span>Search</span>
              <kbd aria-hidden="true" />
            </Btn>
            {data.workspace.demo ? (
              <>
                <span
                  className="demo-flag"
                  title="Sample data only. External calls and delivery are disabled."
                >
                  <span />
                  Demo
                </span>
                <Btn kind="primary compact" onClick={() => logout(true)}>
                  Create workspace
                </Btn>
              </>
            ) : (
              <LinkBtn
                href="#activity"
                icon={ClipboardList}
                kind="muted compact"
              >
                Jobs
              </LinkBtn>
            )}
          </div>
          {busy && (
            <div className="busy-line" role="status" aria-label="Working" />
          )}
        </header>
        <main
          id="main"
          ref={main}
          aria-label={entry.label}
          tabIndex={-1}
          className={"surface view-" + entry.path}
          key={entry.path + "/" + id + (route === "workflows" ? sub : "")}
        >
          <entry.view />
        </main>
      </div>
      {notice && (
        <div
          role={notice.error ? "alert" : "status"}
          className={"toast" + (notice.error ? " error" : "")}
        >
          {notice.error ? <CircleAlert size={18} /> : <Check size={18} />}
          <span>{notice.text}</span>
          {notice.error && (
            <button
              type="button"
              className="dismiss"
              aria-label="Dismiss error"
              onClick={dismiss}
            >
              <X size={18} />
            </button>
          )}
        </div>
      )}
    </div>
  );
}
function MobileNav({ close }: { close: () => void }) {
  const ref = useNativeDialog();
  return (
    <dialog
      ref={ref}
      className="sidebar mobile"
      onCancel={close}
      aria-label="Workspace navigation"
    >
      <Navigation close={close} />
    </dialog>
  );
}
function Find({ close }: { close: () => void }) {
  const { data } = useApp(),
    [q, setQ] = useState("");
  const all = [
    ...nav.map((n) => ({ text: n.label, icon: n.icon, href: n.path })),
    ...data.lead.map((l) => ({
      text: l.name + " · " + l.domain + " " + l.contact + " " + l.email,
      icon: Globe,
      href: "prospects/" + l.id,
    })),
    ...data.campaign.map((c) => ({
      text: c.name,
      icon: Send,
      href: "campaigns/" + c.id,
    })),
  ];
  const filtered = all
    .filter((i) => i.text.toLowerCase().includes(q.trim().toLowerCase()))
    .slice(0, 12);
  return (
    <Modal title="Search workspace" close={close}>
      <input
        data-initial-focus
        type="search"
        aria-label="Search pages, contacts and campaigns"
        placeholder="Page, company, email or campaign"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && filtered[0] && !e.nativeEvent.isComposing) {
            e.preventDefault();
            go(filtered[0].href);
            close();
          }
        }}
      />
      <div className="finder">
        {filtered.map((x) => (
          <a key={x.href} href={"#" + x.href} onClick={close}>
            <x.icon size={16} />
            {x.text}
          </a>
        ))}
        {!filtered.length && <p>No matches. Try a company or page name.</p>}
      </div>
    </Modal>
  );
}
