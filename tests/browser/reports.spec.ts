import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdir, readFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";

test("summaries contain only selected fields and work as offline HTML and printable pages", async ({
  page: p,
  context,
}) => {
  const dir = resolve(".cache/tmp/pdfs");
  await mkdir(dir, { recursive: true });
  const errors: string[] = [];
  p.on("pageerror", (e) => errors.push(e.name));
  await p.addInitScript(() => {
    window.print = () => document.body.setAttribute("data-printed", "true");
  });
  await p.goto("/app/");
  await p.getByRole("button", { name: "Explore the demo" }).click();
  await expect(p.locator(".demo-flag")).toBeVisible();
  const data = await (await p.request.get("/api/state")).json();
  const company = data.lead.find((l: { name: string }) =>
    l.name.startsWith("Amara"),
  );
  const routes: Record<string, string> = {
    company: "prospects/" + company.id,
    campaign: "campaigns/" + data.campaign[0].id,
    analytics: "analytics",
  };
  const privateText = [
    ...data.lead.flatMap((l: { email: string; basis: string }) => [
      l.email,
      l.basis,
    ]),
    data.workspace.id,
    data.account[0].email,
    data.message[0].body,
    data.draft[0].body,
  ].filter((x) => x.length > 5);
  for (const [key, path] of Object.entries(routes)) {
    await p.evaluate((route) => {
      document.body.removeAttribute("data-printed");
      window.location.hash = route;
    }, path);
    await expect(p.locator(".view-" + path.split("/")[0])).toBeVisible();
    await p.getByRole("button", { name: "Print / PDF" }).click();
    const dialog = p.getByRole("dialog", { name: "Report preview" });
    await expect(dialog).toBeVisible();
    await expect(dialog.locator(".rpt")).toContainText("Fictional demo data");
    await expect(dialog.locator(".rpt")).not.toContainText("@");
    await p.screenshot({
      path: dir + "/" + key + "-preview.png",
      animations: "disabled",
    });
    const violations = (
      await new AxeBuilder({ page: p })
        .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
        .analyze()
    ).violations;
    expect
      .soft(
        violations.map((v) => [v.id, v.nodes.slice(0, 2).map((n) => n.target)]),
      )
      .toEqual([]);
    const [download] = await Promise.all([
      p.waitForEvent("download"),
      dialog.getByRole("button", { name: "Save HTML" }).click(),
    ]);
    const file = resolve(dir, key + ".html");
    await download.saveAs(file);
    expect(download.suggestedFilename()).toBe("reachly-demo-" + key + ".html");
    const content = await readFile(file, "utf8");
    expect(content).not.toContain("<script");
    for (const text of privateText) expect(content).not.toContain(text);
    const copy = await context.newPage();
    const remote: string[] = [];
    copy.on("request", (request) => {
      if (!request.url().startsWith("file:"))
        remote.push(request.resourceType());
    });
    await copy.setViewportSize({ width: 360, height: 800 });
    await copy.goto(pathToFileURL(file).href);
    await expect(copy.getByRole("article")).toContainText(
      "Fictional demo data",
    );
    expect(
      await copy.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(360);
    expect(remote).toEqual([]);
    await copy.close();
    await dialog.getByRole("button", { name: "Print or save PDF" }).click();
    await expect(p.locator("body")).toHaveAttribute("data-printed", "true");
    await expect(dialog).toHaveCount(0);
    await p.emulateMedia({ media: "print" });
    await expect(p.locator(".studio")).toBeHidden();
    await expect(p.locator(".reachly-print")).toBeVisible();
    const pdf = await p.pdf({
      format: "A4",
      path: resolve(dir, key + ".pdf"),
      printBackground: true,
      tagged: true,
    });
    expect(pdf.length).toBeGreaterThan(10000);
    await p.emulateMedia({ media: "screen" });
  }
  expect(errors).toEqual([]);
});
