export type NavLink = { label: string; href: string };

/**
 * Destination for every "Get started" action. Reachly is self-hosted, so the
 * real entry point is the setup documentation in the repository.
 */
export const setupHref = "https://github.com/reachly#readme";
export const githubHref = "https://github.com/reachly";
export const licenseHref = "https://github.com/reachly/blob/main/LICENSE";
export const issuesHref = "https://github.com/reachly/issues";

/** "Get started" points at the pricing / infrastructure section on this page. */
export const primaryCtaHref = "#pricing";

export const navLinks: NavLink[] = [
  { label: "Product", href: "#product" },
  { label: "Workflow", href: "#workflow" },
  { label: "Self-hosting", href: "#self-hosting" },
  { label: "Pricing", href: "#pricing" },
];

export const footerProductLinks: NavLink[] = [
  { label: "Overview", href: "#product" },
  { label: "Workflow", href: "#workflow" },
  { label: "Self-hosting", href: "#self-hosting" },
  { label: "Pricing", href: "#pricing" },
  { label: "FAQ", href: "#faq" },
];

export const footerResourceLinks: NavLink[] = [
  { label: "Documentation", href: setupHref },
  { label: "GitHub", href: githubHref },
  { label: "MIT license", href: licenseHref },
  { label: "Issues", href: issuesHref },
];

export const site = {
  name: "Reachly",
  tagline: "Your outbound engine.",
  description:
    "Reachly is an open-source, self-hosted AI outbound engine. Find prospects, research companies, verify contacts and launch personalized outreach from one application you run yourself.",
  footerNote: "Open-source AI outbound engine. Self-hosted, MIT licensed.",
  copyright: "© 2026 Reachly · MIT license",
};
