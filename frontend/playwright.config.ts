import { defineConfig, devices } from "@playwright/test";

// A port of its own, so a running Docker stack does not get tested by mistake.
const PORT = 3100;

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    ...devices["Desktop Chrome"],
    // Locally, the installed Chrome saves a download. CI uses Playwright's full
    // Chromium rather than the cut-down headless shell.
    channel: process.env.CI ? "chromium" : "chrome",
    baseURL: `http://localhost:${PORT}`,
    viewport: { width: 1440, height: 900 },
    trace: "retain-on-failure",
  },
  webServer: {
    command: "npm run build && node scripts/serve-standalone.mjs",
    env: { PORT: String(PORT), HOSTNAME: "localhost" },
    url: `http://localhost:${PORT}`,
    timeout: 180_000,
    reuseExistingServer: false,
  },
});
