import { expect, test, type Page } from "@playwright/test";
import { mkdir } from "node:fs/promises";

async function capture(p: Page, name: string) {
  await p.evaluate(() => document.fonts.ready);
  await mkdir(".cache/display", { recursive: true });
  await p.screenshot({
    path: ".cache/display/" + name + ".png",
    animations: "disabled",
  });
  expect
    .soft(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1,
      ),
      name,
    )
    .toBeTruthy();
  const obstructed = await p.evaluate(() => {
    return [...document.querySelectorAll<HTMLElement>("button,a[href],h1")]
      .filter((el) => {
        if (!el.offsetWidth || !el.offsetHeight || el.closest(".table-scroll"))
          return false;
        const css = getComputedStyle(el);
        return (
          (css.overflowX === "hidden" &&
            el.scrollWidth > el.clientWidth + 2 &&
            css.textOverflow !== "ellipsis") ||
          (css.overflowY === "hidden" && el.scrollHeight > el.clientHeight + 2)
        );
      })
      .map((el) => el.tagName + " " + el.innerText.slice(0, 40));
  });
  expect.soft(obstructed, name).toEqual([]);
}

test("touch users can reorder a node and inspect a dry run with reduced motion", async ({
  browser,
  baseURL,
}) => {
  const ctx = await browser.newContext({
    baseURL,
    viewport: { width: 390, height: 844 },
    isMobile: true,
    hasTouch: true,
    reducedMotion: "reduce",
  });
  try {
    const p = await ctx.newPage();
    await p.goto("/gallery/");
    await p.getByLabel("Search templates").fill("immigration");
    await p.getByRole("link", { name: "Use workflow" }).tap();
    await p.getByRole("button", { name: "Explore the demo" }).tap();
    await p.getByRole("button", { name: "Move step 3 up", exact: true }).tap();
    await expect(p.locator(".r-node").nth(1)).toContainText("Enrich");
    await p
      .getByRole("button", { name: "Move step 2 down", exact: true })
      .tap();
    await p.getByRole("button", { name: "Back to workflow settings" }).tap();
    await p
      .getByLabel("Manual run target")
      .selectOption({ label: "Amara Law Group" });
    await p.getByRole("button", { name: "Preview run" }).tap();
    await expect(p.getByRole("heading", { name: "Dry run" })).toBeVisible();
    await expect(p.getByRole("dialog")).toContainText("1 company.");
    await expect(p.getByRole("dialog")).toContainText(
      "1 draft · 1 enrichment lookup ·",
    );
    await capture(p, "touch-review");
  } finally {
    await ctx.close();
  }
});

test("system colors and increased text spacing preserve navigation and first actions", async ({
  page: p,
}) => {
  await p.setViewportSize({ width: 1280, height: 800 });
  await p.emulateMedia({ forcedColors: "active", reducedMotion: "reduce" });
  await p.goto("/app/");
  const enter = p.getByRole("button", { name: "Explore the demo" });
  await enter.focus();
  await capture(p, "forced-colors");
  await p.keyboard.press("Enter");
  await expect(p.locator(".demo-flag")).toBeVisible();
  await capture(p, "forced-overview");
  await p.emulateMedia({ forcedColors: "none", reducedMotion: "reduce" });
  await p.addStyleTag({
    content:
      "* {line-height:1.5 !important;letter-spacing:.12em !important;word-spacing:.16em !important;} p {margin-bottom:2em !important;}",
  });
  await p.setViewportSize({ width: 390, height: 844 });
  await capture(p, "space-overview");
  await p.getByRole("button", { name: "Open navigation" }).click();
  const find = p
    .getByRole("dialog")
    .getByRole("link", { name: "Discover", exact: true });
  await find.focus();
  await capture(p, "space-menu");
  await p.keyboard.press("Enter");
  await expect(p.getByRole("button", { name: "Find companies" })).toBeVisible();
  await capture(p, "space-discover");
  await p.getByRole("button", { name: "Find companies" }).click();
  const match = p.getByRole("checkbox", { name: "Select Park Avenue Counsel" });
  await match.check();
  await p.getByRole("button", { name: "Save 1 to list" }).click();
  await expect(
    p.getByRole("heading", { name: "Park Avenue Counsel", level: 1 }),
  ).toBeInViewport();
  await expect(p.getByRole("button", { name: "Run research" })).toBeVisible();
  await expect.poll(() => p.evaluate(() => window.scrollY)).toBe(0);
  await p.waitForTimeout(250);
  await capture(p, "space-profile");
});
