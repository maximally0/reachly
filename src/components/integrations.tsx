import { Reveal } from "@/components/motion/reveal";
import { aiProviders, sendingProviders } from "@/lib/data";

type Provider = { name: string; category: string };

function ProviderList({
  heading,
  providers,
}: {
  heading: string;
  providers: Provider[];
}) {
  return (
    <div>
      <h3 className="int-group-label">{heading}</h3>
      {providers.map((provider) => (
        <div className="int-row" key={provider.name}>
          <div>
            <div className="int-name">{provider.name}</div>
            <div className="int-cat">{provider.category}</div>
          </div>
          <a
            className="int-link"
            aria-label={"Setup guide for " + provider.name}
            href={heading === "AI models" ? "/docs/#ai" : "/docs/#sending"}
            target="_blank"
            rel="noreferrer noopener"
          >
            Setup guide ↗
          </a>
        </div>
      ))}
    </div>
  );
}

export function Integrations() {
  return (
    <section className="integrations">
      <div className="wrap">
        <Reveal>
          <h2 className="h2-sm">Models and inboxes you already use.</h2>
          <p className="int-lede">
            Bring your own keys and mailboxes. Reachly encrypts saved
            credentials and uses them with the providers you choose.
          </p>
        </Reveal>

        <Reveal className="int-grid" delay={0.1}>
          <ProviderList heading="AI models" providers={aiProviders} />
          <ProviderList
            heading="Sending accounts"
            providers={sendingProviders}
          />
        </Reveal>
      </div>
    </section>
  );
}
