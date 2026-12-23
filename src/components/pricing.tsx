import { ArrowRight, Check } from "lucide-react";
import { Reveal } from "@/components/motion/reveal";
import { includedWithSoftware, ledger } from "@/lib/data";
import { setupHref } from "@/lib/site";

export function Pricing() {
  return (
    <section className="pricing" id="pricing">
      <div className="wrap">
        <Reveal>
          <h2 className="h2-sm">What it costs to run.</h2>
          <p className="price-lede">
            The software is free. You pay only for the infrastructure you connect.
          </p>
        </Reveal>

        <Reveal delay={0.08}>
          <div className="ledger" role="table" aria-label="Cost of running Reachly">
            <div className="ledger-head" role="row">
              <span role="columnheader">Component</span>
              <span role="columnheader">Paid to</span>
              <span role="columnheader">Charged by</span>
            </div>
            {ledger.map((row) => (
              <div className="ledger-row" role="row" key={row.component}>
                <span className="ledger-comp" role="cell">
                  {row.component}
                </span>
                <span className="ledger-paid" role="cell">
                  {row.paidTo}
                </span>
                <span
                  className={`ledger-basis${row.free ? " is-free" : ""}`}
                  role="cell"
                >
                  {row.basis}
                </span>
              </div>
            ))}
          </div>
        </Reveal>

        <Reveal className="price-foot" delay={0.12}>
          <div>
            <p className="included-h">Included with the software</p>
            <ul className="included-list">
              {includedWithSoftware.map((item) => (
                <li key={item}>
                  <Check size={15} aria-hidden="true" />
                  {item}
                </li>
              ))}
            </ul>
          </div>
          <a
            className="btn btn-blue"
            href={setupHref}
            target="_blank"
            rel="noreferrer noopener"
          >
            Get started
            <ArrowRight size={16} aria-hidden="true" />
          </a>
        </Reveal>
      </div>
    </section>
  );
}
