// Rebuild only from the isolated, fictional sessions captured by inspect.mjs.
import { chromium } from "@playwright/test";
import sharp from "sharp";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
const input = ".cache/production",
  dest = "docs/launch";
const report = JSON.parse(await readFile(input + "/report.json", "utf8"));
if (
  report.errors.length ||
  !report.report.some(
    (r) =>
      r.name === "overview" && r.width === 1440 && r.h1?.includes("Meridian"),
  )
)
  throw Error("Capture a clean isolated Meridian demo first.");
await mkdir("public/screens", { recursive: true });
await mkdir(dest, { recursive: true });
for (const view of [
  "welcome",
  "overview",
  "prospects",
  "profile",
  "discover",
  "enrichment",
  "signals",
  "drafts",
  "campaigns",
  "inbox",
  "workflows",
  "analytics",
]) {
  const source = input + "/" + view + "-1440.png";
  await sharp(source)
    .webp({ quality: 93, effort: 5, smartSubsample: true })
    .toFile("public/screens/" + view + ".webp");
}
for (const view of ["overview", "workflows", "profile"]) {
  await sharp(input + "/" + view + "-390.png")
    .webp({ quality: 94, effort: 5 })
    .toFile(dest + "/mobile-" + view + ".webp");
}
const uri = async (name, type) =>
  "data:" + type + ";base64," + (await readFile(name)).toString("base64");
const font = await uri(
  "node_modules/geist/dist/fonts/geist-sans/Geist-Variable.woff2",
  "font/woff2",
);
const mono = await uri(
  "node_modules/geist/dist/fonts/geist-mono/GeistMono-Variable.woff2",
  "font/woff2",
);
const sky = await uri("public/images/sky-hero.jpg", "image/jpeg");
const board = await uri("public/screens/overview.webp", "image/webp");
const icon = (await readFile("src/app/icon.svg", "utf8"))
  .replace('fill="#1475e8"', 'fill="white"')
  .replace('stroke="#fff"', 'stroke="#0b70df"');
const browser = await chromium.launch({
  channel: process.env.BROWSER_CHANNEL || "chrome",
  headless: true,
});
try {
  const p = await browser.newPage();
  await p.goto("http://127.0.0.1:7796/app/");
  const plane = await p
    .locator(".r-flight")
    .first()
    .evaluate((el) => el.outerHTML);
  const art = async (name, w, h, type) => {
    await p.setViewportSize({ width: w, height: h });
    const html = `<!doctype html><html lang="en"><style>
  @font-face{font-family:Geist;src:url(${font})}
  @font-face{font-family:Mono;src:url(${mono})}
  body{margin:0;overflow:hidden;color:white;background:linear-gradient(92deg,#063e88bf 0%,#0750a599 35%,#0862c52a 70%,transparent 91%),url(${sky}) center 85%/cover;font:430 24px/1.38 Geist,sans-serif;letter-spacing:-.028em;height:100vh}
  .brand{font-weight:630;font-size:36px;letter-spacing:-.05em;display:flex;gap:13px;align-items:center}
  .brand svg{width:49px;height:49px}
  section{position:absolute;inset:70px auto auto 82px;z-index:2}
  h1{letter-spacing:-.063em;font-weight:600;line-height:.99;font-size:99px;margin:68px 0 24px}
  p{margin:0;font-size:26px;line-height:1.38;max-width:515px}
  .product{width:930px;position:absolute;top:54px;left:681px;border-radius:23px;outline:9px solid #ffffff40;box-shadow:0 34px 85px #0a366a52}
  .plane{position:absolute;right:0;top:70px;width:620px;transform:rotate(-5deg)}
  .paper{filter:drop-shadow(0 24px 13px #043f9361)}
  .label{font:520 15px Mono;letter-spacing:.08em;text-transform:uppercase}
  .banner{background-position:center,center 56%}
  .banner .plane{display:none}
  .banner h1{font-size:86px;margin-top:68px}
  .banner p{font-size:25px;max-width:490px}
  .banner .label{margin-top:50px}
  .social .product{display:none}
  .social{background-position:center,center 64%}
  .social h1{margin:64px 0 22px;font-size:98px}
  .social p{font-size:27px;max-width:590px}
  .social .label{display:none}
  .social .plane{width:520px;top:128px;right:12px}
  .square .product{width:975px;left:53px;top:519px}
  .square .plane{right:26px;width:428px;top:77px}
  .square section{top:55px;left:65px}
  .square h1{font-size:83px;margin-top:50px;line-height:1}
  .square p{max-width:860px;font-size:29px}
  .square .label{display:none}
  </style><body class="${type}"><section>
  <div class="brand">${icon}Reachly</div>
  <h1>Your outbound<br>engine.</h1>
  <p>Find companies, verify contacts and review each email before sending.</p>
  <div class="label">Desktop &nbsp; / &nbsp; Self-hosted &nbsp; / &nbsp; API</div>
  </section><div class="plane">${plane}</div><img class="product" src="${board}" alt="Reachly demo with fictional records"></body></html>`;
    await p.setContent(html);
    await p.evaluate(() => document.fonts.ready);
    const buf = await p.screenshot();
    await sharp(buf)
      .jpeg({ quality: 94, chromaSubsampling: "4:4:4", mozjpeg: true })
      .toFile(path.join(dest, name + ".jpg"));
  };
  await art("readme", 1600, 635, "banner");
  await art("reachly-social", 1200, 630, "social");
  await art("reachly-square", 1080, 1080, "square");
  await writeFile(
    "public/images/reachly-social.jpg",
    await readFile(dest + "/reachly-social.jpg"),
  );
} finally {
  await browser.close();
}
