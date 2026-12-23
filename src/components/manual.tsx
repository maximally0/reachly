"use client";
import Image from "next/image";
import Link from "next/link";

import { useEffect, useState } from "react";
import {
  ArrowRight,
  ArrowLeft,
  ArrowUpRight,
  BookOpen,
  BriefcaseBusiness,
  Check,
  ChevronRight,
  Clipboard,
  Coffee,
  Download,
  Handshake,
  Laptop,
  Menu,
  Scale,
  Search,
  ScrollText,
  UserSearch,
  X,
  Zap,
} from "lucide-react";
import { BrandLockup } from "./brand";
import { guides } from "@/lib/guide";
import { templates } from "@/lib/templates";
import { Plane } from "@/workspace/core";

function LibraryHeader({ gallery = false }: { gallery?: boolean }) {
  return (
    <header className="library-header">
      <Link
        href="/"
        prefetch={false}
        aria-label="Reachly home"
        className="lib-logo"
      >
        <BrandLockup iconSize={17} />
      </Link>
      <nav aria-label="Resources">
        <a href="/docs/" aria-current={!gallery ? "page" : undefined}>
          Docs
        </a>
        <a href="/gallery/" aria-current={gallery ? "page" : undefined}>
          Templates
        </a>
        <a className="lib-action" href="/app/">
          Open Reachly <ArrowUpRight size={15} />
        </a>
      </nav>
    </header>
  );
}

const icons = [
  Laptop,
  BriefcaseBusiness,
  UserSearch,
  Scale,
  ScrollText,
  Zap,
  Coffee,
  Handshake,
];
export function Gallery() {
  const [q, set] = useState("");
  const shown = templates.filter((item) =>
    (
      item.definition.name +
      " " +
      item.description +
      " " +
      item.definition.query
    )
      .toLowerCase()
      .includes(q.toLowerCase()),
  );
  return (
    <div className="library">
      <LibraryHeader gallery />
      <main id="main" className="gallery">
        <div className="gallery-cover">
          <div>
            <span>Community templates</span>
            <h1>Workflow gallery</h1>
            <p>
              Take a starting sequence, customize it and preview the work before
              you run it.
            </p>
          </div>
          <Plane />
        </div>
        <div className="gallery-search">
          <h2>
            {shown.length} {shown.length === 1 ? "workflow" : "workflows"}
          </h2>
          <label className="lib-filter">
            <Search size={17} />
            <input
              aria-label="Search templates"
              type="search"
              value={q}
              onChange={(e) => set(e.target.value)}
              placeholder="Find your industry"
            />
          </label>
        </div>
        <div className="gallery-grid">
          {shown.map((item) => {
            const Icon = icons[templates.indexOf(item)] ?? BookOpen,
              f = item.definition;
            return (
              <article key={item.slug}>
                <div>
                  <span className="lib-glyph">
                    <Icon size={22} />
                  </span>
                  <small>
                    {f.nodes.length} {f.nodes.length === 1 ? "step" : "steps"}
                  </small>
                </div>
                <h2>{f.name}</h2>
                <p>{item.description}</p>
                <div className="gallery-flow">
                  {f.nodes.slice(0, 4).map((n, i) => (
                    <span key={i}>
                      {n.op}
                      {i < f.nodes.length - 1 && <ChevronRight size={13} />}
                    </span>
                  ))}
                  {f.nodes.length > 4 && <span>+{f.nodes.length - 4}</span>}
                </div>
                <div className="gallery-actions">
                  <a href={"/app/#workflows/template/" + item.slug}>
                    Use workflow <ArrowRight size={15} />
                  </a>
                  <a
                    href={"/templates/" + item.slug + ".json"}
                    download
                    aria-label={"JSON for " + f.name}
                  >
                    <Download size={15} />
                    JSON
                  </a>
                </div>
              </article>
            );
          })}
        </div>
        {!shown.length && <p>No matches. Try a different industry.</p>}
        <p className="lib-foot">
          Templates contain settings only. Schedules are off by default.{" "}
          <a href="/docs/#workflows">Learn about workflows</a>
        </p>
      </main>
    </div>
  );
}
function Snippet({ text }: { text: string }) {
  const [copied, set] = useState("");
  return (
    <div className="snippet">
      <pre>
        <code>{text}</code>
      </pre>
      <button
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(text);
            set("Copied");
          } catch {
            set("Select the text to copy");
          }
          setTimeout(() => set(""), 2600);
        }}
      >
        {copied ? <Check size={15} /> : <Clipboard size={15} />}
        {copied || "Copy"}
      </button>
    </div>
  );
}
export function Manual() {
  const [active, select] = useState("introduction");
  const [q, set] = useState(""),
    [open, show] = useState(false);
  useEffect(() => {
    const change = () => {
      const key = window.location.hash.slice(1);
      if (key === "main") return;
      select(key || "introduction");
      show(false);
      set("");
      const page = guides.find((p) => p.id === key);
      document.title = (page?.title || "Documentation") + " · Reachly";
      window.scrollTo({ top: 0, behavior: "instant" });
    };
    change();
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  const page = guides.find((p) => p.id === active) || guides[0];
  const index = guides.indexOf(page);
  const shown = guides.filter((p) =>
    (
      p.title +
      " " +
      p.intro +
      " " +
      p.sections.map((s) => s.heading + " " + s.copy).join(" ")
    )
      .toLowerCase()
      .includes(q.toLowerCase()),
  );
  return (
    <div className="library">
      <LibraryHeader />
      <div className="manual-layout">
        <button
          className="manual-menu"
          aria-expanded={open}
          onClick={() => show(!open)}
        >
          {open ? <X size={18} /> : <Menu size={18} />}{" "}
          {open ? "Close guide list" : "Browse guides"}
        </button>
        <aside className={open ? "is-open" : ""}>
          <label className="lib-filter">
            <Search size={16} />
            <input
              type="search"
              aria-label="Search guides"
              placeholder="Search guides"
              value={q}
              onChange={(e) => set(e.target.value)}
            />
          </label>
          <nav aria-label="Guides">
            {[...new Set(shown.map((p) => p.group))].map((group) => (
              <div key={group}>
                <h2>{group}</h2>
                {shown
                  .filter((p) => p.group === group)
                  .map((p) => (
                    <a
                      key={p.id}
                      href={"#" + p.id}
                      aria-current={p.id === page.id ? "page" : undefined}
                      onClick={() => show(false)}
                    >
                      {p.title}
                    </a>
                  ))}
              </div>
            ))}
            {!shown.length && <p>No matching guides.</p>}
          </nav>
        </aside>
        <main id="main" className="manual-page" key={page.id}>
          <div className="guide-path">
            <BookOpen size={16} />
            Documentation
            <ChevronRight size={14} />
            {page.group}
          </div>
          <h1>{page.title}</h1>
          <p className="library-intro">{page.intro}</p>
          {page.image && (
            <figure>
              <Image
                src={"/screens/" + page.image + ".webp"}
                alt={"Reachly " + page.image + " in a sample workspace"}
                width={1440}
                height={960}
              />
              <figcaption>Demo workspace · Fictional records</figcaption>
            </figure>
          )}
          {page.id === "architecture" && (
            <div className="lib-diagram">
              <span>Browser · Desktop · CLI · MCP</span>
              <ArrowRight />
              <span>API</span>
              <ArrowRight />
              <span>Database</span>
              <ArrowRight />
              <span>Worker</span>
            </div>
          )}
          {page.sections.map((s) => (
            <section key={s.heading}>
              <h2>{s.heading}</h2>
              <p>{s.copy}</p>
              {s.command && <Snippet text={s.command} />}
              {s.href && (
                <a href={s.href} className="guide-link">
                  {s.action} <ArrowRight size={15} />
                </a>
              )}
            </section>
          ))}
          <nav className="guide-nav" aria-label="Adjacent guides">
            {index > 0 ? (
              <a href={"#" + guides[index - 1].id}>
                <ArrowLeft size={15} />
                {guides[index - 1].title}
              </a>
            ) : (
              <span />
            )}
            {index < guides.length - 1 && (
              <a href={"#" + guides[index + 1].id}>
                {guides[index + 1].title}
                <ArrowRight size={15} />
              </a>
            )}
          </nav>
        </main>
      </div>
    </div>
  );
}
