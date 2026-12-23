"use client";
import {
  cloneElement,
  isValidElement,
  createContext,
  useContext,
  useLayoutEffect,
  useId,
  useRef,
  type FormEvent,
  type ReactNode,
  type ButtonHTMLAttributes,
} from "react";
import {
  ArrowRight,
  Check,
  ChevronRight,
  CircleAlert,
  ExternalLink,
  LoaderCircle,
  MailOpen,
  X,
  type LucideIcon,
} from "lucide-react";
import type { State, Job, Prospect } from "./types";

export async function request<T>(
  path: string,
  body?: unknown,
  method?: string,
): Promise<T> {
  const wid = document.querySelector<HTMLElement>(".studio")?.dataset.wid;
  const res = await fetch("/api/" + path, {
    method: method ?? (body === undefined ? "GET" : "POST"),
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      "X-Reachly": "1",
      "Content-Type": "application/json",
      ...(wid ? { "X-Reachly-Workspace": wid } : {}),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    if (res.status === 401 && !["login", "register"].includes(path))
      window.dispatchEvent(new Event("reachly:logout"));
    const message = (await res.json().catch(() => null))?.detail;
    throw new Error(
      typeof message === "string"
        ? message
        : "Reachly could not complete this action. Check your server and try again.",
    );
  }
  return (await res.json()) as T;
}
export type Act = <T = Record<string, unknown>>(
  path: string,
  body?: unknown,
  success?: string,
  method?: string,
) => Promise<T | undefined>;
export type AppContext = {
  data: State;
  route: string;
  id: string;
  sub: string;
  act: Act;
  busy: boolean;
  refresh: () => Promise<void>;
  run: (
    op: string,
    ids: string[],
    extra?: object,
  ) => Promise<Job[] | undefined>;
  notify: (text: string, error?: boolean) => void;
  notice: { text: string; error: boolean } | null;
  logout: (create?: boolean) => void;
  sessionDesktop: boolean;
};
export const Ctx = createContext<AppContext | null>(null);
export function useApp() {
  const value = useContext(Ctx);
  if (!value) throw Error("Workspace unavailable");
  return value;
}
export const fmt = (seconds?: number, zone?: string) =>
  seconds
    ? new Intl.DateTimeFormat(undefined, {
        month: "short",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
        timeZone: zone,
      }).format(seconds * 1000)
    : "Never";
export const day = (seconds: number) =>
  new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(seconds * 1000);
export const money = (usd?: number | null) =>
  usd == null
    ? "Unpriced"
    : new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: "USD",
        maximumFractionDigits: 5,
      }).format(usd);
export const titleCase = (s = "") =>
  s.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
export const names = (a: Prospect[], id: string) => a.find((x) => x.id === id);
export const sortedLeads = (a: Prospect[]) =>
  [...a].sort((x, y) => x.name.localeCompare(y.name));
export const tags = (a: Prospect[]) =>
  Array.from(new Set(a.flatMap((l) => l.tags))).sort();
export const split = (s: string) =>
  s
    .split(",")
    .map((t) => t.trim())
    .filter(Boolean);
export function go(route: string) {
  window.location.hash = route;
}
export function formData(e: FormEvent<HTMLFormElement>) {
  e.preventDefault();
  return Object.fromEntries(new FormData(e.currentTarget).entries()) as Record<
    string,
    string
  >;
}
export function download(
  filename: string,
  data: string,
  type = "application/json",
) {
  const url = URL.createObjectURL(new Blob([data], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}
export function Btn({
  icon: Icon,
  kind = "",
  children,
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  icon?: LucideIcon;
  kind?: string;
}) {
  return (
    <button
      type="button"
      className={"r-btn " + kind + " " + className}
      {...props}
    >
      {Icon && <Icon size={16} aria-hidden />}
      {children}
    </button>
  );
}
export function LinkBtn({
  href,
  icon: Icon,
  children,
  kind = "",
  ...props
}: React.AnchorHTMLAttributes<HTMLAnchorElement> & {
  icon?: LucideIcon;
  kind?: string;
}) {
  return (
    <a className={"r-btn " + kind} href={href} {...props}>
      {Icon && <Icon size={16} aria-hidden />}
      {children}
    </a>
  );
}
export function PageHead({
  title,
  subtitle,
  children,
  kicker,
}: {
  title: string;
  subtitle?: ReactNode;
  children?: ReactNode;
  kicker?: string;
}) {
  return (
    <div className="page-heading">
      <div>
        {kicker && <span className="overline">{kicker}</span>}
        <h1>{title}</h1>
        {subtitle && <p>{subtitle}</p>}
      </div>
      <div className="actions">{children}</div>
    </div>
  );
}
export function Empty({
  icon: Icon = MailOpen,
  title,
  children,
  action,
}: {
  icon?: LucideIcon;
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="r-empty">
      <span>
        <Icon size={27} aria-hidden />
      </span>
      <h2>{title}</h2>
      <div>{children}</div>
      {action}
    </div>
  );
}
// Run close() before React removes the dialog so the browser can restore
// the invoker. Explicitly focus the preferred control after showModal().
export function useNativeDialog() {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const el = ref.current!;
    const opener = document.activeElement;
    el.showModal();
    el.querySelector<HTMLElement>("[data-initial-focus]")?.focus();
    return () => {
      el.close();
      if (
        opener instanceof HTMLElement &&
        opener.isConnected &&
        opener !== document.body
      )
        opener.focus({ preventScroll: true });
    };
  }, []);
  return ref;
}
export function Modal({
  title,
  children,
  close,
  wide = false,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
  wide?: boolean;
}) {
  const dialog = useNativeDialog();
  const ctx = useContext(Ctx);
  return (
    <dialog
      aria-label={title}
      ref={dialog}
      className={"r-dialog" + (wide ? " wide" : "")}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
    >
      <div className="row spread">
        <h2>{title}</h2>
        <Btn icon={X} aria-label="Close" kind="icon muted" onClick={close} />
      </div>
      {children}
      {ctx?.notice?.error && (
        <p className="error-note" role="alert">
          {ctx.notice.text}
        </p>
      )}
    </dialog>
  );
}
export function Badge({
  value,
  children,
}: {
  value: string;
  children?: ReactNode;
}) {
  const key = value.toLowerCase();
  const color = [
    "approved",
    "confirmed",
    "running",
    "done",
    "meeting",
    "sent",
    "replied",
    "connected",
    "won",
    "accepted",
  ].includes(key)
    ? "green"
    : [
          "invalid",
          "failed",
          "bounce",
          "opt-out",
          "stopped",
          "suppressed",
          "uncertain",
        ].includes(key)
      ? "red"
      : [
            "pending",
            "waiting",
            "review",
            "unknown",
            "risky",
            "paused",
            "skipped",
            "unchecked",
          ].includes(key)
        ? "amber"
        : [
              "contacted",
              "qualified",
              "queued",
              "draft",
              "research",
              "new",
              "open",
              "received",
            ].includes(key)
          ? "blue"
          : "gray";
  return (
    <span className={"r-badge " + color}>
      <i />
      {children ?? titleCase(value)}
    </span>
  );
}
export function Field({
  label,
  hint,
  children,
  className = "",
}: {
  label: string;
  hint?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  const id = useId();
  const field =
    hint && isValidElement<{ "aria-describedby"?: string }>(children)
      ? cloneElement(children, { "aria-describedby": id })
      : children;
  return (
    <div className={"r-field " + className}>
      <label>
        <span>{label}</span>
        {field}
      </label>
      {hint && <small id={id}>{hint}</small>}
    </div>
  );
}
export function Submit({
  children,
  icon = ArrowRight,
  disabled = false,
  kind = "primary",
}: {
  children: ReactNode;
  icon?: LucideIcon;
  disabled?: boolean;
  kind?: string;
}) {
  const ctx = useContext(Ctx);
  return (
    <Btn
      type="submit"
      kind={kind}
      icon={ctx?.busy ? LoaderCircle : icon}
      disabled={ctx?.busy || disabled}
    >
      {children}
    </Btn>
  );
}
export function Source({
  url,
  children,
}: {
  url?: string;
  children?: ReactNode;
}) {
  if (!url) return null;
  let parsed: URL | undefined;
  try {
    parsed = new URL(url);
  } catch {
    parsed = undefined;
  }
  if (
    !parsed ||
    !["http:", "https:"].includes(parsed.protocol) ||
    parsed.username ||
    parsed.password ||
    parsed.hostname.endsWith(".example")
  )
    return <span className="wraptext">{children || url}</span>;
  return (
    <a
      className="text-link inline wraptext"
      href={parsed.href}
      rel="noopener noreferrer"
      target="_blank"
    >
      {children || parsed.hostname}
      <ExternalLink size={12} aria-hidden />
    </a>
  );
}
export function Mark({ name, size = 32 }: { name: string; size?: number }) {
  const hash = Array.from(name).reduce((n, c) => n + c.charCodeAt(0), 0);
  const letters = name
    .split(/\s+/)
    .filter((s) => s !== "&")
    .slice(0, 2)
    .map((s) => s[0])
    .join("");
  return (
    <span
      aria-hidden
      className={"co-mark c" + (hash % 7)}
      style={{
        width: size,
        height: size,
        fontSize: Math.max(11, size * 0.36),
        borderRadius: Math.round(size * 0.28),
      }}
    >
      {letters.toUpperCase()}
    </span>
  );
}
export function Company({
  lead,
  detail = true,
}: {
  lead: Prospect;
  detail?: boolean;
}) {
  return (
    <a className="r-company" href={"#prospects/" + lead.id}>
      <Mark name={lead.name} />
      <span>
        <strong>{lead.name}</strong>
        {detail && <small>{lead.domain}</small>}
      </span>
    </a>
  );
}
export function StatusLine({
  ok,
  children,
}: {
  ok: boolean;
  children: ReactNode;
}) {
  const Icon = ok ? Check : CircleAlert;
  return (
    <div className="row gap-sm">
      <Icon size={16} className={ok ? "ok" : "warn"} aria-hidden />
      {children}
    </div>
  );
}
export function Tabs({
  options,
  active,
  select,
  label = "Views",
}: {
  options: [string, string][];
  active: string;
  select: (v: string) => void;
  label?: string;
}) {
  return (
    <div role="group" aria-label={label} className="r-tabs">
      {options.map(([key, text]) => (
        <button
          key={key}
          aria-pressed={key === active}
          onClick={() => select(key)}
        >
          {text}
        </button>
      ))}
    </div>
  );
}
export function NextLink({
  href,
  children,
}: {
  href: string;
  children: ReactNode;
}) {
  return (
    <a className="text-link inline" href={href}>
      {children}
      <ChevronRight size={14} aria-hidden />
    </a>
  );
}
export function Plane({ className = "" }: { className?: string }) {
  return (
    <svg
      className={"r-flight " + className}
      aria-hidden="true"
      viewBox="0 0 540 230"
      fill="none"
    >
      <path
        d="M-20 158C70 120 160 235 213 150C253 85 161 55 150 112C137 182 270 204 363 109"
        stroke="white"
        opacity=".86"
        strokeDasharray="6 8"
        strokeWidth="2"
        strokeLinecap="round"
      />
      <g className="paper">
        <path d="M266 67 502 19 378 109Z" fill="#fff" />
        <path d="M378 109 502 19 363 167Z" fill="#7FB2F1" />
        <path d="M363 167 390 123 502 19Z" fill="#2366BB" />
        <path d="M390 123 502 19 453 180Z" fill="#F4F9FF" />
        <path d="M390 123 502 19 435 141Z" fill="#D9EBFF" />
        <path d="M266 67 502 19 348 97Z" fill="#E7F3FF" />
      </g>
    </svg>
  );
}
