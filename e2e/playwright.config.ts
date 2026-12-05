import { defineConfig, devices } from "@playwright/test";

// One happy path per locale, against the stack `docker compose up` starts (M-025, ADR-0001
// §5). `make e2e` starts a separate, empty stack for it and removes it afterwards.
export default defineConfig({
  testDir: ".",
  testMatch: "*.spec.ts",
  globalSetup: "./setup.ts",
  // The two locales share one database and run in order: Arabic first, as Rania works.
  workers: 1,
  fullyParallel: false,
  retries: 0,
  timeout: 120_000,
  expect: { timeout: 30_000 },
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    // localhost, not 127.0.0.1: the session cookie is `Secure`, which a browser keeps on
    // plain http only for localhost.
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 900 } } }],
});
