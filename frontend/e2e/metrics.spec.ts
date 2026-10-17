import fs from "node:fs";
import path from "node:path";

import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Locator, type Page, type Request } from "@playwright/test";

import { DEMO_STATE, SEED_DIR } from "./support";

/*
 * Not a pass/fail suite: records numbers for the before/after comparison in the README.
 * Run with `npm run test:e2e:metrics`; results go to e2e/results/metrics-<label>.json.
 */

type Call = { method: string; path: string; start: number; end: number; depth: number };
const results: Record<string, unknown> = {};
const RUNS = 3;

function trackApi(page: Page) {
  const calls: Call[] = [];
  const pending = new Map<Request, number>();
  page.on("request", (r) => {
    if (new URL(r.url()).pathname.startsWith("/api/")) pending.set(r, Date.now());
  });
  page.on("requestfinished", (r) => {
    const start = pending.get(r);
    if (start == null) return;
    // A call is one level deeper than the deepest call that had finished before it started.
    const before = calls.filter((c) => c.end <= start);
    const depth = 1 + Math.max(0, ...before.map((c) => c.depth));
    calls.push({ method: r.method(), path: new URL(r.url()).pathname.replace(/^\/api/, ""), start, end: Date.now(), depth });
  });
  return calls;
}

function trackScripts(page: Page) {
  const scripts: Request[] = [];
  page.on("requestfinished", (r) => {
    if (r.resourceType() === "script") scripts.push(r);
  });
  return async () => {
    let transferred = 0;
    for (const r of scripts) transferred += (await r.sizes()).responseBodySize;
    return { files: scripts.length, kilobytes: Math.round(transferred / 1024) };
  };
}

const median = (xs: number[]) => [...xs].sort((a, b) => a - b)[Math.floor(xs.length / 2)];

const PAGES: { route: string; ready: (p: Page) => Locator }[] = [
  { route: "/dashboard", ready: (p) => p.getByRole("heading", { name: "Today", exact: true }) },
  { route: "/model-lab", ready: (p) => p.getByRole("heading", { name: "Formula vs trained models" }) },
  { route: "/ask", ready: (p) => p.getByRole("textbox", { name: /your question/i }) },
  { route: "/handwritten", ready: (p) => p.getByLabel(/photo of your notes/i) },
  { route: "/planner", ready: (p) => p.getByRole("heading", { name: "Study plan", level: 1 }) },
  { route: "/materials", ready: (p) => p.getByRole("heading", { name: "Study materials", level: 1 }) },
];

test.use({ storageState: DEMO_STATE });

test("first visit: time to content, API waterfall, JS and axe", async ({ browser }) => {
  test.setTimeout(300_000);
  for (const { route, ready } of PAGES) {
    const times: number[] = [];
    let calls: Call[] = [];
    let js = { files: 0, kilobytes: 0 };
    let axe = { total: 0, serious: 0, ids: [] as string[] };
    for (let run = 0; run < RUNS; run++) {
      const context = await browser.newContext({ storageState: DEMO_STATE });
      const page = await context.newPage();
      const tracked = trackApi(page);
      const scriptSize = trackScripts(page);
      const started = Date.now();
      await page.goto(route);
      await expect(ready(page)).toBeVisible({ timeout: 20_000 });
      times.push(Date.now() - started);
      await page.waitForLoadState("networkidle");
      if (run === RUNS - 1) {
        calls = [...tracked];
        js = await scriptSize();
        const scan = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
        const serious = scan.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
        axe = { total: scan.violations.length, serious: serious.length, ids: scan.violations.map((v) => `${v.id}:${v.impact}`) };
      }
      await context.close();
    }
    results[route] = {
      timeToContentMs: median(times),
      apiCalls: calls.length,
      sequentialLevels: Math.max(0, ...calls.map((c) => c.depth)),
      calls: calls.map((c) => `${c.depth}. ${c.method} ${c.path}`),
      firstLoadJs: js,
      axe,
    };
  }
});

test("client navigation between demo pages", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(PAGES[0].ready(page)).toBeVisible({ timeout: 20_000 });
  await page.waitForLoadState("networkidle");
  const hops: Record<string, number> = {};
  for (const [label, href, ready] of [
    ["dashboard → model-lab", "/model-lab", PAGES[1].ready],
    ["model-lab → ask", "/ask", PAGES[2].ready],
    ["ask → dashboard (revisit)", "/dashboard", PAGES[0].ready],
  ] as const) {
    const calls = trackApi(page);
    const started = Date.now();
    // Some navs hide links in a menu; navigate the way a router link would.
    await page.evaluate((h) => {
      const link = document.querySelector<HTMLAnchorElement>(`a[href="${h}"]`);
      if (link) link.click();
      else window.location.assign(h);
    }, href);
    await page.waitForURL(`**${href}`);
    await expect(ready(page)).toBeVisible({ timeout: 20_000 });
    hops[label] = Date.now() - started;
    await page.waitForLoadState("networkidle");
    hops[`${label} api calls`] = calls.length;
  }
  results.clientNavigation = hops;
});

test("workflows", async ({ page }) => {
  test.setTimeout(180_000);
  const flows: Record<string, number> = {};

  let t = Date.now();
  await page.goto("/materials");
  await page.locator('input[type="file"][name="file"]').setInputFiles(path.join(SEED_DIR, "sample_notes_generative_ai.md"));
  await page.getByRole("button", { name: /^upload/i }).click();
  await expect(page.getByRole("heading", { name: "sample_notes_generative_ai.md" }).first()).toBeVisible({ timeout: 20_000 });
  flows["upload notes"] = Date.now() - t;

  t = Date.now();
  await page.goto("/ask");
  await page.getByRole("textbox", { name: /your question/i }).fill("What does Ms. Iyer's TRACE checklist stand for?");
  await page.getByRole("button", { name: /^ask/i }).click();
  await expect(page.getByText("Show how it found this")).toBeVisible({ timeout: 20_000 });
  flows["ask my notes"] = Date.now() - t;

  t = Date.now();
  await page.goto("/handwritten");
  await page.getByLabel(/photo of your notes/i).setInputFiles(path.join(SEED_DIR, "handwritten_notes_sample.jpg"));
  await page.getByRole("combobox", { name: /topic/i }).selectOption({ label: "Newton's laws of motion" });
  await page.getByRole("button", { name: /read my notes/i }).click();
  await expect(page.getByRole("list", { name: "Missing terms" })).toBeVisible({ timeout: 60_000 });
  flows["handwritten notes"] = Date.now() - t;

  results.workflows = flows;
});

test.afterAll(() => {
  const dir = path.join(__dirname, "results");
  fs.mkdirSync(dir, { recursive: true });
  const file = path.join(dir, `metrics-${process.env.E2E_LABEL ?? "latest"}.json`);
  fs.writeFileSync(file, JSON.stringify(results, null, 2));
  console.log(`Metrics written to ${file}`);
});
