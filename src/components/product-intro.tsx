import { ArrowRight, Sparkles } from "lucide-react";
import { Reveal } from "@/components/motion/reveal";
import { icpFields } from "@/lib/data";

export function ProductIntro() {
  return (
    <section className="intro" id="product">
      <div className="wrap">
        <div className="intro-grid">
          <Reveal>
            <h2 className="h2">
              Six stages.
              <br />
              One system.
            </h2>
          </Reveal>
          <Reveal delay={0.08}>
            <p className="intro-copy">
              Reachly connects discovery, research, verification, personalization
              and sending in a single application you run on your own servers.
              Prospect records move through the stages instead of between tools.
            </p>
          </Reveal>
        </div>

        <Reveal className="excerpt" delay={0.12}>
          <div className="excerpt-query">
            <div className="mono-label">Ideal customer profile</div>
            <p className="q-text">
              Find US immigration law firms with 5–30 employees that specialize in
              O-1 and EB-1A visas
            </p>
            <div className="q-foot">
              <span className="q-tag">
                <Sparkles size={12} aria-hidden="true" />
                Natural language
              </span>
              <span className="q-action">
                Discover companies
                <ArrowRight size={13} aria-hidden="true" />
              </span>
            </div>
          </div>

          <div className="excerpt-fields">
            {icpFields.map((field) => (
              <div
                className={`f-field${field.count ? " is-count" : ""}`}
                key={field.label}
              >
                <span className="f-label">{field.label}</span>
                <span className="f-value">{field.value}</span>
              </div>
            ))}
          </div>
        </Reveal>
      </div>
    </section>
  );
}
