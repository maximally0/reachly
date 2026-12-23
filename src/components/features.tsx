import { Check, Repeat, Sparkles, X } from "lucide-react";
import { Reveal } from "@/components/motion/reveal";
import {
  campaignRows,
  connections,
  discoveryResults,
  drafts,
  researchFacts,
  researchSources,
  verificationSteps,
} from "@/lib/data";

/**
 * Six feature blocks on an uneven 7/5 — 7/5 — 12/12 rhythm. The interface
 * fragments are decorative illustrations of each capability, so they are
 * hidden from assistive technology; the headings and paragraphs carry the
 * meaning.
 */
export function Features() {
  return (
    <section className="features">
      <div className="wrap">
        <Reveal>
          <h2 className="h2-sm">Built as one workflow.</h2>
          <p className="feature-caption">An illustrated tour with sample records. <a href="/app/">Try it in the demo</a></p>
        </Reveal>

        <div className="cards">
          {/* ---- discovery ---- */}
          <Reveal className="card card-a">
            <h3 className="card-h white-h">Find your next customer.</h3>
            <div className="card-inset" aria-hidden="true">
              <p className="inset-p">
                Describe the businesses you want to reach in plain language.
                Reachly discovers matching company sites and turns them into
                structured prospect records.
              </p>
              <div className="icp-query">
                <SearchGlyph />
                <span>
                  US immigration law · 5–30 employees · O-1 and EB-1A visas
                </span>
                <em>Discover</em>
              </div>
              <ul className="result-list">
                {discoveryResults.map((result) => (
                  <li key={result.name}>
                    <span className="r-name">{result.name}</span>
                    <span className="r-meta">{result.meta}</span>
                  </li>
                ))}
              </ul>
            </div>
          </Reveal>

          {/* ---- research ---- */}
          <Reveal className="card card-b" delay={0.06}>
            <h3 className="card-h card-h-sm">Know who you&apos;re reaching.</h3>
            <p className="card-p">
              Open the pages Reachly read and review extracted facts before you write.
            </p>
            <div className="card-inset research-inset" aria-hidden="true">
              <div>
                <div className="p-label">Source pages</div>
                <ul className="src-list">
                  {researchSources.map((source) => (
                    <li key={source}>
                      <svg
                        width="11"
                        height="11"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      >
                        <path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z" />
                        <path d="M14 2v6h6" />
                      </svg>
                      {source}
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <div className="p-label">Extracted</div>
                {researchFacts.map((fact) => (
                  <div className="fact" key={fact.label}>
                    <span>{fact.label}</span>
                    <b>{fact.value}</b>
                  </div>
                ))}
              </div>
            </div>
          </Reveal>

          {/* ---- personalization ---- */}
          <Reveal className="card card-c" delay={0.06}>
            <h3 className="card-h">Make every email count.</h3>
            <p className="card-p">
              Draft each email from the research Reachly collected. Bring your own
              model, keep your own prompts, and edit anything before it sends.
            </p>
            <div className="card-inset mail-inset" aria-hidden="true">
              <div className="mail-row">
                <span className="mail-label">To</span>
                <span className="mail-to">{drafts.to}</span>
                <span className="prov">
                  <Sparkles size={12} aria-hidden="true" />
                  {drafts.provider}
                </span>
              </div>
              <div className="mail-row">
                <span className="mail-label">Subject</span>
                <span className="mail-subject">{drafts.subject}</span>
              </div>
              <p className="mail-body">{drafts.body}</p>
              <div className="mail-foot">
                <span className="tag-soft">
                  <Repeat size={11} aria-hidden="true" />
                  Review required
                </span>
                <span className="tag-soft">Draft</span>
              </div>
            </div>
          </Reveal>

          {/* ---- verification ---- */}
          <Reveal className="card card-d" delay={0.1}>
            <h3 className="card-h card-h-sm white-h">Verify before you send.</h3>
            <div className="card-inset" aria-hidden="true">
              <p className="inset-p">
                Syntax, disposable domains, MX records and optional mailbox checks.
                See what was confirmed, risky, invalid or inconclusive.
              </p>
              <ul className="check-list">
                {verificationSteps.map((step) => (
                  <li key={step.label}>
                    <span>
                      {step.pass ? (
                        <Check size={12} aria-hidden="true" />
                      ) : (
                        <X size={12} className="neg" aria-hidden="true" />
                      )}
                      {step.label}
                    </span>
                    <em>{step.value}</em>
                  </li>
                ))}
              </ul>
              <div className="check-result">
                <span className="ring" />
                Uncertain
                <span className="mini-link">Recheck</span>
              </div>
            </div>
          </Reveal>

          {/* ---- campaigns ---- */}
          <Reveal className="card card-e" delay={0.06}>
            <div className="e-copy">
              <h3 className="card-h">Manage your entire pipeline.</h3>
              <p className="card-p">
                Campaigns, sending accounts, queued volume and bounces stay in the
                same record set as the prospects they belong to.
              </p>
            </div>
            <div className="camp-table" aria-hidden="true">
              <div className="camp-head">
                <span>Campaign</span>
                <span>Sending account</span>
                <span className="camp-num">Queued</span>
                <span className="camp-num">Sent</span>
                <span className="camp-num">Bounced</span>
              </div>
              {campaignRows.map((row) => (
                <div className="camp-row" key={row.name}>
                  <span className="camp-name">{row.name}</span>
                  <span className="camp-acct">{row.account}</span>
                  <span className="camp-num">{row.queued}</span>
                  <span className="camp-num">{row.sent}</span>
                  <span className="camp-num">{row.bounced}</span>
                </div>
              ))}
            </div>
          </Reveal>

          {/* ---- infrastructure ---- */}
          <Reveal className="card card-f" delay={0.06}>
            <div className="e-copy">
              <h3 className="card-h">Own your infrastructure.</h3>
              <p className="card-p">
                Point Reachly at your own database, inboxes and models. Nothing
                leaves the environment you run.
              </p>
            </div>
            <div className="conn-list" aria-hidden="true">
              {connections.map((connection) => {
                const Icon = connection.icon;
                return (
                  <div className="conn" key={connection.label}>
                    <span className="conn-ic">
                      <Icon size={13} strokeWidth={1.8} aria-hidden="true" />
                    </span>
                    <span className="conn-name">{connection.label}</span>
                    <span className="conn-value">{connection.value}</span>
                  </div>
                );
              })}
            </div>
          </Reveal>
        </div>
      </div>
    </section>
  );
}

/** Search glyph used inside the discovery input mock. */
function SearchGlyph() {
  return (
    <svg
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <circle cx="11" cy="11" r="7" />
      <path d="m20 20-3.2-3.2" />
    </svg>
  );
}
