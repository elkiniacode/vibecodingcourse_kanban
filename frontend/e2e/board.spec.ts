import { expect, test } from "@playwright/test";

test("supports the core board workflows without browser errors", async ({ page }, testInfo) => {
  const browserErrors: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") browserErrors.push(message.text());
  });
  page.on("pageerror", (error) => browserErrors.push(error.message));

  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Sign in to your workspace" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Product roadmap" })).toHaveCount(0);

  await page.getByLabel("Username").fill("user");
  await page.getByLabel("Password").fill("incorrect");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.locator("p.login-error")).toHaveText("The username or password is incorrect.");

  await page.getByLabel("Password").fill("password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Product roadmap" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Add task" })).toHaveCount(5);
  await expect(page.getByText("10 active tasks")).toBeAttached();

  expect(page.url()).not.toContain("password");
  expect(await page.evaluate(() => ({ local: localStorage.length, session: sessionStorage.length }))).toEqual({
    local: 0,
    session: 0,
  });

  await page.reload();
  await expect(page.getByRole("heading", { name: "Product roadmap" })).toBeVisible();

  await page.getByRole("button", { name: "Backlog" }).click();
  const renameInput = page.getByLabel("Rename Backlog column");
  await renameInput.fill("Ideas");
  await page.getByRole("button", { name: "Save column name" }).click();
  await expect(page.getByRole("button", { name: "Ideas" })).toBeVisible();

  await page.getByRole("button", { name: "Add task" }).first().click();
  await page.getByPlaceholder("What needs doing?").fill("Write release notes");
  await page.getByPlaceholder("Add a little context…").fill("Summarize shipped improvements.");
  await page.locator("form.add-card-form").getByRole("button", { name: "Add task" }).click();
  await expect(page.getByText("Write release notes")).toBeVisible();
  await expect(page.getByText("11 active tasks")).toBeAttached();

  await page.getByRole("button", { name: "Delete Write release notes" }).click();
  await expect(page.getByText("Write release notes")).toHaveCount(0);

  const source = page.getByRole("button", { name: "Customer interview synthesis", exact: true });
  const target = page.getByRole("button", { name: "Notification preferences", exact: true });
  const plannedColumn = page.locator("article.column").filter({ has: page.getByRole("button", { name: "Planned" }) });

  if (testInfo.project.name === "desktop") {
    const sourceBox = await source.boundingBox();
    const targetBox = await target.boundingBox();
    expect(sourceBox).not.toBeNull();
    expect(targetBox).not.toBeNull();
    await page.mouse.move(sourceBox!.x + sourceBox!.width / 2, sourceBox!.y + sourceBox!.height / 2);
    await page.mouse.down();
    await page.mouse.move(sourceBox!.x + sourceBox!.width / 2 + 12, sourceBox!.y + sourceBox!.height / 2, { steps: 4 });
    await page.mouse.move(targetBox!.x + targetBox!.width / 2, targetBox!.y + targetBox!.height / 2, { steps: 20 });
    await page.mouse.up();
    await expect(plannedColumn.getByText("Customer interview synthesis")).toBeVisible();
  } else {
    const board = page.getByLabel("Product roadmap Kanban board");
    expect(await board.evaluate((element) => element.scrollWidth > element.clientWidth)).toBe(true);
    await plannedColumn.scrollIntoViewIfNeeded();
    await expect(target).toBeVisible();
  }

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { name: "Sign in to your workspace" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Product roadmap" })).toHaveCount(0);

  const expectedAuthenticationErrors = browserErrors.filter((message) => message.includes("401 (Unauthorized)"));
  expect(expectedAuthenticationErrors).toHaveLength(2);
  expect(browserErrors.filter((message) => !message.includes("401 (Unauthorized)"))).toEqual([]);
});
