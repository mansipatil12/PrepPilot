import { execFileSync } from "node:child_process";
import path from "node:path";

import { test as setup } from "@playwright/test";

import { BACKEND_ENV } from "../playwright.config";
import { DEMO_STATE, signIn } from "./support";

const backendDir = path.resolve(__dirname, "../../backend");

function backend(args: string[]) {
  execFileSync("uv", ["run", ...args], {
    cwd: backendDir,
    env: { ...process.env, ...BACKEND_ENV },
    stdio: "inherit",
  });
}

setup("migrate and seed the e2e database", async () => {
  setup.setTimeout(180_000);
  backend(["alembic", "upgrade", "head"]);
  // Creates (or resets) demo@example.com with two weeks of history.
  backend(["python", "-m", "scripts.seed_demo"]);
});

setup("sign in as the demo student", async ({ page }) => {
  await signIn(page);
  await page.context().storageState({ path: DEMO_STATE });
});
