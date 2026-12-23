// Keep a single vector master for the site and native application.
import sharp from "sharp";
import { mkdir, writeFile } from "node:fs/promises";

const icon = (size) =>
  sharp("src/app/icon.svg", { density: 2000 })
    .resize(size, size)
    .png()
    .toBuffer();
await mkdir("build", { recursive: true });
await writeFile("build/Reachly.png", await icon(1024));
const sizes = [16, 24, 32, 48, 64, 128, 256];
const frames = await Promise.all(sizes.map(icon));
const index = Buffer.alloc(6 + 16 * frames.length);
index.writeUInt16LE(1, 2);
index.writeUInt16LE(frames.length, 4);
let offset = index.length;
frames.forEach((img, i) => {
  const entry = 6 + i * 16;
  const size = sizes[i] % 256;
  index[entry] = index[entry + 1] = size;
  index.writeUInt16LE(1, entry + 4);
  index.writeUInt16LE(32, entry + 6);
  index.writeUInt32LE(img.length, entry + 8);
  index.writeUInt32LE(offset, entry + 12);
  offset += img.length;
});
await writeFile("build/Reachly.ico", Buffer.concat([index, ...frames]));
if (process.platform === "darwin") {
  const dir = "build/Reachly.iconset";
  await mkdir(dir, { recursive: true });
  for (const size of [16, 32, 128, 256, 512]) {
    for (const scale of [1, 2])
      await writeFile(
        dir +
          "/icon_" +
          size +
          "x" +
          size +
          (scale === 2 ? "@2x" : "") +
          ".png",
        await icon(size * scale),
      );
  }
}
