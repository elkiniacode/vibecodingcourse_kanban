import { expect, test } from "@playwright/test";

test("renders board copy without mojibake", async ({ page }) => {
  await page.goto("/");

  const loginHeading = page.getByRole("heading", { name: "Sign in to your workspace" });
  const boardHeading = page.getByRole("heading", { name: "Product roadmap" });
  await expect(loginHeading.or(boardHeading)).toBeVisible();

  if (await loginHeading.isVisible()) {
    await page.getByLabel("Username").fill("user");
    await page.getByLabel("Password").fill("password");
    await page.getByRole("button", { name: "Sign in" }).click();
  }

  await expect(boardHeading).toBeVisible();
  await expect(page.getByText("Product team \u00b7 Q3", { exact: true })).toBeVisible();
  await expect(page.locator("body")).not.toContainText(/[\u00c2\u00c3\u00e2]/);
});
