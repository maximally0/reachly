import { chromium } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdir, writeFile } from "node:fs/promises";
const origin = process.env.BASE_URL || "http://127.0.0.1:7788";
if (!["localhost", "127.0.0.1"].includes(new URL(origin).hostname))
  throw Error("Use an isolated local server.");
const browser = await chromium.launch({
  channel: process.env.BROWSER_CHANNEL || "chrome",
  headless: true,
});
const out = process.env.INSPECT_DIR || ".cache/inspection";
await mkdir(out, { recursive: true });
const report = [],
  errors = [];
const ctx = await browser.newContext({
  reducedMotion: "reduce",
  viewport: { width: 1440, height: 960 },
  locale: "en-US",
});
const page = await ctx.newPage();
page.setDefaultTimeout(12000);
page.on("response", (r) => {
  if (r.status() >= 400)
    errors.push(
      r.status() +
        " " +
        r.url().split("?")[0] +
        " during " +
        page.url().replace(origin, ""),
    );
});
page.on("pageerror", (e) => errors.push(e.message));
page.on("console", (m) => {
  if (m.type() === "error") errors.push(m.text().slice(0, 200));
});
const audit = async (label, width, withAxe) => {
  const name = label.replaceAll("/", "-") || "home";
  await page.waitForTimeout(220);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({
    path: out + "/" + name + "-" + width + ".png",
    animations: "disabled",
  });
  const metrics = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clipped: [...document.querySelectorAll("main,main *")]
      .filter((el) => {
        const box = el.getBoundingClientRect();
        if (
          !box.width ||
          el.closest(
            ".table-scroll,.split-list,.graph,[aria-hidden=true],svg,.hero-plate,.wordmark-zone",
          )
        )
          return false;
        return box.right > innerWidth + 2 || box.left < -2;
      })
      .map((el) => el.tagName + "." + el.className)
      .slice(0, 10),
    h1: document.querySelector("main h1")?.textContent,
    body: document.body.innerText.length,
  }));
  const violations = withAxe
    ? (
        await new AxeBuilder({ page })
          .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
          .analyze()
      ).violations.map((v) => ({
        id: v.id,
        impact: v.impact,
        count: v.nodes.length,
        items: v.nodes
          .slice(0, 200)
          .map((n) => [n.target.join(" "), n.failureSummary]),
      }))
    : [];
  const row = { name, width, ...metrics, violations };
  report.push(row);
  if (
    !metrics.h1 ||
    metrics.scrollWidth > width + 2 ||
    metrics.clipped.length ||
    violations.length
  )
    console.log(
      name,
      width,
      metrics.scrollWidth,
      metrics.clipped.slice(0, 2),
      violations.map((v) => v.id + ":" + v.count),
    );
  await writeFile(
    out + "/report.json",
    JSON.stringify({ report, errors }, null, 2),
  );
};
try {
  for (const width of (process.env.WIDTHS || "1440,390,768,320")
    .split(",")
    .map(Number)) {
    const axe = [1440, 390].includes(width) && process.env.SKIP_AXE !== "1";
    await page.setViewportSize({ width, height: width > 850 ? 960 : 844 });
    const suffix = origin.endsWith(":3777") ? "" : "/";
    if (process.env.FULL) {
      for (const target of ["", "docs", "gallery"]) {
        await page.goto(origin + "/" + target + (target ? suffix : ""), {
          timeout: 90000,
        });
        await page.waitForTimeout(700);
        await audit(target, width, axe);
      }
    }
    await page.goto(origin + "/app" + suffix, { timeout: 90000 });
    await page
      .getByRole("button", { name: "Explore the demo" })
      .waitFor({ timeout: 30000 });
    await audit("welcome", width, axe);
    await page.getByRole("button", { name: "Explore the demo" }).click();
    await page.locator(".sky-banner").waitFor();
    const lead = (await page.request.get(origin + "/api/leads")).ok()
      ? await page.evaluate(
          async () =>
            (await (await fetch("/api/leads")).json()).find((l) =>
              l.name.startsWith("Amara"),
            ).id,
        )
      : "";
    for (const route of [
      "overview",
      "discover",
      "prospects",
      "prospects/" + lead,
      "enrichment",
      "signals",
      "drafts",
      "campaigns",
      "campaigns/new",
      "inbox",
      "workflows",
      "analytics",
      "activity",
      "settings",
      "settings/providers",
      "settings/mail",
      "settings/access",
      "settings/data",
      "settings/suppression",
    ]) {
      await page.evaluate((path) => (window.location.hash = path), route);
      await page.locator(".view-" + route.split("/")[0]).waitFor();
      await audit(
        route === "prospects/" + lead ? "profile" : route,
        width,
        axe,
      );
    }
    const menu = page.getByRole("button", { name: "Open navigation" });
    if (await menu.isVisible()) await menu.click();
    await page.getByRole("button", { name: "Exit demo" }).click();
    await page.getByRole("button", { name: "Explore the demo" }).waitFor();
  }
  console.log(
    "Screens",
    report.length,
    "console errors",
    errors.length,
    errors.slice(0, 2),
  );
  if (
    errors.length ||
    report.some(
      (r) =>
        !r.h1 ||
        r.scrollWidth > r.width + 2 ||
        r.clipped.length ||
        r.violations.length,
    )
  )
    process.exitCode = 1;
} finally {
  await browser.close();
}
