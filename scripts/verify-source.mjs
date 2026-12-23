// Explicit opt-in. No credentials, saved screenshots, message approvals or outgoing mail.
// Run a dedicated instance of tests/browser_server.py on port 7796 first.
import { chromium } from "@playwright/test";
import { randomBytes } from "node:crypto";

if (process.env.REACHLY_PUBLIC_READS !== "1")
  throw new Error(
    "Only run this check with permission to read Wikidata and python.org.",
  );
const origin = "http://127.0.0.1:7796";
const slug = "directory-" + randomBytes(5).toString("hex");
const password = randomBytes(24).toString("hex");
const browser = await chromium.launch({
  channel: process.env.BROWSER_CHANNEL || "chrome",
});
const context = await browser.newContext({
  viewport: { width: 1440, height: 960 },
  reducedMotion: "reduce",
});
const p = await context.newPage();
const state = async () =>
  (await context.request.get(origin + "/api/state")).json();
let opened = false;
let stage = "registration";
const check = (ok) => {
  if (!ok) throw Error("Unexpected result during " + stage);
};
const button = (name) => p.getByRole("button", { name, exact: true });
async function finished(action) {
  const deadline = Date.now() + 90000;
  while (Date.now() < deadline) {
    const data = await state();
    check(
      !data.workspace.demo &&
        !data.account.length &&
        !data.campaign.length &&
        !data.message.length,
    );
    const job = data.jobs.find((j) => j.action === action);
    if (job?.status === "done") return data;
    if (["failed", "skipped", "uncertain"].includes(job?.status))
      throw Error("Source unavailable during " + action);
    await p.waitForTimeout(1100);
  }
  throw Error("Timed out during " + action);
}
try {
  p.setDefaultTimeout(25000);
  await p.goto(origin + "/app/");
  await p.getByRole("button", { name: /Create a workspace/ }).click();
  await p.getByLabel("Workspace name").fill("Directory check");
  await p.getByLabel("Workspace ID").fill(slug);
  await p.getByLabel("Passphrase").fill(password);
  await button("Create workspace").click();
  await p.getByRole("heading", { name: "Get started" }).waitFor();
  opened = true;
  const first = await state();
  check(
    first.workspace.slug === slug &&
      first.workspace.settings.model === "template" &&
      !first.providers.length &&
      !first.account.length,
  );
  stage = "discovery";
  await p.getByText("Discover prospects", { exact: true }).click();
  await p
    .getByLabel("Ideal customer profile")
    .fill("Python Software Foundation");
  await p.getByLabel("Data source").selectOption("wikidata");
  await button("Find companies").click();
  const data = await finished("discover");
  check(data.search[0].results.some((r) => r.domain === "python.org"));
  const match = p
    .locator(".result-entry")
    .filter({ has: p.getByText("python.org", { exact: true }) })
    .first();
  await match.getByRole("checkbox").check();
  await button("Save 1 to list").click();
  await button("Run research").waitFor();
  for (const [action, label] of [
    ["research", "Run research"],
    ["enrich", "Enrich"],
    ["verify", "Verify"],
    ["draft", "Create draft"],
  ]) {
    stage = action;
    await button(label).click();
    await finished(action);
    await p.locator(".busy-line").waitFor({ state: "hidden" });
  }
  await p.getByLabel("Message body").waitFor();
  const result = await state();
  const lead = result.lead[0];
  check(
    lead.domain === "python.org" &&
      lead.email.endsWith("@python.org") &&
      lead.researched &&
      lead.sources.length,
  );
  check(["unknown", "risky"].includes(lead.verification));
  check(
    result.draft.length === 1 &&
      !result.draft[0].approved &&
      result.draft[0].provider === "template",
  );
  check(
    !result.message.length && !result.account.length && !result.campaign.length,
  );
  console.log(
    JSON.stringify({
      match: lead.domain,
      pages: lead.sources.length,
      candidates: lead.contacts.length,
      check: lead.verification,
      draft: result.draft[0].provider,
      approved: false,
      messages: 0,
    }),
  );
} catch (e) {
  process.exitCode = 1;
  console.error(
    "Public read test stopped during " +
      stage +
      " (" +
      e.name +
      "). No personal data logged.",
  );
} finally {
  try {
    if (opened) {
      const current = (await state()).workspace;
      if (current.slug !== slug) throw Error("Unexpected workspace.");
      const removed = await context.request.post(origin + "/api/delete", {
        headers: { "X-Reachly": "1", "X-Reachly-Workspace": current.id },
        data: { password, confirm: slug },
      });
      if (!removed.ok())
        throw Error(
          "Could not remove private test data. Stop the isolated test server.",
        );
      console.log("Temporary workspace removed.");
    }
  } finally {
    await browser.close();
  }
}
