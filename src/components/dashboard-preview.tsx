import {
  ChevronLeft,
  ChevronRight,
  Plus,
  Search,
  Send,
  Settings,
} from "lucide-react";
import {
  campaign,
  dashboardNav,
  leads,
  selectedProspect,
  verificationDots,
} from "@/lib/data";

/**
 * Illustrative Reachly interface. Every value is a stored field or a count
 * from the page's single fixture, and the whole plate is exposed to assistive
 * technology as one labelled image.
 */
export function DashboardPreview() {
  return (
    <div
      className="dash"
      role="img"
      aria-label="Illustration with sample data. Reachly leads view for the O-1 · Founders campaign: 386 companies, 342 researched, 298 verified and 118 contacted. Amara Law Group is selected and its research, contact and verification results are shown."
    >
      <aside className="dash-side">
        <div className="dash-brand">
          <span className="dash-tile">
            <Send size={13} strokeWidth={2.2} aria-hidden="true" />
          </span>
          <span>Reachly</span>
        </div>

        <div className="dash-nav">
          {dashboardNav.map((item) => {
            const Icon = item.icon;
            return (
              <span
                key={item.label}
                className={`dnav${item.active ? " is-active" : ""}`}
              >
                <Icon size={15} strokeWidth={1.8} aria-hidden="true" />
                {item.label}
              </span>
            );
          })}
        </div>

        <div className="dash-foot">
          <span className="dnav">
            <Settings size={15} strokeWidth={1.8} aria-hidden="true" />
            Settings
          </span>
          <div className="ws-chip">
            <span className="ws-dot" />
            <span>
              <b>Meridian</b>
              <em>self-hosted</em>
            </span>
          </div>
        </div>
      </aside>

      <div className="dash-main">
        <div className="dash-top">
          <div className="crumb">
            <span>Sample campaign</span>
            <ChevronRight size={12} aria-hidden="true" />
            <b>{campaign.name}</b>
          </div>
          <div className="dash-top-right">
            <div className="dash-search">
              <Search size={13} aria-hidden="true" />
              <span>Search leads</span>
            </div>
            <span className="dash-btn">
              <Plus size={13} aria-hidden="true" />
              New campaign
            </span>
          </div>
        </div>

        <div className="dash-head">
          <div>
            <h3 className="dash-title">{campaign.name}</h3>
            <div className="dash-meta">{campaign.meta} · Example</div>
          </div>
          <div className="seg">
            <span className="seg-item is-on">Leads</span>
            <span className="seg-item">Research</span>
            <span className="seg-item">Campaign</span>
          </div>
        </div>

        <div className="stats">
          {campaign.stats.map((stat) => (
            <div className="stat" key={stat.label}>
              <span className="stat-label">{stat.label}</span>
              <span className="stat-value">{stat.value}</span>
            </div>
          ))}
        </div>

        <div className="chips">
          {campaign.filters.map((filter) => (
            <span
              key={filter.label}
              className={`chip${filter.active ? " is-on" : ""}`}
            >
              {filter.label} <b>{filter.count}</b>
            </span>
          ))}
        </div>

        <div className="table">
          <div className="thead">
            <span>Company</span>
            <span>Domain</span>
            <span>Research</span>
            <span>Verification</span>
            <span>Stage</span>
          </div>

          {leads.map((lead) => (
            <div
              className={`trow${lead.selected ? " is-sel" : ""}`}
              key={lead.company}
            >
              <span className="co">
                <span className="init">{lead.initials}</span>
                <span className="co-name">{lead.company}</span>
              </span>
              <span className="tcell">{lead.domain}</span>
              <span className="tcell">{lead.research}</span>
              <span className="vcell">
                <span className={verificationDots[lead.verification]} />
                {lead.verification}
              </span>
              <span className="stage-cell">{lead.stage}</span>
            </div>
          ))}
        </div>

        <div className="dash-pager">
          <span>Showing 8 of 386</span>
          <div className="pager-btns">
            <span>
              <ChevronLeft size={12} aria-hidden="true" />
            </span>
            <span>
              <ChevronRight size={12} aria-hidden="true" />
            </span>
          </div>
        </div>
      </div>

      <aside className="dash-panel">
        <div className="p-head">
          <div className="p-name">{selectedProspect.name}</div>
          <span className="p-domain">{selectedProspect.domain} ↗</span>
          <div className="p-meta">{selectedProspect.meta}</div>
        </div>

        <div className="p-block">
          <div className="p-label">Research</div>
          <ul className="p-facts">
            {selectedProspect.facts.map((fact) => (
              <li key={fact}>{fact}</li>
            ))}
          </ul>
        </div>

        <div className="p-block">
          <div className="p-label">Contact</div>
          <div className="p-contact">{selectedProspect.contact}</div>
          <div className="p-sub">{selectedProspect.contactMeta}</div>
        </div>

        <div className="p-block">
          <div className="p-label">Verification</div>
          <div className="p-checks">
            {selectedProspect.checks.map((check) => (
              <div className="p-check" key={check.name}>
                <span>{check.name}</span>
                <b>{check.result}</b>
              </div>
            ))}
          </div>
          <div className="p-result">
            <span className="dot dot-v" />
            {selectedProspect.result}
          </div>
        </div>

        <span className="p-btn grid place-items-center">Open research</span>
      </aside>
    </div>
  );
}
