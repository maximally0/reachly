/* Capture the real local workspace. Only the isolated sample session is permitted.
   Usage: node scripts/record-demo.mjs   |  node scripts/record-demo.mjs --render
   Run with tests/browser_server.py 7796 and a production out/ directory. */
import { chromium } from "@playwright/test";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { spawnSync } from "node:child_process";
import path from "node:path";

const out = ".cache/film",
  finished = "docs/launch";
const origin = "http://127.0.0.1:7796";
const width = 1440,
  height = 814,
  bar = 86;
await mkdir(out, { recursive: true });
await mkdir(finished, { recursive: true });
const chapters = [
  ["Explore", "Open a sample workspace. No sign-up or API keys.", 4.2],
  ["Discover", "Describe the companies you want to reach.", 6.6],
  ["Select", "Check why a company matched, then save it to a list.", 5.8],
  ["Research", "Read the brief and inspect the source material.", 4.2],
  ["Verify", "Find a contact and check the address.", 5.7],
  ["Review", "Record your basis for contacting this person.", 4.6],
  ["Draft", "Edit a first draft and approve the exact message.", 6.7],
  ["Campaign", "Choose a sending account and review the sequence.", 5.5],
  ["Preflight", "Check the recipient, then confirm the simulation.", 6.5],
  ["Inbox", "Record a reply and read the conversation in one place.", 7.3],
  ["Workflows", "Reuse these steps and keep approval in the loop.", 5.8],
  ["Report", "See the results in your own workspace.", 4.0],
];
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const pad = (n) => String(n).padStart(5, "0");
const channel = process.env.BROWSER_CHANNEL || "chrome";
const browser = await chromium.launch({ channel, headless: true });
async function capture() {
  const ctx = await browser.newContext({
    viewport: { width, height },
    deviceScaleFactor: 1,
    locale: "en-US",
    reducedMotion: "no-preference",
  });
  const page = await ctx.newPage();
  page.setDefaultTimeout(25000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await ctx.route("**/*", (route) =>
    new URL(route.request().url()).origin === origin
      ? route.continue()
      : route.abort(),
  );
  await page.goto(origin + "/app/");
  const by = (role, name) => page.getByRole(role, { name, exact: true });
  const button = (name) => by("button", name);
  const intro = page.getByRole("button", { name: "Explore the demo" });
  await intro.waitFor();
  await page.evaluate(() => document.fonts.ready);
  await page.evaluate(() => {
    const holder = document.createElement("div");
    holder.style.cssText =
      "width:30px;height:35px;position:fixed;left:0;top:0;pointer-events:none;z-index:2147483646;filter:drop-shadow(0 2px 3px #17365248)";
    holder.id = "tour-cursor";
    holder.innerHTML =
      '<svg width="26" height="32" viewBox="0 0 26 32"><path d="M2 2 L23 19 L13 19 L18 28 L13 30 L8 21 L2 27Z" fill="#11253f" stroke="white" stroke-width="2" stroke-linejoin="round"/></svg>';
    document.body.append(holder);
    window.addEventListener(
      "pointermove",
      (e) => {
        const target = document.querySelector("dialog[open]") || document.body;
        if (holder.parentElement !== target) target.appendChild(holder);
        holder.style.transform =
          "translate(" + (e.clientX - 2) + "px," + (e.clientY - 2) + "px)";
      },
      true,
    );
    window.addEventListener(
      "pointerdown",
      () => {
        const dot = document.createElement("div");
        dot.style.cssText =
          "position:absolute;top:-13px;left:-13px;width:30px;height:30px;background:#3e9bff59;border:2px solid #0b7af4;border-radius:50%";
        holder.prepend(dot);
        dot.animate(
          [
            { transform: "scale(.6)", opacity: 1 },
            { transform: "scale(2.1)", opacity: 0 },
          ],
          { duration: 400, easing: "ease-out" },
        ).onfinish = () => dot.remove();
      },
      true,
    );
  });
  let x = 1245,
    y = 683;
  await page.mouse.move(x, y);
  const cd = await ctx.newCDPSession(page);
  const frames = [],
    marks = [],
    pending = [];
  cd.on("Page.screencastFrame", ({ data, metadata, sessionId }) => {
    const index = frames.length;
    const name = pad(index) + ".jpg";
    frames.push({ name, at: metadata.timestamp || Date.now() / 1000 });
    pending.push(writeFile(path.join(out, name), Buffer.from(data, "base64")));
    void cd.send("Page.screencastFrameAck", { sessionId }).catch(() => {});
  });
  await cd.send("Page.startScreencast", {
    format: "jpeg",
    quality: 97,
    maxWidth: width,
    maxHeight: height,
    everyNthFrame: 1,
  });
  const mark = () => {
    marks.push(Date.now() / 1000);
    console.log(
      "Scene",
      marks.length,
      chapters[marks.length - 1][0],
      frames.length,
    );
  };
  const aim = async (target) => {
    await target.waitFor({ state: "visible" });
    await target.scrollIntoViewIfNeeded();
    await wait(120);
    const rect = await target.boundingBox();
    const tx = rect.x + rect.width * 0.54,
      ty = rect.y + rect.height * 0.55;
    const dx = tx - x,
      dy = ty - y;
    for (let i = 1; i <= 14; i++) {
      const t = (1 - Math.cos((i * Math.PI) / 14)) / 2;
      await page.mouse.move(x + dx * t, y + dy * t);
      await wait(20);
    }
    x = tx;
    y = ty;
    await wait(130);
  };
  const click = async (target) => {
    await aim(target);
    await target.click();
    await wait(480);
  };
  const enter = async (target, value, delay = 27) => {
    await click(target);
    await target.press("ControlOrMeta+a");
    await target.pressSequentially(value, { delay });
    await wait(300);
  };
  const nav = (name) =>
    page
      .getByRole("navigation", { name: "Workspace" })
      .getByRole("link", { name, exact: true });
  mark();
  await wait(1100);
  await click(intro);
  await page.locator(".sky-banner").waitFor();
  const scope = await page.request.get(origin + "/api/scope");
  if (!scope.ok() || !(await scope.json()).demo)
    throw Error("This recording must use the sample workspace.");
  await wait(1100);
  mark();
  await click(by("link", "Discover prospects"));
  await enter(
    page.getByLabel("Ideal customer profile"),
    "US immigration law firms with 5–30 employees working on O-1 and EB-1A visas",
    22,
  );
  await click(button("Find companies"));
  const target = by("checkbox", "Select Park Avenue Counsel");
  await target.waitFor();
  mark();
  await target.evaluate((el) =>
    el.scrollIntoView({ behavior: "smooth", block: "center" }),
  );
  await wait(650);
  const row = page.locator(".result-entry").filter({ has: target });
  await click(row.locator("summary"));
  await wait(560);
  await click(target);
  await click(button("Save 1 to list"));
  await page
    .getByRole("heading", { name: "Park Avenue Counsel", level: 1 })
    .waitFor();
  mark();
  await click(button("Run research"));
  await page.locator(".source-entry").getByText("About the practice").waitFor();
  await wait(1400);
  mark();
  await click(button("Enrich"));
  await page
    .getByText("sam@parkave.example", { exact: true })
    .first()
    .waitFor();
  await click(button("Verify"));
  await page.getByText("Simulated check", { exact: false }).waitFor();
  await wait(950);
  mark();
  await click(button("Record basis"));
  await enter(
    page.getByLabel("Basis for contact"),
    "Fictional demo request for intake information",
  );
  await click(button("Save prospect"));
  await page.getByRole("dialog").waitFor({ state: "hidden" });
  mark();
  await click(button("Create draft"));
  const body = page.getByLabel("Message body");
  await body.waitFor();
  await wait(800);
  await enter(
    body,
    "Hi Sam,\n\nHow do you collect supporting documents for O-1 petitions?\n\nWould a sample intake checklist be useful?\n\nAri",
    18,
  );
  await click(button("Approve draft"));
  await by("link", "Use in campaign").waitFor();
  mark();
  await click(by("link", "Use in campaign"));
  await enter(
    page.getByLabel("Campaign name"),
    "Immigration firms · Intake checklist",
  );
  await wait(750);
  await click(button("Save for review"));
  await button("Run simulation").waitFor();
  mark();
  await wait(1000);
  await click(button("Run simulation"));
  await enter(page.getByLabel("Type SIMULATE"), "SIMULATE", 80);
  await wait(400);
  await click(button("Confirm simulation"));
  await button("Record response").waitFor();
  mark();
  await click(button("Record response"));
  await enter(
    page.getByLabel("Message or delivery report"),
    "Thanks, Ari. Could we see how your checklist works?",
    38,
  );
  await click(
    page.getByRole("dialog").getByRole("button", { name: "Record response" }),
  );
  await page
    .getByText("Thanks, Ari. Could we see how your checklist works?", {
      exact: true,
    })
    .last()
    .waitFor();
  await wait(1200);
  mark();
  await click(nav("Workflows"));
  await click(page.locator(".node-main").nth(3));
  await wait(650);
  await click(button("No → Step 9"));
  await wait(1100);
  mark();
  await click(nav("Analytics"));
  await wait(2400);
  await cd.send("Page.stopScreencast");
  marks.push(Date.now() / 1000);
  await Promise.all(pending);
  await page.request.post(origin + "/api/logout", {
    headers: { "x-reachly": "1" },
    data: {},
  });
  await ctx.close();
  if (errors.length) throw Error(errors.join(", "));
  await writeFile(
    path.join(out, "timeline.json"),
    JSON.stringify({ frames, marks, chapters }, null, 2),
  );
  console.log("Real browser frames captured", frames.length);
}
function command(args) {
  const proc = spawnSync(
    process.env.FFMPEG || "ffmpeg",
    ["-hide_banner", "-loglevel", "error", "-y", ...args],
    { stdio: "inherit" },
  );
  if (proc.status !== 0) throw Error("FFmpeg failed.");
}
async function render() {
  const { frames, marks } = JSON.parse(
    await readFile(path.join(out, "timeline.json"), "utf8"),
  );
  const ctx = await browser.newContext({ viewport: { width, height: bar } });
  const page = await ctx.newPage();
  const geist = (
    await readFile(
      "node_modules/geist/dist/fonts/geist-sans/Geist-Variable.woff2",
    )
  ).toString("base64");
  const results = [],
    labels = [],
    subtitles = [];
  let elapsed = 0;
  const time = (seconds) =>
    new Date(Math.round(seconds * 1000)).toISOString().slice(11, 23);
  const list = (file, duration) =>
    "file '" + file + "'\nduration " + duration.toFixed(6);
  for (const [i, [chapter, label, seconds]] of chapters.entries()) {
    const used = frames.filter(
      (f) => f.at >= (i ? marks[i] : 0) && f.at < marks[i + 1],
    );
    if (!used.length) throw Error("Missing browser frames in " + chapter);
    const name = "strip-" + i + ".png";
    const total = chapters.length;
    const index = String(i + 1).padStart(2, "0");
    await page.setContent(
      "<style>@font-face{font-family:Geist;src:url(data:font/woff2;base64," +
        geist +
        ")}*{box-sizing:border-box}body{margin:0;display:flex;height:" +
        bar +
        "px;align-items:center;background:#102846;color:white;font:530 26px Geist;letter-spacing:-.5px;padding:0 40px;gap:25px}b{font-size:15px;padding:7px 14px;border-radius:25px;background:#e9f3ff;color:#1259a8;letter-spacing:.3px}i{font-size:15px;font-style:normal;letter-spacing:1.2px;font-weight:580;color:#c5dcfb;margin-left:auto}div{position:absolute;top:0;height:4px;left:0;background:#5eb3ff}</style><b>" +
        index +
        " / " +
        chapter +
        "</b>" +
        label +
        '<i>SAMPLE WORKSPACE</i><div style="width:' +
        ((i + 1) / total) * 100 +
        '%"></div>',
    );
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: path.join(out, name) });
    const lengths = used.map((f, j) =>
      Math.min(1.35, Math.max(0.004, (used[j + 1]?.at || marks[i + 1]) - f.at)),
    );
    const speed = seconds / lengths.reduce((a, b) => a + b, 0);
    let carried = 0;
    for (const [j, f] of used.entries()) {
      carried += lengths[j] * speed;
      if (carried >= 0.035 || j === used.length - 1) {
        results.push(list(f.name, carried));
        carried = 0;
      }
    }
    labels.push(list(name, seconds));
    subtitles.push(
      time(elapsed) +
        " --> " +
        time(elapsed + seconds) +
        "\n" +
        chapter +
        ". " +
        label,
    );
    elapsed += seconds;
  }
  await ctx.close();
  await writeFile(
    out + "/frames.ffconcat",
    "ffconcat version 1.0\n" +
      results.join("\n") +
      "\nfile '" +
      frames.at(-1).name +
      "'\n",
  );
  await writeFile(
    out + "/captions.ffconcat",
    "ffconcat version 1.0\n" +
      labels.join("\n") +
      "\nfile 'strip-" +
      (chapters.length - 1) +
      ".png'\n",
  );
  await writeFile(
    finished + "/reachly-tour.vtt",
    "WEBVTT\n\n" + subtitles.join("\n\n") + "\n",
  );
  const input = [
    "-f",
    "concat",
    "-safe",
    "0",
    "-i",
    out + "/frames.ffconcat",
    "-f",
    "concat",
    "-safe",
    "0",
    "-i",
    out + "/captions.ffconcat",
  ];
  const filter =
    "[0:v]fps=25,scale=" +
    width +
    ":" +
    height +
    ":flags=lanczos,setsar=1,pad=iw:ih+" +
    bar +
    ":0:0[app];[1:v]fps=25[rail];[app][rail]overlay=0:" +
    height +
    ":eof_action=repeat:shortest=0,format=yuv420p";
  command([
    ...input,
    "-filter_complex",
    filter,
    "-t",
    String(elapsed),
    "-an",
    "-c:v",
    "libx264",
    "-threads",
    "4",
    "-preset",
    "fast",
    "-crf",
    "16",
    "-movflags",
    "+faststart",
    finished + "/reachly-tour.mp4",
  ]);
  console.log(
    "Rendered",
    elapsed,
    "seconds from",
    results.length,
    "timed UI captures",
  );
}
try {
  if (!process.argv.includes("--render")) await capture();
  if (!process.argv.includes("--capture")) await render();
} finally {
  await browser.close();
}
