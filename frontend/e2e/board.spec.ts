import { expect, Locator, Page, test } from "@playwright/test";


async function dragCard(page: Page, source: Locator, target: Locator) {
  await source.scrollIntoViewIfNeeded();
  const sourceBox = await source.boundingBox();
  const targetBox = await target.boundingBox();
  expect(sourceBox).not.toBeNull();
  expect(targetBox).not.toBeNull();
  await page.mouse.move(sourceBox!.x + sourceBox!.width / 2, sourceBox!.y + sourceBox!.height / 2);
  await page.mouse.down();
  await page.mouse.move(
    sourceBox!.x + sourceBox!.width / 2 + 12,
    sourceBox!.y + sourceBox!.height / 2,
    { steps: 4 },
  );
  await page.mouse.move(targetBox!.x + targetBox!.width / 2, targetBox!.y + targetBox!.height / 2, { steps: 20 });
  await page.mouse.up();
}


test("persists the complete manual board workflow without browser errors", async ({ page }, testInfo) => {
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
  await expect(page.getByText("Product team \u00b7 Q3", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Add task" })).toHaveCount(5);

  expect(page.url()).not.toContain("password");
  expect(await page.evaluate(() => ({ local: localStorage.length, session: sessionStorage.length }))).toEqual({
    local: 0,
    session: 0,
  });

  const firstColumn = page.locator("article.column").first();
  const secondColumn = page.locator("article.column").nth(1);
  const runId = Date.now().toString().slice(-6);
  const columnName = `Ideas ${testInfo.project.name}`;
  const createdTitle = `Browser task ${testInfo.project.name} ${runId}`;
  const editedTitle = `Edited task ${testInfo.project.name} ${runId}`;

  await firstColumn.locator(".column-title").click();
  await firstColumn.locator(".rename-form input").fill(columnName);
  await firstColumn.getByRole("button", { name: "Save column name" }).click();
  await expect(firstColumn.getByRole("button", { name: columnName })).toBeVisible();
  await page.reload();
  await expect(firstColumn.getByRole("button", { name: columnName })).toBeVisible();

  await firstColumn.getByRole("button", { name: "Add task" }).click();
  await page.getByPlaceholder("What needs doing?").fill(createdTitle);
  await page.getByPlaceholder("Add a little context\u2026").fill("Created through the persistent browser workflow.");
  await firstColumn.locator("form.add-card-form").getByRole("button", { name: "Add task" }).click();
  await expect(firstColumn.getByText(createdTitle)).toBeVisible();
  await page.reload();
  await expect(firstColumn.getByText(createdTitle)).toBeVisible();

  await firstColumn.getByRole("button", { name: `Edit ${createdTitle}` }).click();
  const dialog = page.getByRole("dialog", { name: "Edit task" });
  await dialog.getByLabel("Task title").fill(editedTitle);
  await dialog.getByLabel("Details").fill("Edited and persisted through FastAPI.");
  await dialog.getByRole("button", { name: "Save changes" }).click();
  await expect(firstColumn.getByText(editedTitle)).toBeVisible();
  await page.reload();
  await expect(firstColumn.getByText(editedTitle)).toBeVisible();

  if (testInfo.project.name === "desktop") {
    const moveTarget = secondColumn.locator("article.task-card").first();
    await dragCard(page, firstColumn.getByRole("button", { name: editedTitle, exact: true }), moveTarget);
    await expect(secondColumn.getByText(editedTitle)).toBeVisible();
    await page.reload();
    await expect(secondColumn.getByText(editedTitle)).toBeVisible();

    const cards = secondColumn.locator("article.task-card");
    const lastCard = cards.last();
    await dragCard(page, secondColumn.getByRole("button", { name: editedTitle, exact: true }), lastCard);
    await page.reload();
    await expect(secondColumn.getByText(editedTitle)).toBeVisible();
  } else {
    const board = page.getByLabel("Product roadmap Kanban board");
    expect(await board.evaluate((element) => element.scrollWidth > element.clientWidth)).toBe(true);
  }

  const taskColumn = testInfo.project.name === "desktop" ? secondColumn : firstColumn;
  await taskColumn.getByRole("button", { name: `Delete ${editedTitle}` }).click();
  await expect(page.getByText(editedTitle)).toHaveCount(0);
  await page.reload();
  await expect(page.getByText(editedTitle)).toHaveCount(0);

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { name: "Sign in to your workspace" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Product roadmap" })).toHaveCount(0);

  const expectedAuthenticationErrors = browserErrors.filter((message) => message.includes("401 (Unauthorized)"));
  expect(expectedAuthenticationErrors).toHaveLength(2);
  expect(browserErrors.filter((message) => !message.includes("401 (Unauthorized)"))).toEqual([]);
});


test("restores the canonical board when move persistence fails", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name === "compact", "The compact project verifies responsive board behavior.");
  await page.goto("/");
  await page.getByLabel("Username").fill("user");
  await page.getByLabel("Password").fill("password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Product roadmap" })).toBeVisible();

  const firstColumn = page.locator("article.column").first();
  const secondColumn = page.locator("article.column").nth(1);
  const source = firstColumn.locator("article.task-card").first();
  const sourceTitle = await source.getAttribute("aria-label");
  expect(sourceTitle).toBeTruthy();
  await page.route("**/api/cards/*/move", async (route) => {
    await route.fulfill({
      status: 409,
      contentType: "application/json",
      body: JSON.stringify({ detail: "The target position is no longer available." }),
    });
  });

  await dragCard(page, source, secondColumn.locator("article.task-card").first());

  await expect(page.locator(".board-error")).toContainText("latest board has been restored");
  await expect(firstColumn.getByText(sourceTitle!)).toBeVisible();
  await page.reload();
  await expect(firstColumn.getByText(sourceTitle!)).toBeVisible();
});
