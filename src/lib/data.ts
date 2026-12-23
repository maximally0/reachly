import type { LucideIcon } from "lucide-react";
import {
  Activity,
  Box,
  Database,
  FileText,
  Globe,
  Inbox,
  LayoutGrid,
  Search,
  Send,
  Settings,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";

/* ------------------------------------------------------------------
   Illustrative product fixture.
   One campaign is used across the whole page so every count, row and
   stage reconciles: 386 companies = 298 verified + 46 uncertain + 42
   invalid, and 118 of those verified records have been contacted.
   ------------------------------------------------------------------ */

export const campaign: {
  name: string;
  meta: string;
  stats: { label: string; value: string }[];
  filters: { label: string; count: string; active?: boolean }[];
} = {
  name: "O-1 · Founders",
  meta: "Immigration law · United States · 386 companies",
  stats: [
    { label: "Companies", value: "386" },
    { label: "Researched", value: "342" },
    { label: "Verified", value: "298" },
    { label: "Contacted", value: "118" },
  ],
  filters: [
    { label: "All", count: "386", active: true },
    { label: "Verified", count: "298" },
    { label: "Uncertain", count: "46" },
    { label: "Invalid", count: "42" },
  ],
};

export type Verification = "Verified" | "Uncertain" | "Invalid" | "Not run";

export type Lead = {
  initials: string;
  company: string;
  domain: string;
  research: "Complete" | "Queued";
  verification: Verification;
  stage: string;
  selected?: boolean;
};

export const leads: Lead[] = [
  {
    initials: "AL",
    company: "Amara Law Group",
    domain: "amara-law.example",
    research: "Complete",
    verification: "Verified",
    stage: "Personalize",
    selected: true,
  },
  {
    initials: "RI",
    company: "Ridgeway Immigration",
    domain: "ridgewayimmi.example",
    research: "Complete",
    verification: "Verified",
    stage: "Dispatch",
  },
  {
    initials: "KL",
    company: "Kestrel Legal Partners",
    domain: "kestrellegal.example",
    research: "Complete",
    verification: "Uncertain",
    stage: "Verify",
  },
  {
    initials: "BH",
    company: "Bowen & Hale",
    domain: "bowenhale.example",
    research: "Queued",
    verification: "Verified",
    stage: "Dispatch",
  },
  {
    initials: "NV",
    company: "Northline Visa Counsel",
    domain: "northlinevisa.example",
    research: "Complete",
    verification: "Invalid",
    stage: "Verify",
  },
  {
    initials: "HP",
    company: "Harbor & Pine Legal",
    domain: "harborandpine.example",
    research: "Queued",
    verification: "Not run",
    stage: "Research",
  },
  {
    initials: "LM",
    company: "Larkin & Moss",
    domain: "larkinmoss.example",
    research: "Complete",
    verification: "Verified",
    stage: "Personalize",
  },
  {
    initials: "CI",
    company: "Calder Immigration Law",
    domain: "calderimmi.example",
    research: "Complete",
    verification: "Verified",
    stage: "Personalize",
  },
];

export const verificationDots: Record<Verification, string> = {
  Verified: "dot dot-v",
  Uncertain: "dot dot-u",
  Invalid: "dot dot-i",
  "Not run": "dot dot-n",
};

export const dashboardNav: { label: string; icon: LucideIcon; active?: boolean }[] = [
  { label: "Overview", icon: LayoutGrid },
  { label: "Discover", icon: Search },
  { label: "Leads", icon: Users, active: true },
  { label: "Research", icon: Globe },
  { label: "Verification", icon: ShieldCheck },
  { label: "Personalization", icon: Sparkles },
  { label: "Campaigns", icon: Send },
  { label: "Inboxes", icon: Inbox },
  { label: "Deliverability", icon: Activity },
  { label: "Reports", icon: FileText },
];

export const dashboardFooterNav = [{ label: "Settings", icon: Settings }];

export const selectedProspect = {
  name: "Amara Law Group",
  domain: "amara-law.example",
  meta: "Brooklyn, NY · 18 employees · Immigration law",
  facts: [
    "O-1 and EB-1A petitions for founders and researchers",
    "Weekly visa bulletin published on site",
    "Offices in Brooklyn and Manhattan",
  ],
  contact: "priya@amara-law.example",
  contactMeta: "Priya Raman · Managing partner",
  checks: [
    { name: "Syntax", result: "Pass" },
    { name: "Disposable domain", result: "Pass" },
    { name: "MX records", result: "2 found" },
    { name: "SMTP mailbox", result: "Accepted" },
  ],
  result: "Verified" as Verification,
};

/* ---------------- product introduction ---------------- */

export const icpFields = [
  { label: "Business type", value: "Immigration law" },
  { label: "Employees", value: "5–30" },
  { label: "Country", value: "United States" },
  { label: "Sources", value: "Open web" },
  { label: "Found", value: "386", count: true },
];

/* ---------------- features ---------------- */

export const discoveryResults = [
  { name: "Amara Law Group", meta: "amara-law.example · 18 employees" },
  { name: "Ridgeway Immigration", meta: "ridgewayimmi.example · 24 employees" },
  { name: "Kestrel Legal Partners", meta: "kestrellegal.example · 12 employees" },
  { name: "Bowen & Hale", meta: "bowenhale.example · 9 employees" },
];

export const researchSources = [
  "amara-law.example/practice/o-1",
  "amara-law.example/about",
  "amara-law.example/insights",
];

export const researchFacts = [
  { label: "Offering", value: "O-1 and EB-1A petitions" },
  { label: "Audience", value: "Founders and researchers" },
  { label: "Offices", value: "Brooklyn, Manhattan" },
];

export const drafts = {
  to: "priya@amara-law.example",
  provider: "Gemini",
  subject: "Question about O-1 petitions for founders",
  body: "Hi Priya — I read that Amara handles O-1 and EB-1A petitions for founders. We help early-stage teams build outbound pipelines and I wanted to ask how you decide which petitions to take on.",
};

export const verificationSteps = [
  { label: "Syntax", value: "Pass", pass: true },
  { label: "Disposable domain", value: "Pass", pass: true },
  { label: "MX records", value: "2 found", pass: true },
  { label: "SMTP attempt", value: "550 relay denied", pass: false },
];

export const campaignRows = [
  {
    name: "O-1 · Founders",
    account: "outbound@meridian.example",
    queued: "84",
    sent: "118",
    bounced: "3",
  },
  {
    name: "EB-1A · Researchers",
    account: "research@meridian.example",
    queued: "26",
    sent: "74",
    bounced: "2",
  },
  {
    name: "L-1 · Agencies",
    account: "hello@meridian.example",
    queued: "0",
    sent: "92",
    bounced: "1",
  },
];

export const connections: { label: string; value: string; icon: LucideIcon }[] = [
  { label: "Database", value: "PostgreSQL", icon: Database },
  { label: "Inboxes", value: "3 connected", icon: Inbox },
  { label: "Model", value: "Gemini", icon: Sparkles },
  { label: "Runtime", value: "Docker", icon: Box },
  { label: "Platform code", value: "MIT", icon: FileText },
];

/* ---------------- workflow ---------------- */

export type StageId =
  | "discover"
  | "research"
  | "verify"
  | "personalize"
  | "dispatch"
  | "analyze";

type StageColumn = { label: string; rows: { label?: string; value: string }[] };

export type Stage = {
  id: StageId;
  label: string;
  count: string;
  icon: LucideIcon;
  columns: StageColumn[];
  /** Personalize is the only stage that renders the model picker + draft. */
  draftView?: boolean;
};

export const stages: Stage[] = [
  {
    id: "discover",
    label: "Discover",
    count: "386",
    icon: Search,
    columns: [
      {
        label: "Query",
        rows: [
          { value: "Immigration law firms in the US, 5–30 employees, O-1 and EB-1A visas" },
        ],
      },
      {
        label: "Sources",
        rows: [
          { label: "Records", value: "structured fields" },
          { label: "Duplicates removed", value: "41" },
        ],
      },
      {
        label: "Found",
        rows: [
          { label: "Companies", value: "386" },
          { label: "Added to campaign", value: "386" },
        ],
      },
    ],
  },
  {
    id: "research",
    label: "Research",
    count: "342",
    icon: Globe,
    columns: [
      {
        label: "Pages read",
        rows: [
          { value: "amara-law.example/practice/o-1" },
          { value: "amara-law.example/about" },
          { value: "amara-law.example/insights" },
        ],
      },
      {
        label: "Extracted",
        rows: [
          { label: "Offering", value: "O-1 and EB-1A petitions" },
          { label: "Audience", value: "Founders and researchers" },
        ],
      },
      {
        label: "Stored",
        rows: [
          { label: "Facts", value: "11" },
          { label: "Source", value: "website crawl" },
        ],
      },
    ],
  },
  {
    id: "verify",
    label: "Verify",
    count: "298",
    icon: ShieldCheck,
    columns: [
      {
        label: "Checks",
        rows: [
          { label: "Syntax", value: "Pass" },
          { label: "Disposable domain", value: "Pass" },
          { label: "MX records", value: "2 found" },
          { label: "SMTP attempt", value: "Accepted" },
        ],
      },
      {
        label: "Result",
        rows: [
          { label: "Status", value: "Verified" },
          { label: "Reported as", value: "confirmed" },
        ],
      },
      {
        label: "Address",
        rows: [
          { value: "priya@amara-law.example" },
          { label: "Checked at", value: "SMTP mailbox" },
        ],
      },
    ],
  },
  {
    id: "personalize",
    label: "Personalize",
    count: "118",
    icon: Sparkles,
    draftView: true,
    columns: [
      { label: "Model", rows: [] },
      {
        label: "Context used",
        rows: [
          { value: "O-1 and EB-1A petitions for founders and researchers" },
          { value: "Weekly visa bulletin published on site" },
        ],
      },
      { label: "Draft", rows: [] },
    ],
  },
  {
    id: "dispatch",
    label: "Dispatch",
    count: "118",
    icon: Send,
    columns: [
      {
        label: "Sending account",
        rows: [
          { value: "outbound@meridian.example" },
          { label: "Provider", value: "Google Workspace" },
        ],
      },
      {
        label: "Queue",
        rows: [
          { label: "Queued", value: "84" },
          { label: "Sent", value: "118" },
          { label: "Bounced", value: "3" },
        ],
      },
      {
        label: "Routing",
        rows: [
          { label: "Reply-to", value: "outbound@meridian.example" },
          { label: "Suppression", value: "applied" },
        ],
      },
    ],
  },
  {
    id: "analyze",
    label: "Analyze",
    count: "118",
    icon: Activity,
    columns: [
      {
        label: "Sends",
        rows: [
          { label: "Sent", value: "118" },
          { label: "Bounced", value: "3" },
        ],
      },
      {
        label: "Pipeline",
        rows: [
          { label: "Companies", value: "386" },
          { label: "Contacted", value: "118" },
        ],
      },
      {
        label: "Verification",
        rows: [
          { label: "Verified", value: "298" },
          { label: "Uncertain", value: "46" },
          { label: "Invalid", value: "42" },
        ],
      },
    ],
  },
];

export const defaultStageId: StageId = "personalize";

export const modelAlternatives = ["OpenAI", "Claude", "Groq", "Ollama"];

/* ---------------- integrations ---------------- */

export const aiProviders = [
  { name: "Google Gemini", category: "Hosted model" },
  { name: "OpenAI", category: "Hosted model" },
  { name: "Anthropic Claude", category: "Hosted model" },
  { name: "Groq", category: "Hosted model" },
  { name: "Ollama", category: "Local inference" },
];

export const sendingProviders = [
  { name: "Google Workspace", category: "Mailbox provider" },
  { name: "Microsoft 365", category: "Mailbox provider" },
  { name: "Custom SMTP", category: "Outgoing mail over TLS" },
  { name: "IMAP", category: "Incoming mail over TLS" },
];

/* ---------------- self-hosting ---------------- */

export const deploymentSpec = [
  { label: "Platform code", value: "MIT" },
  { label: "Deployment", value: "Desktop or Docker" },
  { label: "Data", value: "Your database, your storage" },
];

/* ---------------- pricing ---------------- */

export const ledger = [
  { component: "Reachly application", paidTo: "—", basis: "MIT license, no fee", free: true },
  {
    component: "Server and database",
    paidTo: "Your hosting provider",
    basis: "Per server",
  },
  {
    component: "Model usage",
    paidTo: "Gemini, OpenAI, Claude, Groq, or local Ollama",
    basis: "Hosted usage or local compute",
  },
  {
    component: "Sending accounts",
    paidTo: "Workspace, Microsoft 365 or SMTP provider",
    basis: "Per mailbox",
  },
  { component: "Verification checks", paidTo: "Optional provider", basis: "DNS is free" },
];

export const includedWithSoftware = [
  "Campaign sequences",
  "Reusable prospect lists",
  "All six stages",
  "MIT-licensed engine",
];

/* ---------------- faq ---------------- */

export const faqs = [
  {
    question: "Do I need an OpenAI key to use Reachly?",
    answer:
      "You can start with the free local template. In Settings, choose Gemini, OpenAI, Anthropic, Groq or a local Ollama model when you need one.",
  },
  {
    question: "Where do prospects come from?",
    answer:
      "Search Wikidata, connect a search provider, or import your own list. Research a site where you have permission. It does not ship a pre-indexed contact database.",
  },
  {
    question: "Can Reachly guarantee that an address is valid?",
    answer:
      "No. SMTP checks can be inconclusive because some servers accept every address or refuse verification. Reachly distinguishes confirmed, risky, invalid and unknown results. A DNS lookup alone cannot confirm a mailbox.",
  },
  {
    question: "What do I need to send email?",
    answer:
      "Connect Google Workspace, Microsoft 365 or a supported TLS mailbox. Test the connection and choose a sender for each campaign. Follow-ups require incoming mail.",
  },
  {
    question: "Does Reachly replace my CRM?",
    answer:
      "Reachly tracks prospects, campaign activity and replies. Use CSV or the API to move records into your existing CRM. Your suppression list stays in the workspace.",
  },
  {
    question: "What do I need to run it?",
    answer:
      "Use the desktop build or run the server with Docker. The demo stays offline. Live research, mail and hosted models require network access.",
  },
];
