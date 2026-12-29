import { defineConfig, devices } from "@playwright/test";

// The journeys change data, so they run one at a time against a freshly seeded demo
// (python -m app.seed --reset --now 2026-12-30T09:00:00+08:00, API started with the same FAKE_NOW).
const baseURL = process.env.E2E_BASE_URL ?? "http://127.0.0.1:4173";
const executablePath = process.env.PW_CHROME_PATH; // e.g. /usr/bin/google-chrome

export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  grepInvert: process.env.SCREENSHOTS ? undefined : /@screenshots/,
  use: {
    baseURL,
    trace: "retain-on-failure",
    launchOptions: executablePath ? { executablePath } : {},
  },
  projects: [
    {
      name: "desktop",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1360, height: 900 } },
      testIgnore: /phone\.spec\.ts/,
    },
    {
      name: "phone",
      use: { ...devices["Pixel 7"] },
      testMatch: /phone\.spec\.ts|screenshots\.spec\.ts/,
      dependencies: ["desktop"],
    },
  ],
});
