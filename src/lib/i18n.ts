/**
 * Text, date and money are presentation concerns. Route identifiers,
 * provider IDs, UTC instants and wire formats stay unchanged.
 * English is the only complete interface in this preview.
 */
export const english = {
  navigation: {
    overview: "Overview",
    discover: "Discover",
    prospects: "Prospects",
    enrichment: "Enrichment",
    signals: "Signals",
    drafts: "Drafts",
    campaigns: "Campaigns",
    inbox: "Inbox",
    workflows: "Workflows",
    analytics: "Analytics",
    activity: "Activity",
    settings: "Settings",
  },
  sections: {
    prospecting: "Prospecting",
    outreach: "Outreach",
    workspace: "Workspace",
  },
  entry: {
    title: "Welcome to Reachly",
    tagline: "From a first search to a real conversation.",
    desktop: "Running on this device",
    privateHost: "Self-hosted server",
    local: "Local server",
    introduction:
      "Explore a sample campaign or start with a clean workspace of your own.",
    privateIntroduction: "Create a private workspace on your server.",
    demo: "Explore the demo",
    demoHint: "Sample data. No sign-up or real email.",
    create: "Create a workspace",
    createHint: "Keep your own lists, drafts and settings.",
    welcomeBack: "Welcome back",
    newOwner: "Make it yours",
    signIn: "Sign in",
    register: "Create workspace",
    name: "Workspace name",
    identifier: "Workspace ID",
    passphrase: "Passphrase",
    setupCode: "Server setup code",
    idHint:
      "Use 2–46 lowercase letters, numbers or hyphens. Keep this ID for sign-in.",
    passwordHint:
      "At least 12 characters. Save it safely. There is no email reset.",
    signInHint: "Use the ID and passphrase you chose on this server.",
    privateHint:
      "Your data stays on this installation. You can explore it before connecting any providers.",
    opening: "Opening Reachly",
    back: "Back",
    already: "Already have a workspace?",
    who: "Who would you like to reach? (optional)",
  },
  state: {
    unknown: "Unknown",
    never: "Never",
    unpriced: "Unpriced",
    noDate: "Date unavailable",
  },
  counts: {
    company: { one: "{count} company", other: "{count} companies" },
    recipient: { one: "{count} recipient", other: "{count} recipients" },
    message: { one: "{count} message", other: "{count} messages" },
    reply: { one: "{count} reply", other: "{count} replies" },
    day: { one: "{count} day", other: "{count} days" },
    draft: { one: "{count} draft", other: "{count} drafts" },
    lookup: {
      one: "{count} enrichment lookup",
      other: "{count} enrichment lookups",
    },
    list: { one: "{count} list", other: "{count} lists" },
  },
};
export type InterfaceMessages = typeof english;
export const messages: InterfaceMessages = english;

// Keep the selected language explicit. Format numbers and time in the user's
// regional preferences, even when translated copy is unavailable.
export const uiLanguage = "en";
export const companies = (n: number) => count("company", n);
export function count(unit: keyof InterfaceMessages["counts"], n: number) {
  const form =
    new Intl.PluralRules(uiLanguage).select(n) === "one" ? "one" : "other";
  return messages.counts[unit][form].replace("{count}", n.toLocaleString());
}
export function signalDate(value: string) {
  if (!value) return messages.state.noDate;
  const instant = Date.parse(value);
  if (Number.isNaN(instant)) return messages.state.noDate;
  const dateOnly = /^\d{4}-\d{2}-\d{2}$/.test(value);
  return new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    ...(dateOnly
      ? { timeZone: "UTC" }
      : { hour: "numeric", minute: "2-digit" }),
  }).format(instant);
}
export const fmt = (seconds?: number, zone?: string) => {
  if (!seconds) return messages.state.never;
  const options: Intl.DateTimeFormatOptions = {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  };
  try {
    return new Intl.DateTimeFormat(undefined, {
      ...options,
      timeZone: zone,
    }).format(seconds * 1000);
  } catch {
    return new Intl.DateTimeFormat(undefined, {
      ...options,
      timeZone: "UTC",
      timeZoneName: "short",
    }).format(seconds * 1000);
  }
};
export const day = (seconds: number) =>
  new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(seconds * 1000);
export const money = (usd?: number | null) =>
  usd == null
    ? messages.state.unpriced
    : new Intl.NumberFormat(undefined, {
        style: "currency",
        currency: "USD",
        maximumFractionDigits: 5,
      }).format(usd);
export const zones =
  typeof Intl.supportedValuesOf === "function"
    ? ["UTC", ...Intl.supportedValuesOf("timeZone")]
    : ["UTC"];
