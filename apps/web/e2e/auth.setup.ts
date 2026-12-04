import { expect, test as setup } from "@playwright/test";

const email = process.env.E2E_EMAIL ?? "demo@example.org";
const password = process.env.E2E_PASSWORD ?? "demo-password-123";

setup("sign in as the demo researcher", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL((u) => !u.pathname.startsWith("/login"));
  await expect(page.getByText(/multilingual/i).first()).toBeVisible();
  await page.context().storageState({ path: "e2e/.auth/demo.json" });
});
