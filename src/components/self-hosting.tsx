import { ArrowRight } from "lucide-react";
import { Reveal } from "@/components/motion/reveal";
import { deploymentSpec } from "@/lib/data";
import { githubHref } from "@/lib/site";

export function SelfHosting() {
  return (
    <section className="selfhost" id="self-hosting">
      <div className="wrap">
        <div className="sh-grid">
          <Reveal>
            <h2 className="h2-lg">
              Your infrastructure.
              <br />
              Your rules.
            </h2>
            <p className="sh-copy">
              Run Reachly on your computer or a server you control. You choose
              where the database lives and which services receive each request.
              The platform code is MIT-licensed.
            </p>
            <div className="sh-actions">
              <a
                className="btn btn-blue"
                href="/docs/#self-hosting"
                target="_blank"
                rel="noreferrer noopener"
              >
                Read setup guide
                <ArrowRight size={16} aria-hidden="true" />
              </a>
              <a
                className="btn-link"
                href={githubHref}
                target="_blank"
                rel="noreferrer noopener"
              >
                Project on GitHub ↗
              </a>
            </div>
          </Reveal>

          <Reveal delay={0.1}>
            <dl className="sh-fields">
              {deploymentSpec.map((item) => (
                <div className="sh-field" key={item.label}>
                  <dt>{item.label}</dt>
                  <dd>{item.value}</dd>
                </div>
              ))}
            </dl>
          </Reveal>
        </div>
      </div>
    </section>
  );
}
