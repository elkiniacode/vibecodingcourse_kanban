import { expect, Page, test } from "@playwright/test";
import type { Board, ChatMessage } from "../lib/api";

async function signIn(page: Page): Promise<Board> {
  await page.goto("/");
  await page.getByLabel("Username").fill("user");
  await page.getByLabel("Password").fill("password");
  const boardResponse = page.waitForResponse((response) => (
    response.url().endsWith("/api/board") && response.status() === 200
  ));
  await page.getByRole("button", { name: "Sign in" }).click();
  return (await (await boardResponse).json()) as Board;
}

async function sendMessage(page: Page, message: string) {
  const composer = page.getByLabel("Message the board assistant");
  await composer.fill(message);
  await page.getByRole("button", { name: "Send message" }).click();
}

function reindex(board: Board): Board {
  return {
    ...board,
    columns: board.columns.map((column) => ({
      ...column,
      cards: column.cards.map((card, position) => ({ ...card, position })),
    })),
  };
}

test("applies natural-language AI changes and restores chat and board after reload", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name === "compact", "The compact project verifies the responsive drawer separately.");
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error" && !message.text().includes("401 (Unauthorized)")) {
      errors.push(message.text());
    }
  });

  const history: ChatMessage[] = [];
  await page.route("**/api/chat/history", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({ messages: history }),
  }));
  let board = await signIn(page);
  const desktopSidebar = page.getByRole("complementary", { name: "AI board assistant" });
  await expect(desktopSidebar).toBeVisible();
  const boardPane = page.locator(".board-pane");
  const [boardPaneBox, sidebarBox] = await Promise.all([
    boardPane.boundingBox(),
    desktopSidebar.boundingBox(),
  ]);
  expect(boardPaneBox).not.toBeNull();
  expect(sidebarBox).not.toBeNull();
  expect(sidebarBox!.x).toBeGreaterThanOrEqual(boardPaneBox!.x + boardPaneBox!.width - 1);
  expect(await boardPane.evaluate((element) => getComputedStyle(element).overflow)).toBe("hidden");
  const lastColumnBox = await page.locator("article.column").last().boundingBox();
  expect(lastColumnBox).not.toBeNull();
  expect(lastColumnBox!.x + lastColumnBox!.width).toBeLessThanOrEqual(
    boardPaneBox!.x + boardPaneBox!.width + 1,
  );

  await page.route("**/api/board", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify(board),
  }));
  let requestNumber = 0;
  await page.route("**/api/chat", async (route) => {
    const message = String(route.request().postDataJSON().message);
    requestNumber += 1;
    const appliedOperations: string[] = [];
    let assistant = "Done.";
    if (requestNumber === 1) {
      board.columns[0].cards.push({
        id: "ai-browser-card",
        title: "AI browser task",
        details: "Created from natural language.",
        position: board.columns[0].cards.length,
        updatedAt: "2026-08-29T12:00:00.000Z",
      });
      assistant = "I created the task.";
      appliedOperations.push('Created "AI browser task" in "Backlog".');
    } else if (requestNumber === 2) {
      const card = board.columns[0].cards.find((item) => item.id === "ai-browser-card")!;
      card.title = "AI browser task edited";
      assistant = "I updated the task.";
      appliedOperations.push('Updated "AI browser task edited".');
    } else if (requestNumber === 3) {
      const source = board.columns[0].cards;
      const card = source.splice(source.findIndex((item) => item.id === "ai-browser-card"), 1)[0];
      board.columns[1].cards.unshift(card);
      board = reindex(board);
      assistant = "I moved the task.";
      appliedOperations.push('Moved "AI browser task edited" to "Planned" at position 1.');
    } else {
      board.columns[0].cards.push({
        id: "ai-multi-one",
        title: "First batch task",
        details: "",
        position: board.columns[0].cards.length,
        updatedAt: "2026-08-29T12:01:00.000Z",
      });
      board.columns[1].cards.push({
        id: "ai-multi-two",
        title: "Second batch task",
        details: "",
        position: board.columns[1].cards.length,
        updatedAt: "2026-08-29T12:01:00.000Z",
      });
      assistant = "I created both tasks.";
      appliedOperations.push(
        'Created "First batch task" in "Backlog".',
        'Created "Second batch task" in "Planned".',
      );
    }
    board = reindex(board);
    history.push(
      { role: "user", content: message, sequence: history.length },
      { role: "assistant", content: assistant, sequence: history.length + 1 },
    );
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        message: assistant,
        appliedOperations,
        board,
        provider: "openai",
        model: "gpt-4o-mini",
      }),
    });
  });

  await sendMessage(page, "Create a task called AI browser task in Backlog");
  await expect(page.getByText("AI browser task", { exact: true })).toBeVisible();
  await expect(page.getByLabel("Board changes").last()).toContainText("Created");

  await sendMessage(page, "Edit that task title to AI browser task edited");
  await expect(page.getByText("AI browser task edited", { exact: true })).toBeVisible();

  await sendMessage(page, "Move AI browser task edited to the top of Planned");
  await expect(page.locator("article.column").nth(1).getByText("AI browser task edited")).toBeVisible();

  await sendMessage(page, "Create First batch task in Backlog and Second batch task in Planned");
  await expect(page.getByText("First batch task", { exact: true })).toBeVisible();
  await expect(page.getByText("Second batch task", { exact: true })).toBeVisible();

  await page.reload();
  await expect(page.locator("article.column").nth(1).getByText("AI browser task edited")).toBeVisible();
  await expect(page.getByText("I created both tasks.")).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath("chat-desktop.png"), fullPage: true });
  expect(errors).toEqual([]);
});

test("keeps the board unchanged for text-only chat and provider failure", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name === "compact", "The compact project verifies the responsive drawer separately.");
  await page.route("**/api/chat/history", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({ messages: [] }),
  }));
  const board = await signIn(page);
  const originalTitles = board.columns.flatMap((column) => column.cards.map((card) => card.title));
  let calls = 0;
  await page.route("**/api/chat", async (route) => {
    calls += 1;
    if (calls === 1) {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          message: "You have five workflow columns.",
          appliedOperations: [],
          board,
          provider: "anthropic",
          model: "claude-haiku-4-5-20251001",
        }),
      });
      return;
    }
    await route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({ detail: "The AI service is unavailable. Try again." }),
    });
  });

  await sendMessage(page, "How many workflow columns are there?");
  await expect(page.getByText("You have five workflow columns.")).toBeVisible();
  expect(await page.locator("article.task-card h2").allTextContents()).toEqual(originalTitles);

  await sendMessage(page, "Try to change the board");
  await expect(page.locator(".chat-error")).toContainText("Your board was not changed");
  expect(await page.locator("article.task-card h2").allTextContents()).toEqual(originalTitles);
});

test("uses a compact drawer and returns focus when it closes", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name === "desktop", "The desktop project verifies the integrated sidebar.");
  await page.route("**/api/chat/history", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({ messages: [] }),
  }));
  await signIn(page);
  const trigger = page.getByRole("button", { name: "Ask AI" });
  await expect(trigger).toBeVisible();
  await expect(page.getByRole("complementary", { name: "AI board assistant" })).toHaveCount(0);

  await trigger.click();
  const sidebar = page.getByRole("complementary", { name: "AI board assistant" });
  await expect(sidebar).toBeVisible();
  await expect(page.getByLabel("Message the board assistant")).toBeFocused();
  const box = await sidebar.boundingBox();
  expect(box).not.toBeNull();
  expect(box!.width).toBeLessThanOrEqual(362);
  await page.screenshot({ path: testInfo.outputPath("chat-compact.png"), fullPage: true });

  await page.getByRole("button", { name: "Close AI assistant" }).click();
  await expect(sidebar).toHaveCount(0);
  await expect(trigger).toBeFocused();
  await expect(page.getByLabel("Product roadmap Kanban board")).toBeVisible();
});
