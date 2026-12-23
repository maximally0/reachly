// Only started by the local TLS acceptance fixture. All changes use the real UI.
import { chromium, expect } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { randomBytes } from "node:crypto";
import { strict as assert } from "node:assert";

const origin = process.env.FIXTURE_ORIGIN;
const header = process.env.FIXTURE_HEADER;
const password = process.env.FIXTURE_PASSWORD;
assert(
  /^http:\/\/127\.0\.0\.1:\d{4,5}$/.test(origin) &&
    /^[0-9a-f]{48}$/.test(header) &&
    password,
);
delete process.env.FIXTURE_HEADER;
delete process.env.FIXTURE_PASSWORD;
const browser = await chromium.launch({
  channel: process.env.BROWSER_CHANNEL || "chrome",
});
const ctx = await browser.newContext({
  baseURL: origin,
  viewport: { width: 1340, height: 900 },
  reducedMotion: "reduce",
  extraHTTPHeaders: { "x-reachly-fixture": header },
  serviceWorkers: "block",
});
const p = await ctx.newPage();
const unexpected = [];
await ctx.route("**/*", async (r) => {
  if (new URL(r.request().url()).origin === origin) return r.continue();
  unexpected.push("external request");
  await r.abort();
});
p.on("pageerror", () => unexpected.push("page exception"));
p.setDefaultTimeout(12000);
const state = async () => {
  const r = await ctx.request.get("/api/state", { maxRedirects: 0 });
  assert(r.ok());
  return r.json();
};
const button = (name) => p.getByRole("button", { name, exact: true });
const navigate = async (name) =>
  p.getByRole("link", { name, exact: true }).first().click();
const waitFor = async (check) =>
  expect.poll(async () => check(await state()), { timeout: 16000 }).toBe(true);
const screen = async (name) => {
  await mkdir(".cache/mail-browser", { recursive: true });
  await p.screenshot({
    path: ".cache/mail-browser/" + name + ".png",
    animations: "disabled",
  });
};
let stage = "create";
try {
  await p.goto("/app/");
  await p.getByRole("button", { name: /Create a workspace/ }).click();
  await p.getByLabel("Workspace name").fill("Fixture Studio");
  await p.getByLabel("Passphrase").fill(randomBytes(20).toString("hex"));
  await button("Create workspace").click();
  await p.getByRole("heading", { name: "Get started" }).waitFor();
  const initial = await state();
  assert(
    !initial.workspace.demo &&
      !initial.account.length &&
      !initial.message.length &&
      !initial.lead.length,
  );
  stage = "sender";
  await navigate("Settings");
  await p.getByLabel("Sender or organization").fill("Ari");
  await p.getByLabel("Business postal address").fill("1 Example Lane");
  await button("Save settings").click();
  await waitFor((d) => d.workspace.settings.address === "1 Example Lane");
  stage = "mailbox";
  await p.getByText("Mailboxes", { exact: true }).click();
  await button("Connect account").click();
  const dialog = p.getByRole("dialog");
  await dialog.getByLabel("From name").fill("Ari");
  await dialog
    .getByLabel("Email", { exact: true })
    .fill("ari@workspace.example");
  await dialog.getByLabel("SMTP host").fill("smtp.workspace.example");
  await dialog.getByRole("combobox", { name: /^Port/ }).selectOption("465");
  await dialog.getByLabel(/App password/).fill(password);
  await dialog.getByLabel(/IMAP host/).fill("imap.workspace.example");
  await button("Connect and test").click();
  await waitFor((d) =>
    d.jobs.some((j) => j.action === "test_account" && j.status === "failed"),
  );
  const rejected = await state();
  assert(
    !rejected.account[0].tested && !JSON.stringify(rejected).includes(password),
  );
  stage = "retest";
  await button("Test connection").click();
  await waitFor((d) => Boolean(d.account[0].tested && d.account[0].imap));
  await expect(p.locator(".account-row")).toContainText(/connected/i, {
    timeout: 15000,
  });
  await screen("connected");
  stage = "prospect";
  await navigate("Prospects");
  await navigate("Add prospect");
  await dialog.getByLabel("Company", { exact: true }).fill("Example Studio");
  await dialog
    .getByLabel("Domain", { exact: true })
    .fill("business.example.org");
  await dialog.getByLabel("Business email").fill("lee@business.example.org");
  await dialog.getByLabel("Basis for contact").fill("Fictional test record");
  await button("Save prospect").click();
  await p.getByRole("heading", { level: 1, name: "Example Studio" }).waitFor();
  stage = "verification";
  await button("Verify").click();
  await waitFor(
    (d) => d.lead[0].verification === "unknown" && d.verification.length === 1,
  );
  stage = "draft";
  await button("Create draft").click();
  await p
    .getByLabel("Message body")
    .fill("Can I send a short example for the team?");
  await button("Approve draft").click();
  await navigate("Use in campaign");
  stage = "review";
  await p.getByLabel("Campaign name").fill("Local private acceptance");
  await button("Add a follow-up").click();
  await p
    .getByLabel("Message for all selected recipients")
    .fill("Did you see the example?");
  const unknown = p.getByRole("checkbox", { name: /Include inconclusive/ });
  await expect(unknown).not.toBeChecked();
  await unknown.check();
  await button("Save for review").click();
  await expect(button("Test to self")).toBeEnabled({ timeout: 12000 });
  await expect(button("Launch campaign")).toBeEnabled({ timeout: 12000 });
  const reviewed = await state();
  assert(
    !reviewed.message.length &&
      reviewed.lead[0].email === "lee@business.example.org",
  );
  assert(
    reviewed.account.length === 1 &&
      reviewed.account[0].email === "ari@workspace.example",
  );
  await screen("review");
  stage = "test to sender";
  await button("Test to self").click();
  await expect(dialog).toContainText("ari@workspace.example");
  await dialog.getByLabel("Type TEST").fill("TEST");
  await button("Confirm test").click();
  await waitFor((d) =>
    d.jobs.some((j) => j.action === "test_send" && j.status === "done"),
  );
  stage = "activation";
  await button("Launch campaign").click();
  await expect(dialog).toContainText("lee@business.example.org");
  await expect(dialog).toContainText("1 recipient · up to 2 messages.");
  await dialog.getByLabel("Type SEND 1").fill("SEND 1");
  await screen("confirm");
  await button("Activate live sending").click();
  await waitFor((d) =>
    d.message.some(
      (m) => m.classification === "campaign" && m.status === "sent",
    ),
  );
  stage = "sync";
  await navigate("Inbox");
  await button("Sync inbox").click();
  await waitFor((d) =>
    d.message.some((m) => m.classification === "reply" && m.direction === "in"),
  );
  const reply = await state();
  assert.equal(reply.thread.length, 1);
  assert(
    reply.server_time >= reply.message.find((m) => m.direction === "in").date,
  );
  assert.equal(reply.lead[0].stage, "Replied");
  assert(
    !reply.suppression.length && !JSON.stringify(reply).includes(password),
  );
  await expect(p.getByText(/Can you share an example/).last()).toBeVisible({
    timeout: 12500,
  });
  await screen("reply");
  assert.deepEqual(unexpected, []);
  console.log(
    "Private workspace → TLS test → reviewed activation → IMAP reply passed.",
  );
} catch (error) {
  console.error("Failed at " + stage + ": " + error.name);
  const message = error.message
    .replaceAll(password, "[private]")
    .replaceAll(header, "[private]");
  console.error(message.slice(0, 420));
  if (!["mailbox", "create"].includes(stage)) await screen("failure");
  process.exitCode = 1;
} finally {
  await browser.close();
}
