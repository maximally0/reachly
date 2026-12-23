import { expect, test, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdir } from "node:fs/promises";

async function audit(page: Page, label: string) {
  await page.evaluate(() => document.fonts.ready);
  const width = page.viewportSize()!.width;
  const path = ".cache/private-checks";
  await mkdir(path, { recursive: true });
  await page.screenshot({
    path: path + "/" + label + "-" + width + ".png",
    animations: "disabled",
  });
  const result = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  const violations = result.violations.map((v) => [
    v.id,
    v.nodes.slice(0, 4).map((n) => [n.target, n.failureSummary]),
  ]);
  expect.soft(violations, label).toEqual([]);
  const overflow = await page.evaluate(() => {
    const boxes = [
      document.documentElement,
      ...document.querySelectorAll("dialog[open]"),
    ];
    return boxes
      .filter((node) => node.scrollWidth > node.clientWidth + 1)
      .map((node) => node.tagName);
  });
  expect.soft(overflow, label).toEqual([]);
}

for (const width of [1440, 360]) {
  test("private setup and empty states at " + width, async ({ page: p }) => {
    test.setTimeout(120000);
    await p.setViewportSize({ width, height: width > 500 ? 960 : 780 });
    await p.goto("/app/");
    await p.getByRole("button", { name: "Sign in" }).click();
    await p.getByLabel("Workspace ID").fill("missing-example-" + width);
    await p.getByLabel("Passphrase").fill("a fictional passphrase");
    await p.getByLabel("Passphrase").press("Enter");
    await expect(p.getByRole("main").getByRole("alert")).toContainText(
      "Check your workspace",
    );
    await audit(p, "login-error");
    await p.reload();
    await p.getByRole("button", { name: "Create a workspace" }).click();
    await audit(p, "register");
    await p.getByLabel("Workspace name").fill("Field studies " + width);
    await p.getByLabel("Passphrase").fill("a fictional passphrase");
    await p.getByRole("button", { name: "Create workspace" }).click();
    await expect(p.getByRole("heading", { name: "Get started" })).toBeVisible();
    await audit(p, "first-run");
    for (const route of [
      "prospects",
      "drafts",
      "inbox",
      "enrichment",
      "signals",
      "campaigns",
      "analytics",
      "settings/providers",
      "settings/mail",
      "settings/data",
    ]) {
      await p.evaluate((r) => (window.location.hash = r), route);
      await p.locator(".view-" + route.split("/")[0]).waitFor();
      await p.waitForTimeout(125);
      await audit(p, route.replace("/", "-"));
      if (route === "settings/mail") {
        const connect = p.getByRole("button", { name: "Connect account" });
        await connect.click();
        const list = p.getByRole("dialog").getByLabel("Provider");
        for (const name of ["smtp", "google", "microsoft"]) {
          await list.selectOption(name);
          await audit(p, "mail-" + name);
        }
        await p.keyboard.press("Escape");
        await expect.soft(connect).toBeFocused({ timeout: 800 });
      } else if (route === "settings/providers") {
        const connect = p.getByRole("button", { name: /^Connect/ }).first();
        await connect.click();
        await expect(p.getByRole("dialog")).toBeVisible();
        await audit(p, "choose-model");
        await p.keyboard.press("Escape");
        await expect.soft(connect).toBeFocused({ timeout: 800 });
      }
    }
  });
}

test("keyboard navigation, dialog return and reflow at 200% equivalent", async ({
  page: p,
}) => {
  await p.setViewportSize({ width: 640, height: 400 });
  await p.goto("/app/");
  const enter = p.getByRole("button", { name: "Explore the demo" });
  await expect(enter).toBeVisible();
  for (
    let n = 0;
    n < 6 && !(await enter.evaluate((e) => e === document.activeElement));
    n++
  )
    await p.keyboard.press("Tab");
  await expect(enter).toBeFocused();
  await p.keyboard.press("Enter");
  const menu = p.getByRole("button", { name: "Open navigation" });
  await expect(menu).toBeVisible();
  await menu.focus();
  await p.keyboard.press("Enter");
  await expect(p.getByRole("dialog")).toBeVisible();
  await p.keyboard.press("Escape");
  await expect.soft(menu).toBeFocused({ timeout: 900 });
  const search = p.getByRole("button", { name: "Search", exact: true });
  await search.focus();
  await p.keyboard.press("Control+k");
  await expect.soft(p.getByRole("searchbox")).toBeFocused({ timeout: 900 });
  await p.keyboard.press("Escape");
  await expect.soft(search).toBeFocused({ timeout: 900 });
  await p.keyboard.press("Control+k");
  await p.getByRole("searchbox").fill("campaigns");
  await p.keyboard.press("Enter");
  await expect(p.locator(".view-campaigns")).toBeVisible();
  await expect(p.getByRole("dialog")).toHaveCount(0);
  await expect.soft(p.getByRole("main")).toBeFocused({ timeout: 900 });
  await audit(p, "campaigns-reflow");
  expect(
    await p.evaluate(
      () => matchMedia("(prefers-reduced-motion: reduce)").matches,
    ),
  ).toBe(true);
  await p.setViewportSize({ width: 320, height: 480 });
  await p.keyboard.press("Control+k");
  await audit(p, "quick-find-reflow");
  const dialog = p.getByRole("dialog");
  await expect(dialog).toBeVisible();
  for (let i = 0; i < 6; i++) {
    await p.keyboard.press("Tab");
    expect(
      await p.evaluate(
        () =>
          document.activeElement?.closest("dialog") !== null ||
          document.activeElement === document.body,
      ),
    ).toBe(true);
  }
});

test("lost connection on first visit displays recovery instructions", async ({
  page: p,
}) => {
  await p.route("**/api/session", (route) => route.abort("connectionfailed"));
  await p.goto("/app/");
  await expect(p.getByRole("main").getByRole("alert")).toContainText(
    "Could not reach",
  );
  await p.unroute("**/api/session");
  await p.reload();
  await p.getByRole("button", { name: "Explore the demo" }).click();
  await expect(p.locator(".demo-flag")).toBeVisible();
});
test("multilingual and unbroken company names keep reading direction and narrow reflow", async ({
  page: p,
}) => {
  await p.setViewportSize({ width: 320, height: 720 });
  await p.goto("/app/");
  await p.getByRole("button", { name: "Explore the demo" }).click();
  await expect(p.locator(".demo-flag")).toBeVisible();
  const name = "شركة الطيران 青空 🌍 " + "International".repeat(9);
  const result = await p.request.post("/api/leads", {
    headers: { "x-reachly": "1" },
    data: {
      name,
      domain: "aero.example",
      description: "研究と設計のチーム",
      industry: "تصميم",
      services: ["Design"],
    },
  });
  expect(result.ok()).toBeTruthy();
  const company = await result.json();
  await p.goto("/app/#prospects/" + company.lead.id);
  await p.reload();
  const title = p.getByRole("heading", { name, exact: true });
  await expect(title).toBeVisible();
  expect(await title.evaluate((el) => getComputedStyle(el).direction)).toBe(
    "rtl",
  );
  await audit(p, "long-company");
  await p.getByRole("button", { name: "Print / PDF" }).click();
  await expect(p.getByRole("dialog")).toContainText(name);
  await audit(p, "narrow-report");
});
test("recipient can review and submit an opt-out without JavaScript or external assets", async ({
  browser,
}) => {
  const context = await browser.newContext({
    javaScriptEnabled: false,
    viewport: { width: 390, height: 844 },
  });
  const p = await context.newPage();
  const network: string[] = [];
  const policy: string[] = [];
  p.on("request", (req) => {
    if (req.resourceType() !== "document") network.push(req.resourceType());
  });
  p.on("console", (msg) => {
    if (msg.text().includes("Content Security Policy")) policy.push(msg.type());
  });
  const response = await p.goto(
    "http://127.0.0.1:7797/unsubscribe/fictional-link",
  );
  expect(response?.headers()["cache-control"]).toBe("no-store");
  expect(response?.headers()["referrer-policy"]).toBe("no-referrer");
  await p.screenshot({ path: ".cache/private-checks/preferences-390.png" });
  const action = p.getByRole("button", { name: "Unsubscribe this address" });
  await p.keyboard.press("Tab");
  await expect(action).toBeFocused();
  await p.keyboard.press("Enter");
  await expect(
    p.getByRole("heading", { name: "This link is unavailable" }),
  ).toBeVisible();
  expect(await p.locator("body").textContent()).not.toContain("fictional-link");
  await p.screenshot({ path: ".cache/private-checks/missing-link-390.png" });
  expect(network).toEqual([]);
  expect(policy).toEqual([]);
  await context.close();
});
