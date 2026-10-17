import path from "node:path";

import { defineConfig, devices } from "@playwright/test";

/*
 * End-to-end tests against a production build. They use their own ports (3100 / 8100) and their
 * own database, so a dev server on 3000 / 8000 is never touched. No API keys are passed, so the
 * backend runs in mock/demo mode and every run is deterministic.
 *
 *   npm run test:e2e                      build, start both servers, run every test
 *   E2E_SKIP_BUILD=1 npm run test:e2e     reuse the last e2e build (faster when iterating)
 *   npm run test:e2e:metrics              timings, request waterfalls, JS size and axe counts
 */

export const FRONTEND_PORT = 3100;
export const BACKEND_PORT = 8100;
export const BASE_URL = `http://localhost:${FRONTEND_PORT}`;

const backendDir = path.resolve(__dirname, "../backend");

/** Environment for the e2e backend (also used by the setup project to migrate and seed). */
export const BACKEND_ENV: Record<string, string> = {
  ENVIRONMENT: "development",
  LOG_LEVEL: "WARNING",
  DATABASE_URL: process.env.E2E_DATABASE_URL ?? "postgresql+psycopg://localhost:5432/adaptive_study_os_e2e",
  CORS_ORIGINS: BASE_URL,
  // Mock providers only: never call Anthropic or YouTube from a test run.
  LLM_PROVIDER: "mock",
  ANTHROPIC_API_KEY: "",
  VIDEO_SEARCH_PROVIDER: "mock",
  YOUTUBE_API_KEY: "",
  QUESTION_PROVIDER: "seeded",
  MATERIALS_DIR: path.join(backendDir, "var", "e2e-materials"),
  // Tests sign in many times from one IP; the real limit is covered by backend tests.
  AUTH_RATE_LIMIT_ATTEMPTS: "10000",
};

const metrics = process.env.E2E_METRICS === "1";

export default defineConfig({
  testDir: "./e2e",
  outputDir: "./test-results",
  // The tests share one demo account and one database, so they run one at a time.
  fullyParallel: false,
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: BASE_URL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    // Charts then draw at once (they honour reduced motion), so screenshots never catch them
    // mid-animation.
    contextOptions: { reducedMotion: "reduce" },
  },
  projects: [
    { name: "setup", testMatch: /global\.setup\.ts/ },
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
      dependencies: ["setup"],
      testIgnore: [/global\.setup\.ts/, /metrics\.spec\.ts/],
    },
    ...(metrics
      ? [
          {
            name: "metrics",
            use: { ...devices["Desktop Chrome"] },
            dependencies: ["setup"],
            testMatch: /metrics\.spec\.ts/,
          },
        ]
      : []),
  ],
  webServer: [
    {
      name: "backend",
      command: `uv run uvicorn app.main:app --port ${BACKEND_PORT}`,
      cwd: backendDir,
      url: `http://localhost:${BACKEND_PORT}/health`,
      env: BACKEND_ENV,
      reuseExistingServer: process.env.E2E_REUSE === "1",
      timeout: 120_000,
      stdout: "ignore",
      stderr: "pipe",
    },
    {
      name: "frontend",
      // Rewrites to the backend are fixed at build time, hence a separate build in .next-e2e.
      command:
        process.env.E2E_SKIP_BUILD === "1"
          ? `npx next start -p ${FRONTEND_PORT}`
          : `npx next build && npx next start -p ${FRONTEND_PORT}`,
      url: BASE_URL,
      env: {
        NEXT_DIST_DIR: ".next-e2e",
        BACKEND_URL: `http://localhost:${BACKEND_PORT}`,
        NEXT_TELEMETRY_DISABLED: "1",
      },
      reuseExistingServer: process.env.E2E_REUSE === "1",
      timeout: 600_000,
      stdout: "ignore",
      stderr: "pipe",
    },
  ],
});
