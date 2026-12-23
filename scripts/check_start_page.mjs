// Check the local handoff without launching a program or visiting an external site.
import { chromium } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdir } from "node:fs/promises";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { strict as assert } from "node:assert";
const file = resolve(
  process.argv.includes("--preview")
    ? ".cache/preview/START-HERE.html"
    : "release/START-HERE.html",
);
const out = ".cache/preview";
await mkdir(out, { recursive: true });
const browser = await chromium.launch({
  channel: process.env.BROWSER_CHANNEL || "chrome",
});
try {
  for (const width of [1440, 768, 390, 320]) {
    const context = await browser.newContext({
      viewport: { width, height: width > 900 ? 1000 : 820 },
    });
    const page = await context.newPage();
    const errors = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(msg.text().slice(0, 120));
    });
    page.on("request", (r) => {
      if (!r.url().startsWith("file:")) errors.push(r.resourceType());
    });
    await page.goto(pathToFileURL(file).href);
    await page.getByRole("heading", { name: /Your outbound/ }).waitFor();
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({
      path: out + "/start-" + width + ".png",
      fullPage: true,
    });
    const [w, img, links] = await page.evaluate(() => [
      document.documentElement.scrollWidth,
      document.images[0].naturalWidth,
      document.links.length,
    ]);
    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    console.log(
      width,
      w,
      img,
      links,
      errors,
      results.violations.map((v) => [
        v.id,
        v.nodes.map((n) => n.target.join(" ").slice(0, 160)),
      ]),
    );
    assert(
      w <= width &&
        img >= 1000 &&
        links >= 12 &&
        !errors.length &&
        !results.violations.length,
    );
    await context.close();
  }
} catch (error) {
  console.error(error.name, error.message.slice(0, 280));
  process.exitCode = 1;
} finally {
  await browser.close();
}
