import { defineConfig, devices } from "@playwright/test";

// Needs the website and backend running with fresh demo data (see README).
export default defineConfig({
  testDir: "./e2e",
  workers: 1, // the tests share one database
  timeout: 30_000,
  use: {
    baseURL: process.env.E2E_URL ?? "http://localhost:3000",
    launchOptions: { executablePath: process.env.CHROMIUM_PATH },
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
