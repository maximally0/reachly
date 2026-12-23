export type NavLink = { label: string; href: string };

/** Ship working same-origin destinations with the app and desktop export. */
export const setupHref = "/docs/#quick-start";
export const githubHref = "https://github.com/maximally0/reachly-landing";
export const licenseHref = "/docs/#license";
export const issuesHref =
  "https://github.com/maximally0/reachly-landing/issues";

export const primaryCtaHref = "/app/";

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
  { label: "Documentation", href: "/docs/" },
  { label: "Workflow gallery", href: "/gallery/" },
  { label: "GitHub", href: githubHref },
  { label: "License & credits", href: licenseHref },
  { label: "Issues", href: issuesHref },
];

export const site = {
  name: "Reachly",
  tagline: "Your outbound engine.",
  description:
    "Reachly is an open-source, self-hosted AI outbound engine. Find prospects, research companies, verify contacts and launch personalized outreach from one application you run yourself.",
  footerNote: "Self-hosted AI outbound engine. Run it on your own terms.",
  copyright: "© 2026 Reachly · MIT platform code",
};
