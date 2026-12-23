import { defineConfig } from "@playwright/test";
const python =
  process.platform === "win32"
    ? ".venv\\Scripts\\python.exe"
    : ".venv/bin/python";
export default defineConfig({
  testDir: "tests/browser",
  timeout: 90000,
  expect: { timeout: 15000 },
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:7797",
    channel: process.env.BROWSER_CHANNEL || "chrome",
    viewport: { width: 1440, height: 960 },
    reducedMotion: "reduce",
    trace: "retain-on-failure",
  },
  webServer: {
    command: python + " tests/browser_server.py",
    url: "http://127.0.0.1:7797/api/health",
    timeout: 60000,
    reuseExistingServer: false,
    stdout: "pipe",
  },
  reporter: "line",
});
