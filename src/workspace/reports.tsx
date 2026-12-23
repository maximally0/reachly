"use client";
import { signalDate } from "@/lib/i18n";

import { useRef, useState } from "react";
import { createPortal, flushSync } from "react-dom";
import { Download, Printer, Send } from "lucide-react";
import {
  Btn,
  Modal,
  day,
  download,
  fmt,
  money,
  titleCase,
  useApp,
} from "./core";
import type { Campaign, Prospect, State } from "./types";

type Scope = { lead?: Prospect; campaign?: Campaign };
type Pair = [label: string, value: string | number];
type Group = { name: string; rows: Pair[]; note?: string };
type Summary = {
  kind: "company" | "campaign" | "analytics";
  title: string;
  subtitle: string;
  highlights: Pair[];
  groups: Group[];
  note: string;
};

export function totals(data: State) {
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

// Construct a small document from explicitly chosen fields. Never serialize
// workspace state or the surrounding application when exporting a report.
function redact(value: string) {
  return value.replace(/[^\s<>@]+@[^\s<>@]+/gu, "[address omitted]");
}
function reference(url: string) {
  try {
    const parsed = new URL(url);
    if (["http:", "https:"].includes(parsed.protocol))
      return redact(
        parsed.hostname + (parsed.pathname === "/" ? "" : parsed.pathname),
      );
  } catch {
    /* An imported source can be plain text. */
  }
  return "Source recorded in the workspace";
}
function summarize(data: State, { lead, campaign }: Scope): Summary {
  if (lead) {
    const signals = data.signal.filter((s) => s.lead_id === lead.id);
    const sources: Pair[] = lead.sources.map((s) => [
      redact(s.title || "Source"),
      reference(s.url),
    ]);
    if (!sources.length && lead.source)
      sources.push(["Original source", reference(lead.source)]);
    const groups: Group[] = [
      {
        name: "Company brief",
        rows: [
          ["Sector", redact(lead.industry || "Unspecified")],
          [
            "Location",
            redact(
              [lead.location, lead.country].filter(Boolean).join(", ") ||
                "Unknown",
            ),
          ],
          ["Headcount", lead.employees?.toLocaleString() || "Unknown"],
          ["Services", redact(lead.services.join(" · ") || "Unspecified")],
        ],
        note: redact(
          lead.description || "No company description has been recorded.",
        ),
      },
    ];
    if (signals.length)
      groups.push({
        name: "Recent signals",
        rows: signals
          .slice(0, 5)
          .map((s) => [redact(s.title), signalDate(s.published || s.observed)]),
      });
    groups.push({
      name: "Source material",
      rows: sources,
      note: sources.length
        ? "Inspect the original source before relying on a claim. URL parameters are omitted."
        : "No source pages recorded yet.",
    });
    return {
      kind: "company",
      title: redact(lead.name),
      subtitle:
        lead.domain +
        " · " +
        (lead.researched
          ? "Researched " + day(lead.researched)
          : "Research pending"),
      highlights: [
        ["Fit estimate", lead.score == null ? "Unknown" : lead.score + "/100"],
        ["Source pages", lead.sources.length],
        ["Signals", signals.length],
      ],
      groups,
      note: "Fit reflects available evidence. Unknown fields have not been inferred. Contact fields are excluded.",
    };
  }
  if (campaign) {
    const items = data.message.filter(
      (m) => m.campaign_id === campaign.id && m.classification !== "test",
    );
    const sent = items.filter(
      (m) => m.direction === "out" && m.status === "sent",
    );
    const scheduled = data.upcoming.filter(
      (u) => u.campaign_id === campaign.id,
    );
    return {
      kind: "campaign",
      title: redact(campaign.name),
      subtitle: titleCase(campaign.status) + " · " + campaign.timezone,
      highlights: [
        ["Emails sent", sent.length],
        ["Replies", items.filter((m) => m.classification === "reply").length],
        ["Bounces", items.filter((m) => m.classification === "bounce").length],
      ],
      groups: [
        {
          name: "Delivery",
          rows: [
            ["Selected drafts", campaign.draft_ids.length],
            [
              "Distinct prospects contacted",
              new Set(sent.map((m) => m.lead_id)).size,
            ],
            ["Pending jobs", scheduled.length],
            [
              "Uncertain handoffs",
              items.filter((m) => m.status === "uncertain").length,
            ],
            [
              "Failed messages",
              items.filter((m) => m.status === "failed").length,
            ],
          ],
        },
        {
          name: "Sequence",
          rows: [
            ["Scheduled start", fmt(campaign.start, campaign.timezone)],
            ["Daily campaign limit", campaign.limit],
            ["Follow-ups", campaign.steps.length],
            ...campaign.steps.map((s, i): Pair => [
              "Follow-up " + (i + 1),
              s.delay_days +
                " " +
                (s.delay_days === 1 ? "day" : "days") +
                " after previous send",
            ]),
          ],
          note: "A reply or suppression stops later touches. Provider limits and manual pauses can delay planned sends.",
        },
      ],
      note: "Counts exclude tests. Sent means the transport accepted the message or the demo simulated that step. Inbox placement is unknown.",
    };
  }
  const t = totals(data);
  const unknown = data.usage.filter((u) => u.cost_usd == null).length;
  return {
    kind: "analytics",
    title: "Workspace performance",
    subtitle: redact(data.workspace.settings.name) + " · All time",
    highlights: [
      ["Prospects", data.lead.length],
      ["Emails sent", t.sent.length],
      ["Replies", t.replies.length],
    ],
    groups: [
      {
        name: "Pipeline",
        rows: [
          ["Researched", t.researched],
          ["Contacted", t.contacted],
          [
            "Meeting or won",
            data.lead.filter((l) => ["Meeting", "Won"].includes(l.stage))
              .length,
          ],
          ["Bounces", t.bounces.length],
          ["Suppressed addresses", t.suppressed],
        ],
      },
      {
        name: "Contact checks",
        rows: ["confirmed", "risky", "invalid", "unknown", "unchecked"].map(
          (key) => [
            titleCase(key),
            data.lead.filter((l) => l.verification === key).length,
          ],
        ),
      },
      {
        name: "Provider usage",
        rows: [
          ["Recorded operations", data.usage.length],
          [
            "Input and output tokens",
            data.usage.reduce(
              (n, u) => n + (u.input_tokens || 0) + (u.output_tokens || 0),
              0,
            ),
          ],
          [
            "Estimated cost of priced operations",
            money(data.usage.reduce((n, u) => n + (u.cost_usd || 0), 0)),
          ],
          ["Operations without a price", unknown],
        ],
      },
    ],
    note: "All-time counts exclude test messages. Cost estimates exclude hosting, mailboxes and unpriced operations.",
  };
}

const reportCss = `
.rpt{width:100%;max-width:760px;box-sizing:border-box;margin:0 auto;padding:27px 32px;background:#fff;color:#17243a;font:14px/1.5 var(--font-sans,system-ui),sans-serif;letter-spacing:-.012em;text-align:left;overflow-wrap:anywhere}
.rpt *{box-sizing:border-box}
.rpt .rpt-top{display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap;padding-bottom:15px;border-bottom:2px solid #1475e8;margin:0 0 23px;font-weight:650}
.rpt .rpt-top span{display:flex;align-items:center;gap:7px;font-size:17px;letter-spacing:-.04em}
.rpt .rpt-top svg{color:#0862c5;width:19px;height:19px}
.rpt .rpt-kicker{color:#0756af;font:650 11px/1.5 var(--font-mono,monospace);letter-spacing:.07em;text-transform:uppercase}
.rpt .rpt-heading{margin:5px 0 5px;font-size:clamp(25px,4vw,34px);font-weight:630;letter-spacing:-.05em;line-height:1.13;color:#17243a}
.rpt .rpt-detail{font-size:13px;color:#53637b;line-height:1.55;margin:0}
.rpt .rpt-metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));padding:16px 0;margin:20px 0 12px;border:1px solid #d4e4f7;border-radius:13px;background:#f0f6ff;break-inside:avoid}
.rpt .rpt-metrics>div{padding:0 16px}
.rpt .rpt-metrics>div+div{border-left:1px solid #c9dff7}
.rpt .rpt-metrics b{font-size:25px;font-weight:600;line-height:1.25;letter-spacing:-.04em;display:block;margin-top:4px}
.rpt .rpt-group{margin-top:21px}
.rpt .rpt-label{font-weight:650;font-size:15px;letter-spacing:-.02em;line-height:1.4;color:#142945;margin:0 0 6px;break-after:avoid}
.rpt dl,.rpt dd,.rpt dt{margin:0;padding:0}
.rpt .rpt-row{display:flex;justify-content:space-between;gap:18px;font-size:13px;border-top:1px solid #dfe6f1;padding:6px 0;break-inside:avoid}
.rpt dt{color:#465875;flex:1}
.rpt dd{font-weight:550;text-align:right;max-width:64%;color:#152b46}
.rpt .rpt-para{margin:8px 0;font-size:13px;line-height:1.55;color:#374c6c;orphans:2;widows:2}
.rpt .rpt-foot{border-top:1px solid #d4e4f7;padding-top:12px;margin-top:23px;color:#52647c;font-size:12px;break-inside:avoid}
@media screen and (max-width:650px){.rpt{padding:16px}.rpt .rpt-metrics{grid-template-columns:1fr;padding:10px 14px}.rpt .rpt-metrics>div{display:flex;align-items:center;justify-content:space-between;padding:6px 0}.rpt .rpt-metrics b{font-size:19px;margin-top:0}.rpt .rpt-metrics>div+div{border-left:0;border-top:1px solid #c9dff7}.rpt .rpt-row{display:block}.rpt dd{text-align:left;max-width:100%}}
@media print{.rpt{max-width:none;padding:0;print-color-adjust:exact;-webkit-print-color-adjust:exact}.rpt .rpt-group{margin-top:16px}.rpt .rpt-row{padding:4px 0}.rpt .rpt-heading{font-size:30px}.rpt .rpt-top{margin-bottom:16px}.rpt .rpt-foot{margin-top:14px}}
`;

function Sheet({
  report,
  demo,
  stamp,
}: {
  report: Summary;
  demo: boolean;
  stamp: string;
}) {
  return (
    <article className="rpt" aria-label="Reachly report">
      <div className="rpt-top">
        <span>
          <Send aria-hidden="true" />
          Reachly
        </span>
        <div className="rpt-detail">{stamp}</div>
      </div>
      <div className="rpt-kicker">
        {demo ? "Fictional demo data" : "Private workspace"} ·{" "}
        {report.kind === "company"
          ? "Company research"
          : titleCase(report.kind)}
      </div>
      <h2 className="rpt-heading" dir="auto">
        {report.title}
      </h2>
      <p className="rpt-detail" dir="auto">
        {report.subtitle}
      </p>
      <div className="rpt-metrics">
        {report.highlights.map(([label, v]) => (
          <div key={label}>
            <span className="rpt-detail">{label}</span>
            <b>{v.toLocaleString()}</b>
          </div>
        ))}
      </div>
      {report.groups.map((g) => (
        <section key={g.name} className="rpt-group">
          <h3 className="rpt-label">{g.name}</h3>
          {g.rows.length > 0 && (
            <dl>
              {g.rows.map(([label, value], index) => (
                <div className="rpt-row" key={index}>
                  <dt dir="auto">{label}</dt>
                  <dd dir="auto">{value.toLocaleString()}</dd>
                </div>
              ))}
            </dl>
          )}
          {g.note && (
            <p className="rpt-para" dir="auto">
              {g.note}
            </p>
          )}
        </section>
      ))}
      <div className="rpt-foot">{report.note}</div>
    </article>
  );
}

export function ReportButton(scope: Scope) {
  const { data } = useApp();
  const [open, set] = useState(false);
  const [date] = useState(() =>
    new Date().toLocaleDateString(undefined, {
      year: "numeric",
      month: "long",
      day: "numeric",
    }),
  );
  const ref = useRef<HTMLDivElement>(null);
  const report = summarize(data, scope);
  const demo = data.workspace.demo;
  const sheet = <Sheet report={report} stamp={date} demo={demo} />;
  const save = () => {
    const article = ref.current?.querySelector(".rpt")?.outerHTML;
    if (!article) return;
    // Serialize only escaped DOM text and constant styles. The file loads no
    // scripts, credentials, remote fonts, attachments or third-party assets.
    const html =
      '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; form-action \'none\'; base-uri \'none\'"><title>Reachly report</title><style>body{background:#fff;margin:0}@page{margin:14mm}' +
      reportCss +
      "</style></head><body><main>" +
      article +
      "</main></body></html>";
    download(
      "reachly-" + (demo ? "demo-" : "") + report.kind + ".html",
      html,
      "text/html;charset=utf-8",
    );
  };
  return (
    <>
      <Btn
        icon={Printer}
        kind={report.kind === "analytics" ? "primary" : ""}
        onClick={() => set(true)}
      >
        Print / PDF
      </Btn>
      <style>{reportCss}</style>
      {typeof document !== "undefined" &&
        createPortal(
          <div className="reachly-print" ref={ref}>
            {sheet}
          </div>,
          document.body,
        )}
      {open && (
        <Modal title="Report preview" wide close={() => set(false)}>
          <p className="quiet">
            Review the summary before sharing. Contact fields, recipient lists
            and message bodies are left out. Nothing is posted online.
          </p>
          <div className="actions">
            <Btn
              icon={Printer}
              kind="primary"
              onClick={() => {
                flushSync(() => set(false));
                window.print();
              }}
            >
              Print or save PDF
            </Btn>
            <Btn icon={Download} onClick={save}>
              Save HTML
            </Btn>
          </div>
          <div className="report-preview">{sheet}</div>
        </Modal>
      )}
    </>
  );
}
