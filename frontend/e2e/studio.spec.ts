import { test, expect } from "@playwright/test";
import { writeFileSync } from "node:fs";
test("create benchmark, optimize, select, compare, analyze, export and retain after reload", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Explore better engineering." }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "New study", exact: true })
    .last()
    .click();
  await page.getByLabel("Evaluation model").selectOption("sphere");
  await page.getByLabel("Study name").fill("E2E Sphere verification");
  await page.getByLabel("Evaluation budget").fill("40");
  await page.getByLabel("x1 initial value").fill("3");
  await page.getByLabel("x2 initial value").fill("4");
  await page.getByLabel("Algorithm", { exact: true }).selectOption("slsqp");
  await page.getByRole("button", { name: "Create study", exact: true }).click();
  await page.getByRole("button", { name: "Start study", exact: true }).click();
  await expect(page.locator(".state-badge")).toHaveText("COMPLETED", {
    timeout: 20000,
  });
  const replay = page.getByLabel("Recorded evaluation prefix");
  await replay.focus();
  await replay.press("Home");
  await expect(replay).toHaveValue("1");
  await page.getByRole("button", { name: "Live results", exact: true }).click();
  await expect(page.locator("tbody tr").first()).toBeVisible();
  await page.locator("tbody tr").first().click();
  await expect(page.getByRole("heading", { name: /D-/ })).toBeVisible();
  await page.getByRole("button", { name: "Pin for comparison" }).click();
  await page.locator("tbody tr").nth(1).click();
  await expect(page.locator(".comparison")).toBeVisible();
  await page
    .locator(".workspace-tabs")
    .getByRole("button", { name: "Sensitivity", exact: true })
    .click();
  await page.getByRole("button", { name: "Central differences" }).click();
  await expect(page.locator(".recharts-bar-rectangle").first()).toBeAttached();
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("link", { name: "Export JSON" }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("ueos-results.json");
  await page.screenshot({
    path: "test-results/studio-desktop.png",
    fullPage: true,
  });
  await page.reload();
  await page
    .getByRole("button", { name: /E2E Sphere verification/ })
    .first()
    .click();
  await expect(page.locator(".state-badge")).toHaveText("COMPLETED");
  expect(errors).toEqual([]);
});

test("delayed study response cannot overwrite another study", async ({
  page,
  request,
}) => {
  const catalog = await (await request.get("/api/evaluators")).json();
  const make = async (name: string, initial: number) => {
    const p = structuredClone(
      catalog.find((e: { id: string }) => e.id === "sphere").template,
    );
    p.name = name;
    p.budget = 1;
    p.variables.forEach((v: { initial: number }) => (v.initial = initial));
    const s = await (await request.post("/api/studies", { data: p })).json();
    await request.post(`/api/studies/${s.id}/start`, { data: {} });
    await expect
      .poll(
        async () =>
          (await (await request.get(`/api/studies/${s.id}`)).json()).state,
      )
      .toBe("COMPLETED");
    return s;
  };
  const a = await make("Race A", 3);
  await make("Race B", 1);
  let release!: () => void;
  let entered!: () => void;
  const enteredPromise = new Promise<void>((resolve) => (entered = resolve)),
    pending = new Promise<void>((resolve) => (release = resolve));
  await page.route(`**/api/studies/${a.id}/evaluations?*`, async (route) => {
    const response = await route.fetch();
    entered();
    await pending;
    await route.fulfill({ response });
  });
  await page.goto("/");
  await page
    .getByRole("button", { name: /Race A/ })
    .first()
    .click();
  await enteredPromise;
  await page
    .getByRole("button", { name: /Race B/ })
    .first()
    .click();
  await expect(page.locator(".candidate-heading h2")).toBeVisible();
  release();
  await page.waitForTimeout(300);
  await expect
    .poll(() =>
      page
        .locator(".inspector-value strong")
        .first()
        .evaluate((el) => el.childNodes[0].textContent),
    )
    .toBe("2");
  await expect(page.locator("h1")).toHaveText("Race B");
});

test("representative 1000-evaluation rendering and local HTTP timing", async ({
  page,
  request,
}) => {
  const catalog = await (await request.get("/api/evaluators")).json();
  const p = structuredClone(
    catalog.find((e: { id: string }) => e.id === "sphere").template,
  );
  p.name = "Performance qualification 1000";
  p.budget = 1000;
  const s = await (await request.post("/api/studies", { data: p })).json();
  await request.post(`/api/studies/${s.id}/start`, { data: {} });
  await expect
    .poll(
      async () =>
        (await (await request.get(`/api/studies/${s.id}`)).json()).state,
      { timeout: 30000 },
    )
    .toBe("COMPLETED");
  await page.goto("/");
  const start = performance.now();
  await page
    .getByRole("button", { name: /Performance qualification 1000/ })
    .first()
    .click();
  await expect(page.locator("tbody tr")).toHaveCount(100);
  const renderMs = performance.now() - start;
  const times: number[] = [];
  for (let i = 0; i < 20; i++) {
    const t = performance.now();
    expect((await request.get("/api/health")).ok()).toBe(true);
    times.push(performance.now() - t);
  }
  times.sort((a, b) => a - b);
  writeFileSync(
    "test-results/render-performance.json",
    JSON.stringify(
      {
        samples: 1000,
        visible_table_rows: 100,
        select_to_table_ms: renderMs,
        http_health_samples: 20,
        http_health_median_ms: times[10],
        browser: "Chromium software rendering",
        viewport: { width: 1440, height: 1000 },
      },
      null,
      2,
    ),
  );
});
test("engineering study renders WebGL, Pareto and robustness; mobile fits", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await page
    .getByRole("button", { name: "New study", exact: true })
    .last()
    .click();
  await page.getByLabel("Evaluation model").selectOption("beam");
  await page.getByLabel("Evaluation budget").fill("48");
  await page.getByRole("button", { name: "Create study", exact: true }).click();
  await page.getByRole("button", { name: "Start study", exact: true }).click();
  await expect(page.locator(".state-badge")).toHaveText("COMPLETED");
  await expect(page.locator("canvas")).toBeVisible();
  await page.getByRole("button", { name: "Reset camera" }).click();
  await page
    .locator(".workspace-tabs")
    .getByRole("button", { name: "Robustness", exact: true })
    .click();
  await page.getByRole("button", { name: "Propagate uncertainty" }).click();
  await expect(page.getByText(/Estimated failure probability:/)).toBeVisible();
  await page
    .locator(".workspace-tabs")
    .getByRole("button", { name: "Pareto explorer", exact: true })
    .click();
  await page.getByLabel("Hypervolume reference point").fill("[1000, 0.05]");
  await page.getByRole("button", { name: "Calculate volume" }).click();
  await expect(page.getByText(/Hypervolume · reference/)).toBeVisible();
  await page
    .locator(".workspace-tabs")
    .getByRole("button", { name: "Design space", exact: true })
    .click();
  await expect(page.getByLabel("Histogram variable")).toBeVisible();
  await expect(
    page.getByRole("img", { name: "Parallel coordinates of design variables" }),
  ).toBeVisible();
  await page
    .locator(".workspace-tabs")
    .getByRole("button", { name: "Workspace", exact: true })
    .click();
  await page.screenshot({
    path: "test-results/beam-desktop.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({
    path: "test-results/studio-mobile.png",
    fullPage: true,
  });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  expect(errors).toEqual([]);
});
