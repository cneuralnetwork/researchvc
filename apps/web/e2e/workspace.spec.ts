import { expect, test, type Page } from "@playwright/test";

const P = `/${process.env.E2E_ORG ?? "demo-lab"}/${process.env.E2E_PROJECT ?? "multilingual-qa"}`;

async function noErrorState(page: Page) {
  await expect(page.getByText(/something went wrong|failed to load/i)).toHaveCount(0);
}

const pages: [string, string][] = [
  ["", "Overview"], ["/history", "Research history"], ["/graph", "Research graph"],
  ["/experiments", "Experiments"], ["/datasets", "Datasets"], ["/manuscripts", "Manuscripts"],
  ["/claims", "Claims & evidence"], ["/hypotheses", "Hypotheses"], ["/decisions", "Research decisions"],
  ["/reviews", "Reviews"], ["/releases", "Releases"], ["/audit", "Audit"], ["/integrations", "Integrations"],
  ["/settings", "Settings"],
];

for (const [path, title] of pages) {
  test(`page renders: ${title}`, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(P + path);
    if (path) await expect(page.getByRole("heading", { name: title, exact: true }).first()).toBeVisible();
    else await expect(page.getByText(/multilingual/i).first()).toBeVisible();
    await noErrorState(page);
    expect(errors).toEqual([]);
  });
}

test("sidebar navigation reaches every section", async ({ page }) => {
  await page.goto(P);
  for (const label of ["Research History", "Experiments", "Audit"]) {
    await page.getByRole("navigation").getByRole("link", { name: label }).click();
    await expect(page).toHaveURL(new RegExp(label === "Research History" ? "/history" : `/${label.toLowerCase()}`));
  }
});

test("history lists commits and compares two research states", async ({ page }) => {
  await page.goto(`${P}/history`);
  await expect(page.getByText("Record revised submission release").first()).toBeVisible();
  await expect(page.getByText(/Merge negative result/).first()).toBeVisible();
  await page.goto(`${P}/compare?a=initial-submission&b=revised-submission`);
  await expect(page.getByText(/records/).first()).toBeVisible();
});

test("graph renders nodes", async ({ page }) => {
  await page.goto(`${P}/graph`);
  await expect(page.locator(".react-flow__node").first()).toBeVisible();
  expect(await page.locator(".react-flow__node").count()).toBeGreaterThan(5);
});

test("experiments table and run comparison", async ({ page }) => {
  await page.goto(`${P}/experiments`);
  await expect(page.locator("tbody").getByText("char-tokenizer").first()).toBeVisible();
  await expect(page.locator("tbody").getByText(/^failed$/i).first()).toBeVisible();
  const boxes = page.getByRole("checkbox");
  await boxes.nth(1).check();
  await boxes.nth(2).check();
  await page.getByRole("button", { name: /compare/i }).first().click();
  await expect(page.getByRole("heading", { name: /Compare \d+ runs/ })).toBeVisible();
  await expect(page.getByText(/no significance test/i).first()).toBeVisible();
});

test("manuscript viewer marks the stale result", async ({ page }) => {
  await page.goto(`${P}/manuscripts`);
  await page.getByRole("link", { name: /Reward Normalization/i }).first().click();
  await page.getByText("results.tex").first().click();
  await expect(page.getByRole("button", { name: /Stale result on line/ }).first()).toBeVisible();
});

test("audit shows the stale metric in the deterministic tier", async ({ page }) => {
  await page.goto(`${P}/audit`);
  const det = page.getByRole("region", { name: /Deterministic validation/ }).or(
    page.locator("section", { hasText: "Deterministic validation" })).first();
  await expect(det.getByText(/does not match its evidence/).first()).toBeVisible();
  await expect(page.getByText(/not judgments/i).first()).toBeVisible();
});

test("claims registry shows evidence status", async ({ page }) => {
  await page.goto(`${P}/claims`);
  await expect(page.getByText(/LangNorm reaches/).first()).toBeVisible();
});

test("a new project shows a meaningful empty state", async ({ page }) => {
  const slug = `e2e-empty-${Date.now()}`;
  await page.goto("/projects");
  const res = await page.request.post(`/api/v1/organizations/demo-lab/projects`, {
    data: { slug, name: "Empty e2e project" },
    headers: { "X-RVC-CSRF": (await page.context().cookies()).find((c) => c.name === "rvc_csrf")?.value ?? "" },
  });
  expect(res.status()).toBe(201);
  await page.goto(`/demo-lab/${slug}`);
  await expect(page.getByText(/rvc push/).first()).toBeVisible();
});
