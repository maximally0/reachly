import { expect, test, type Page } from "@playwright/test";

async function demo(p: Page, hash = "") {
  await p.goto("/app/" + hash);
  await p.getByRole("button", { name: "Explore the demo" }).click();
  await expect(p.locator(".demo-flag")).toBeVisible();
}
async function visit(p: Page, hash: string) {
  await p.evaluate((path) => (window.location.hash = path), hash);
  await expect(p.locator(".view-" + hash.split("/")[0])).toBeVisible();
}
test("landing → demo → discovery → research → enrichment → approval → simulation → reply", async ({
  page: p,
}) => {
  const errors: string[] = [];
  p.on("pageerror", (e) => errors.push(e.message));
  await p.goto("/");
  await p.getByRole("link", { name: "Get started" }).first().click();
  await p.getByRole("button", { name: "Explore the demo" }).click();
  await p.getByText("Discover prospects", { exact: true }).click();
  await p.getByRole("button", { name: "Find companies" }).click();
  await p.getByRole("checkbox", { name: "Select Park Avenue Counsel" }).check();
  await p.getByRole("button", { name: "Save 1 to list" }).click();
  await expect(
    p.getByRole("heading", { name: "Park Avenue Counsel", level: 1 }),
  ).toBeVisible();
  await p.getByRole("button", { name: "Run research" }).click();
  await expect(
    p.locator(".source-entry").getByText("About the practice"),
  ).toBeVisible();
  await p.getByRole("button", { name: "Enrich", exact: true }).click();
  await expect(
    p.getByText("sam@parkave.example", { exact: true }).first(),
  ).toBeVisible();
  await p.getByRole("button", { name: "Verify", exact: true }).click();
  await expect(p.getByText("Simulated check", { exact: false })).toBeVisible();
  await p.getByRole("button", { name: "Record basis" }).click();
  await p.getByLabel("Basis for contact").fill("Fictional test");
  await p.getByRole("button", { name: "Save prospect" }).click();
  await expect(p.getByRole("dialog")).toHaveCount(0);
  await p.getByRole("button", { name: "Create draft", exact: true }).click();
  await p
    .getByLabel("Message body")
    .fill("Hi Sam, would a sample document checklist help?");
  await p.getByRole("button", { name: "Approve draft" }).click();
  await p.getByRole("link", { name: "Use in campaign" }).click();
  await p.getByLabel("Campaign name").fill("First simulation");
  await p.getByRole("button", { name: "Add a follow-up" }).click();
  await p
    .getByLabel("Message for all selected recipients")
    .fill("A short follow-up.");
  await p.getByRole("button", { name: "Save for review" }).click();
  await p.getByRole("button", { name: "Run simulation" }).click();
  await p.getByLabel("Type SIMULATE").fill("SIMULATE");
  await p.getByRole("button", { name: "Confirm simulation" }).click();
  await p.getByRole("button", { name: "Record response" }).click();
  await p
    .getByLabel("Message or delivery report")
    .fill("Please send a sample.");
  await p
    .getByRole("dialog")
    .getByRole("button", { name: "Record response" })
    .click();
  await expect(
    p.getByText("Please send a sample.", { exact: true }).last(),
  ).toBeVisible();
  await p.getByRole("button", { name: "Suggest template" }).click();
  await p.getByRole("button", { name: "Use suggestion" }).click();
  await p.getByRole("button", { name: "Review reply" }).click();
  await p.getByLabel("Type SIMULATE").fill("SIMULATE");
  await p.getByRole("button", { name: "Confirm simulation" }).click();
  await expect(p.locator(".bubble.out")).toHaveCount(2);
  expect(errors).toEqual([]);
});

test("workflow template, keyboard order, dry run, execution, waiting for approval", async ({
  page: p,
}) => {
  await p.goto("/gallery/");
  await p.getByLabel("Search templates").fill("immigration");
  await p.getByRole("link", { name: "Use workflow" }).click();
  await p.getByRole("button", { name: "Explore the demo" }).click();
  const move = p.getByRole("button", { name: "Move step 3 up", exact: true });
  await move.focus();
  await p.keyboard.press("Enter");
  await expect(p.locator(".r-node").nth(1)).toContainText("Enrich");
  await p
    .getByRole("button", { name: "Move step 2 down", exact: true })
    .click();
  await p.getByRole("button", { name: "Back to workflow settings" }).click();
  const target = p.getByLabel("Manual run target");
  await target.selectOption({ label: "Amara Law Group" });
  await p.getByRole("button", { name: "Preview run" }).click();
  await expect(p.getByRole("heading", { name: "Dry run" })).toBeVisible();
  await p.getByRole("button", { name: "Run workflow" }).click();
  await p
    .getByRole("link", { name: "Continue review" })
    .click({ timeout: 28000 });
  await expect(p.getByRole("button", { name: "Approve draft" })).toBeVisible();
});

test("private workspace, transactional CSV, data export, scoped credentials and deletion", async ({
  page: p,
}) => {
  await p.goto("/app/");
  await p.getByRole("button", { name: "Create a workspace" }).click();
  await p.getByLabel("Workspace name").fill("Private Review");
  await p.getByLabel("Passphrase").fill("an isolated test phrase");
  await p.getByRole("button", { name: "Create workspace" }).click();
  await expect(p.getByRole("heading", { name: "Get started" })).toBeVisible();
  await p.getByRole("link", { name: "Import CSV" }).click();
  await p
    .getByLabel("Or paste CSV")
    .fill("name,domain,industry\nPrivate Studio,studio.example,Design");
  await p.getByRole("button", { name: "Import companies" }).click();
  await p.getByRole("link", { name: /Private Studio/ }).click();
  await p.getByRole("button", { name: "Create draft" }).click();
  await expect(p.getByLabel("Message body")).toHaveValue(/Private Studio/);
  await visit(p, "settings/access");
  await p.getByLabel("Key name").fill("Test key");
  await p.getByRole("button", { name: "Generate key" }).click();
  await expect(p.getByRole("dialog").locator("code")).toContainText("rl_");
  await p.keyboard.press("Escape");
  await p.getByRole("button", { name: "Revoke", exact: true }).click();
  await p.getByRole("button", { name: "Revoke key" }).click();
  await visit(p, "settings/data");
  const [file] = await Promise.all([
    p.waitForEvent("download"),
    p.getByRole("link", { name: "Workspace JSON" }).click(),
  ]);
  expect(file.suggestedFilename()).toBe("reachly-workspace.json");
  await p.getByRole("button", { name: "Change passphrase" }).click();
  await p.getByLabel("Current passphrase").fill("an isolated test phrase");
  await p.getByLabel(/^New passphrase/).fill("an updated isolated test phrase");
  await p
    .getByLabel("Repeat new passphrase")
    .fill("an updated isolated test phrase");
  await p.getByRole("button", { name: "Save new passphrase" }).click();
  await expect(p.getByRole("dialog")).toHaveCount(0);
  await p.getByRole("button", { name: "Delete workspace" }).click();
  await p.getByLabel("Type private-review").fill("private-review");
  await p.getByLabel("Passphrase").fill("an updated isolated test phrase");
  await p.getByRole("button", { name: "Delete permanently" }).click();
  await expect(
    p.getByRole("heading", { name: "Welcome to Reachly" }),
  ).toBeVisible();
});

test("mobile keyboard navigation, search, modal escape, print report", async ({
  page: p,
}) => {
  await p.setViewportSize({ width: 390, height: 844 });
  await demo(p);
  await p.getByRole("button", { name: "Open navigation" }).click();
  await p
    .getByRole("dialog")
    .getByRole("link", { name: "Prospects", exact: true })
    .click();
  await p.keyboard.press("Control+k");
  await p.getByRole("searchbox", { name: /Search pages/ }).fill("Amara");
  await p.keyboard.press("Enter");
  await p.getByRole("button", { name: "Edit", exact: true }).click();
  await p.keyboard.press("Escape");
  await expect(p.getByRole("dialog")).toHaveCount(0);
  expect(
    await p.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await p.emulateMedia({ media: "print" });
  expect((await p.pdf({ format: "A4" })).length).toBeGreaterThan(10000);
});

test("docs search, guide navigation and JSON template download", async ({
  page: p,
}) => {
  await p.goto("/docs/");
  await p.getByRole("searchbox").fill("MCP");
  await p.getByRole("link", { name: "MCP server", exact: true }).click();
  await expect(p.locator("main code")).toContainText("engine.mcp_server");
  await p.getByRole("link", { name: "Templates", exact: true }).click();
  const [file] = await Promise.all([
    p.waitForEvent("download"),
    p.getByRole("link", { name: "JSON for Immigration law" }).click(),
  ]);
  expect(file.suggestedFilename()).toBe("immigration.json");
});
test("campaign editing, pause and resume, explicit stop and an empty queue", async ({
  page: p,
}) => {
  await demo(p, "#campaigns/new");
  await p.getByLabel("Campaign name").fill("A future send");
  await p.locator(".draft-select input").first().check();
  await p.getByLabel("Start time").fill("2099-01-10T09:30");
  await p.getByRole("button", { name: "Save for review" }).click();
  await p.getByRole("link", { name: "Edit sequence" }).click();
  await expect(p.getByLabel("Campaign name")).toHaveValue("A future send");
  await p.getByLabel("Campaign name").fill("A reviewed schedule");
  await p.getByRole("button", { name: "Save for review" }).click();
  await expect(
    p.getByRole("heading", { name: "A reviewed schedule" }),
  ).toBeVisible();
  await p.getByRole("button", { name: "Run simulation" }).click();
  await p.getByLabel("Type SIMULATE").fill("SIMULATE");
  await p.getByRole("button", { name: "Confirm simulation" }).click();
  await expect(p.getByText("1 pending", { exact: true })).toBeVisible();
  await p.getByRole("button", { name: "Pause", exact: true }).click();
  await p.getByRole("button", { name: "Resume", exact: true }).click();
  await p.getByLabel("Type SIMULATE").fill("SIMULATE");
  await p.getByRole("button", { name: "Confirm simulation" }).click();
  await p.getByRole("button", { name: "Stop", exact: true }).click();
  await p.getByLabel("Type STOP").fill("STOP");
  await p.getByRole("button", { name: "Stop sequence" }).click();
  await expect(p.getByText("Stopped", { exact: true })).toBeVisible();
  await visit(p, "campaigns");
  await expect(p.getByText("No pending deliveries")).toBeVisible();
  await p.getByLabel("Campaign status").selectOption("stopped");
  await expect(p.locator("tbody tr")).toHaveCount(1);
});
test("workflow import disables schedules, retains branch targets, and exports no records", async ({
  page: p,
}) => {
  await demo(p, "#workflows");
  await p.getByRole("button", { name: "Import", exact: true }).click();
  const definition = {
    name: "Qualification",
    interval: 24,
    tag: "O-1 · Founders",
    nodes: [
      { op: "condition", field: "confirmed", otherwise: 3 },
      { op: "research" },
      { op: "analyze" },
      { op: "tag", text: "Follow-up" },
    ],
  };
  await p.getByLabel("Workflow JSON", { exact: true }).setInputFiles({
    name: "flow.json",
    mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify(definition)),
  });
  await expect(p.getByRole("button", { name: "Manual trigger" })).toBeVisible();
  await expect(p.getByLabel("Name", { exact: true })).toHaveValue(
    "Qualification",
  );
  await expect(p.locator(".branch-paths path")).toHaveCount(1);
  await p.getByRole("button", { name: "Move step 3 down" }).click();
  await p.getByRole("button", { name: "No → Step 4" }).click();
  await expect(
    p.getByRole("heading", { name: "Step 4 · Analyze" }),
  ).toBeVisible();
  await p.getByRole("button", { name: "Save", exact: true }).click();
  const [file] = await Promise.all([
    p.waitForEvent("download"),
    p.getByRole("button", { name: "Export workflow JSON" }).click(),
  ]);
  const stream = await file.createReadStream();
  let content = "";
  for await (const chunk of stream) content += chunk.toString();
  const obj = JSON.parse(content);
  expect(obj.interval).toBe(0);
  expect(obj.nodes[0].otherwise).toBe(4);
  expect(Object.keys(obj).sort()).toEqual([
    "interval",
    "limit",
    "min_score",
    "name",
    "nodes",
    "query",
    "tag",
  ]);
  expect(content).not.toContain("amara-law.example");
});
test("sign-out clears other open tabs before another workspace can render", async ({
  page: p,
  context,
}) => {
  await demo(p);
  const other = await context.newPage();
  await other.goto("/app/#prospects");
  await expect(other.locator(".view-prospects")).toBeVisible();
  await p.getByRole("button", { name: "Exit demo" }).click();
  await expect(
    p.getByRole("heading", { name: "Welcome to Reachly" }),
  ).toBeVisible();
  await expect(other.locator(".studio")).toHaveCount(0, { timeout: 4000 });
  await expect(other.locator("main [role=alert]")).toContainText(
    "session changed in another tab",
  );
  await other.getByRole("button", { name: "Reload" }).click();
  await expect(
    other.getByRole("heading", { name: "Welcome to Reachly" }),
  ).toBeVisible();
  await other.close();
});

test("reopening a saved discovery restores its original search and results", async ({
  page: p,
}) => {
  await demo(p);
  await visit(p, "discover");
  const terms = p.getByLabel("Ideal customer profile");
  for (const q of [
    "US design studios with 30 employees",
    "Recruiting agencies in Germany",
  ]) {
    await terms.fill(q);
    await p.getByRole("button", { name: "Find companies" }).click();
    await expect(p.locator(".results p.quiet").first()).toHaveText(q);
  }
  await p.getByText("Recent searches", { exact: true }).click();
  await p.getByRole("button", { name: /US design studios/ }).click();
  await expect(terms).toHaveValue("US design studios with 30 employees");
  await expect(p.locator(".results p.quiet").first()).toHaveText(
    "US design studios with 30 employees",
  );
});
test("a manually saved company opens its profile and cancel returns to the directory", async ({
  page: p,
}) => {
  await demo(p);
  const companies = p
    .getByRole("link", { name: "Prospects", exact: true })
    .first();
  await companies.click();
  const add = p.getByRole("link", { name: "Add prospect", exact: true });
  await add.click();
  await p
    .getByRole("dialog")
    .getByRole("button", { name: "Cancel", exact: true })
    .click();
  await expect(p).toHaveURL(/#prospects$/);
  await add.click();
  const form = p.getByRole("dialog");
  await form.getByLabel("Company", { exact: true }).fill("Example Studio");
  await form
    .getByLabel("Domain", { exact: true })
    .fill("studio-manual.example.org");
  await form.getByRole("button", { name: "Save prospect" }).click();
  await expect(p).toHaveURL(/#prospects\/[a-f0-9]{24}$/);
  await expect(
    p.getByRole("heading", { level: 1, name: "Example Studio" }),
  ).toBeInViewport();
  await expect(p.getByRole("dialog")).toHaveCount(0);
  await expect(p.getByRole("button", { name: "Run research" })).toBeVisible();
  await p.reload();
  await expect(
    p.getByRole("heading", { level: 1, name: "Example Studio" }),
  ).toBeVisible();
});
