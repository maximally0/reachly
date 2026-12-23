export type Row = { id: string; created: number; updated: number };
export type Contact = {
  name: string;
  role: string;
  email: string;
  source: string;
  confidence: number;
};
export type Prospect = Row & {
  name: string;
  domain: string;
  website: string;
  contact: string;
  role: string;
  email: string;
  tags: string[];
  verification: string;
  verified_at?: number;
  stage: string;
  description: string;
  industry: string;
  location: string;
  country: string;
  employees: number | null;
  basis: string;
  score: number | null;
  reasons: string[];
  source: string;
  services: string[];
  positioning: string;
  researched: number;
  confidence: number | null;
  sources: { url: string; title: string; excerpt: string }[];
  contacts: Contact[];
  provenance: Record<string, string>;
};
export type Draft = Row & {
  lead_id: string;
  to: string;
  subject: string;
  body: string;
  reason: string;
  provider: string;
  model?: string;
  prompt?: string;
  thread_id: string;
  revision: number;
  approved: boolean;
  context?: { services: string[]; description: string; source: string };
};
export type Message = Row & {
  date: number;
  campaign_id: string;
  lead_id: string;
  thread_id: string;
  direction: "in" | "out";
  status: string;
  classification: string;
  subject: string;
  body: string;
  email: string;
  message_id: string;
  account_id: string;
  step: number;
};
export type Campaign = Row & {
  name: string;
  account_id: string;
  draft_ids: string[];
  steps: { delay_days: number; body: string }[];
  status: string;
  start: number;
  timezone: string;
  limit: number;
  allow_unknown: boolean;
  schedule?: string;
  started?: number;
};
export type Review = {
  signature: string;
  ready: boolean;
  footer: string;
  checks: { label: string; ok: boolean }[];
  items: { name: string; email: string; errors: string[]; draft_id: string }[];
};
export type Job = Row & {
  action: string;
  status: string;
  error: string;
  attempts: number;
  due: number;
  progress: number;
  result: {
    draft_id?: string;
    search_id?: string;
    count?: number;
    matched?: boolean;
    applied?: boolean;
    status?: string;
    signals?: number;
    imported?: number;
  };
};
export type Search = Row & {
  criteria: {
    query: string;
    country: string;
    industry: string;
    keywords: string[];
    min_employees: number | null;
    max_employees: number | null;
  };
  provider: string;
  results: {
    domain: string;
    website: string;
    company: string;
    description: string;
    score: number;
    industry: string;
    source: string;
    country: string;
    reasons: string[];
    employees?: number;
  }[];
};
export type Settings = {
  name: string;
  sender: string;
  address: string;
  offer: string;
  timezone: string;
  model: string;
  search: string;
  daily_limit: number;
  icp: string;
  prompt: string;
  threshold: number;
  waterfall: string[];
};
export type NodeKind =
  | "discover"
  | "research"
  | "enrich"
  | "verify"
  | "condition"
  | "tag"
  | "draft"
  | "review"
  | "send"
  | "analyze";
export type FlowNode = {
  op: NodeKind;
  field?: string;
  threshold?: number;
  otherwise?: number;
  text?: string;
  on_error?: string;
};
export type Definition = {
  name: string;
  query: string;
  tag: string;
  limit: number;
  min_score: number;
  interval: number;
  nodes: FlowNode[];
};
export type Estimate = {
  count: number;
  operations: string[];
  estimated_usd: number | null;
  enrichment_calls: number;
  drafts: number;
};
export type State = {
  server_time: number;
  workspace: {
    id: string;
    demo: boolean;
    slug: string;
    created: number;
    settings: Settings;
  };
  upcoming: {
    id: string;
    due: number;
    step: number;
    lead_id: string;
    campaign_id: string;
    status: string;
  }[];
  lead: Prospect[];
  draft: Draft[];
  search: Search[];
  jobs: Job[];
  message: Message[];
  campaign: Campaign[];
  revision: (Row & {
    draft_id: string;
    subject: string;
    body: string;
    revision: number;
  })[];
  thread: (Row & {
    status: string;
    assignment: string;
    lead_id: string;
    account_id: string;
  })[];
  account: (Row & {
    email: string;
    provider: string;
    tested: boolean;
    imap: boolean;
    name: string;
    last_sync: number;
    daily_limit: number;
    review_inbox?: boolean;
    review_id?: string;
  })[];
  suppression: (Row & { email: string; reason: string })[];
  providers: {
    provider: string;
    model?: string;
    endpoint?: string;
    input_per_million?: number;
    output_per_million?: number;
    credit_cost?: number;
  }[];
  verification: (Row & {
    lead_id: string;
    email: string;
    status: string;
    provider: string;
    reason: string;
    checks: Record<string, string>;
  })[];
  enrichment: (Row & {
    lead_id: string;
    provider: string;
    cached: boolean;
    error: string;
    source: string;
    email: string;
    confidence: number;
    credits?: number;
    cost_usd?: number;
  })[];
  signal: (Row & {
    lead_id: string;
    url: string;
    kind: string;
    title: string;
    published: string;
    observed: string;
  })[];
  watch: (Row & {
    lead_id: string;
    url: string;
    keywords: string[];
    interval: number;
    trigger: string;
    next: number;
    checked: number;
  })[];
  usage: (Row & {
    provider: string;
    model?: string;
    credits?: number;
    input_tokens?: number;
    output_tokens?: number;
    cost_usd?: number;
    estimated?: boolean;
  })[];
  audit: (Row & {
    action: string;
    actor: string;
    detail: string;
    at: number;
  })[];
  keys: { id: string; label: string; scope: string; expires: number }[];
  flow: (Definition & Row & { next: number })[];
  run: (Row & {
    flow_id: string;
    estimate: Estimate;
    definition: Definition;
  })[];
  log: (Row & {
    lead_id: string;
    flow_id: string;
    run_id: string;
    position: number;
    detail: string;
    status: string;
    draft_id: string;
  })[];
};
export type Session = {
  demo_enabled?: boolean;
  authenticated: boolean;
  setup_required: boolean;
  remote: boolean;
  desktop: boolean;
};
