// Repeated cold-profile checks against a disposable loopback test server.
import { chromium } from "@playwright/test";
import { mkdir, writeFile } from "node:fs/promises";

const origin = new URL(process.env.BASE_URL || "http://127.0.0.1:7796");
if (
  !["localhost", "127.0.0.1"].includes(origin.hostname) ||
  origin.protocol !== "http:" ||
  origin.username ||
  origin.password ||
  origin.pathname !== "/" ||
  origin.hash ||
  origin.search
)
  throw Error("Choose the origin of a dedicated, loopback test installation.");
const browser = await chromium.launch({
  channel: process.env.BROWSER_CHANNEL || "chrome",
});
const runs = [];
const medians = [];
try {
  for (const throttle of [1, 4]) {
    for (let n = 0; n < 3; n++) {
      const ctx = await browser.newContext({
        locale: "en-US",
        viewport: { width: 1280, height: 800 },
        reducedMotion: "reduce",
      });
      const p = await ctx.newPage();
      const cdp = await ctx.newCDPSession(p);
      await cdp.send("Emulation.setCPUThrottlingRate", { rate: throttle });
      await cdp.send("Network.setCacheDisabled", { cacheDisabled: true });
      p.setDefaultTimeout(20000);
      const errors = [];
      p.on("pageerror", (err) => errors.push(err.name));
      p.on("request", (req) => {
        if (
          new URL(req.url()).origin !== origin.origin &&
          !req.url().startsWith("data:")
        )
          errors.push("off-origin");
      });
      await p.addInitScript(() => {
        window.paintSample = { largest: 0, shift: 0 };
        new PerformanceObserver((list) => {
          for (const entry of list.getEntries())
            window.paintSample.largest = Math.round(entry.startTime);
        }).observe({ type: "largest-contentful-paint", buffered: true });
        new PerformanceObserver((list) => {
          for (const entry of list.getEntries())
            if (!entry.hadRecentInput) window.paintSample.shift += entry.value;
        }).observe({ type: "layout-shift", buffered: true });
      });
      await p.goto(origin.origin + "/app/");
      const enter = p.getByRole("button", { name: "Explore the demo" });
      await enter.waitFor();
      const readyMs = await p.evaluate(() => Math.round(performance.now()));
      await p.evaluate(() => document.fonts.ready);
      await p.waitForLoadState("networkidle");
      await p.waitForTimeout(150);
      const stats = await p.evaluate(() => {
        const entries = [
          ...performance.getEntriesByType("navigation"),
          ...performance.getEntriesByType("resource"),
        ];
        return {
          fcpMs: Math.round(
            performance.getEntriesByName("first-contentful-paint")[0]
              ?.startTime || 0,
          ),
          largestPaintMs: window.paintSample.largest,
          shift: Number(window.paintSample.shift.toFixed(4)),
          transferKiB: Math.round(
            entries.reduce((sum, r) => sum + r.transferSize, 0) / 1024,
          ),
          requests: entries.length,
        };
      });
      const since = await p.evaluate(() => performance.now());
      await enter.click();
      await p.locator(".sky-banner").waitFor();
      const dashboardMs = await p.evaluate(
        (start) => Math.round(performance.now() - start),
        since,
      );
      await p.getByText("Discover prospects", { exact: true }).click();
      const search = p.getByRole("button", { name: "Find companies" });
      await search.waitFor();
      const before = await p.evaluate(() => performance.now());
      await search.click();
      await p.locator(".result-entry").first().waitFor();
      const discoveryMs = await p.evaluate(
        (start) => Math.round(performance.now() - start),
        before,
      );
      const exit = await ctx.request.post(origin.origin + "/api/logout", {
        data: {},
        headers: { "x-reachly": "1" },
      });
      if (!exit.ok() || errors.length || !stats.fcpMs || !stats.largestPaintMs)
        throw Error(
          "Did not complete the isolated check: " +
            JSON.stringify({ errors, stats }),
        );
      runs.push({ throttle, readyMs, dashboardMs, discoveryMs, ...stats });
      await ctx.close();
    }
    const set = runs.filter((r) => r.throttle === throttle);
    const result = Object.fromEntries(
      Object.keys(set[0]).map((key) => [
        key,
        set.map((r) => r[key]).sort((a, b) => a - b)[1],
      ]),
    );
    medians.push(result);
    console.log(JSON.stringify(result));
  }
  await mkdir(".cache", { recursive: true });
  await writeFile(
    ".cache/performance.json",
    JSON.stringify({ browser: browser.version(), runs, medians }, null, 2),
  );
} finally {
  await browser.close();
}
