import { defineConfig } from "@playwright/test";

/**
 * End-to-end tests (`npm run e2e`). They start the API with the dev login and the web app,
 * or reuse ones already running. They use the database in api/.env and the seeded Alpha
 * users (`uv run python -m app.auth.seed`), and leave their documents behind, with titles
 * starting "E2E".
 */
export default defineConfig({
  testDir: "e2e",
  testMatch: "*.e2e.ts", // not *.spec.ts, which Vitest would also pick up
  timeout: 180_000,
  expect: { timeout: 20_000 },
  workers: 1,
  use: {
    baseURL: "http://localhost:3000",
    // Windows already has Edge; elsewhere run `npx playwright install chromium` first.
    channel: process.platform === "win32" ? "msedge" : undefined,
    trace: "retain-on-failure",
  },
  webServer: [
    {
      name: "API",
      command: "uv run uvicorn app.main:app --port 8000",
      cwd: "../api",
      url: "http://localhost:8000/health",
      env: { DEV_LOGIN: "true" },
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
    {
      // Runs Jobs (Generate, suggestions). Fakes on and the real model off, whatever the
      // local settings say: e2e never makes paid model calls.
      name: "Worker",
      command: "uv run python -m app.jobs.worker",
      cwd: "../api",
      env: { USE_FAKES: "true", USE_REAL_MODEL: "false" },
      wait: { stderr: /worker started/ },
      timeout: 120_000,
    },
    {
      name: "Web",
      command: "npm run dev",
      // The guided-flow walk-through needs the demo fixtures; the other flows work
      // with or without them.
      env: { NEXT_PUBLIC_DEMO_DATA: "true" },
      url: "http://localhost:3000",
      reuseExistingServer: !process.env.CI,
      timeout: 180_000,
    },
  ],
});
