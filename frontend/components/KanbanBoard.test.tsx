import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { cloneBoard, makeBoard } from "@/test/boardFixture";

const api = vi.hoisted(() => ({
  getBoard: vi.fn(),
  renameColumn: vi.fn(),
  createCard: vi.fn(),
  editCard: vi.fn(),
  deleteCard: vi.fn(),
  moveCard: vi.fn(),
  getChatHistory: vi.fn(),
  sendChatMessage: vi.fn(),
}));

vi.mock("@/lib/api", async (importOriginal) => ({
  ...await importOriginal<typeof import("@/lib/api")>(),
  ...api,
}));

import { KanbanBoard } from "./KanbanBoard";

beforeEach(() => {
  vi.clearAllMocks();
  api.getBoard.mockResolvedValue(makeBoard());
  api.getChatHistory.mockResolvedValue({ messages: [] });
});

describe("KanbanBoard", () => {
  it("loads and renders the fixed five-column board from the API", async () => {
    render(<KanbanBoard />);

    expect(screen.getByText("Loading your board\u2026")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Product roadmap" })).toBeInTheDocument();
    expect(screen.getByText("Product team \u00b7 Q3")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Add task" })).toHaveLength(5);
    expect(screen.getByText("10 active tasks")).toBeInTheDocument();
    expect(screen.getAllByText("Updated 2026-08-27")).toHaveLength(10);
  });

  it("opens and closes the AI assistant and returns focus to its trigger", async () => {
    const user = userEvent.setup();
    render(<KanbanBoard username="user" onLogout={vi.fn()} />);
    await screen.findByRole("heading", { name: "Product roadmap" });

    const close = await screen.findByRole("button", { name: "Close AI assistant" });
    await user.click(close);
    const trigger = screen.getByRole("button", { name: "Ask AI" });

    expect(screen.queryByRole("complementary", { name: "AI board assistant" })).not.toBeInTheDocument();
    await waitFor(() => expect(trigger).toHaveFocus());
    await user.click(trigger);
    expect(await screen.findByRole("complementary", { name: "AI board assistant" })).toBeInTheDocument();
    await waitFor(() => expect(screen.getByLabelText("Message the board assistant")).toHaveFocus());
  });

  it("creates a task and uses the canonical response", async () => {
    const user = userEvent.setup();
    const current = makeBoard();
    const column = current.columns[0];
    const updated = cloneBoard(current);
    updated.columns[0].cards.push({
      id: "00000000-0000-0000-0000-000000000099",
      title: "Server release notes",
      details: "Canonical details",
      position: 3,
      updatedAt: "2026-08-27T13:00:00.000Z",
    });
    api.getBoard.mockResolvedValueOnce(current);
    api.createCard.mockResolvedValueOnce(updated);
    render(<KanbanBoard />);
    await screen.findByRole("heading", { name: "Product roadmap" });

    const board = screen.getByLabelText("Product roadmap Kanban board");
    await user.click(within(board).getAllByRole("button", { name: "Add task" })[0]);
    const titleInput = screen.getByPlaceholderText("What needs doing?");
    await user.type(titleInput, "Write release notes");
    await user.type(screen.getByPlaceholderText("Add a little context\u2026"), "Draft details");
    await user.click(within(titleInput.closest("form")!).getByRole("button", { name: "Add task" }));

    expect(api.createCard).toHaveBeenCalledWith(column.id, "Write release notes", "Draft details");
    expect(await screen.findByText("Server release notes")).toBeInTheDocument();
    expect(screen.getByText("11 active tasks")).toBeInTheDocument();
  });

  it("renames a column through the API", async () => {
    const user = userEvent.setup();
    const current = makeBoard();
    const updated = cloneBoard(current);
    updated.columns[0].title = "Ideas";
    api.getBoard.mockResolvedValueOnce(current);
    api.renameColumn.mockResolvedValueOnce(updated);
    render(<KanbanBoard />);
    await screen.findByRole("heading", { name: "Product roadmap" });

    await user.click(screen.getByRole("button", { name: "Backlog" }));
    const input = screen.getByLabelText("Rename Backlog column");
    await user.clear(input);
    await user.type(input, "Ideas");
    await user.click(screen.getByRole("button", { name: "Save column name" }));

    expect(api.renameColumn).toHaveBeenCalledWith(current.columns[0].id, "Ideas");
    expect(await screen.findByRole("button", { name: "Ideas" })).toBeInTheDocument();
  });

  it("keeps the add form open and reports accessible validation for an empty title", async () => {
    const user = userEvent.setup();
    render(<KanbanBoard />);
    await screen.findByRole("heading", { name: "Product roadmap" });
    await user.click(screen.getAllByRole("button", { name: "Add task" })[0]);
    const form = screen.getByPlaceholderText("What needs doing?").closest("form")!;

    await user.click(within(form).getByRole("button", { name: "Add task" }));

    expect(screen.getByRole("alert")).toHaveTextContent("Enter a task title.");
    expect(screen.getByPlaceholderText("What needs doing?")).toBeInTheDocument();
    expect(api.createCard).not.toHaveBeenCalled();
  });

  it("edits a task in the focused dialog", async () => {
    const user = userEvent.setup();
    const current = makeBoard();
    const card = current.columns[0].cards[0];
    const updated = cloneBoard(current);
    updated.columns[0].cards[0] = { ...card, title: "Edited task", details: "Edited details" };
    api.getBoard.mockResolvedValueOnce(current);
    api.editCard.mockResolvedValueOnce(updated);
    render(<KanbanBoard />);
    await screen.findByRole("heading", { name: "Product roadmap" });

    const editButton = screen.getByRole("button", { name: `Edit ${card.title}` });
    await user.click(editButton);
    const dialog = screen.getByRole("dialog", { name: "Edit task" });
    const title = within(dialog).getByLabelText("Task title");
    expect(title).toHaveFocus();
    await user.clear(title);
    await user.type(title, "Edited task");
    await user.clear(within(dialog).getByLabelText("Details"));
    await user.type(within(dialog).getByLabelText("Details"), "Edited details");
    await user.click(within(dialog).getByRole("button", { name: "Save changes" }));

    expect(api.editCard).toHaveBeenCalledWith(card.id, "Edited task", "Edited details");
    expect(await screen.findByText("Edited task")).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    await waitFor(() => expect(editButton).toHaveFocus());
  });

  it("deletes an existing task using the canonical response", async () => {
    const user = userEvent.setup();
    const current = makeBoard();
    const card = current.columns[0].cards[0];
    const updated = cloneBoard(current);
    updated.columns[0].cards.shift();
    api.getBoard.mockResolvedValueOnce(current);
    api.deleteCard.mockResolvedValueOnce(updated);
    render(<KanbanBoard />);
    await screen.findByRole("heading", { name: "Product roadmap" });

    await user.click(screen.getByRole("button", { name: `Delete ${card.title}` }));

    expect(api.deleteCard).toHaveBeenCalledWith(card.id);
    await waitFor(() => expect(screen.queryByText(card.title)).not.toBeInTheDocument());
    expect(screen.getByText("9 active tasks")).toBeInTheDocument();
  });

  it("shows a retry state when loading fails", async () => {
    const user = userEvent.setup();
    api.getBoard.mockRejectedValueOnce(new Error("offline")).mockResolvedValueOnce(makeBoard());
    render(<KanbanBoard />);

    expect(await screen.findByRole("alert")).toHaveTextContent("We could not load your board.");
    await user.click(screen.getByRole("button", { name: "Retry" }));

    expect(await screen.findByRole("heading", { name: "Product roadmap" })).toBeInTheDocument();
    expect(api.getBoard).toHaveBeenCalledTimes(2);
  });

  it("renders an empty state in every empty column", async () => {
    const empty = makeBoard();
    empty.columns.forEach((column) => {
      column.cards = [];
    });
    api.getBoard.mockResolvedValueOnce(empty);
    render(<KanbanBoard />);

    expect(await screen.findAllByText("No tasks yet.")).toHaveLength(5);
    expect(screen.getByText("0 active tasks")).toBeInTheDocument();
  });

  it("preserves confirmed state and prevents duplicate writes when a mutation fails", async () => {
    const user = userEvent.setup();
    const current = makeBoard();
    const card = current.columns[0].cards[0];
    let rejectDelete!: (error: Error) => void;
    api.getBoard.mockResolvedValueOnce(current);
    api.deleteCard.mockReturnValueOnce(new Promise((_resolve, reject) => {
      rejectDelete = reject;
    }));
    render(<KanbanBoard />);
    await screen.findByRole("heading", { name: "Product roadmap" });

    const deleteButton = screen.getByRole("button", { name: `Delete ${card.title}` });
    await user.click(deleteButton);
    expect(deleteButton).toBeDisabled();
    await user.click(deleteButton);
    rejectDelete(new Error("offline"));

    expect(await screen.findByRole("alert")).toHaveTextContent("confirmed board has been preserved");
    expect(api.deleteCard).toHaveBeenCalledOnce();
    expect(screen.getByText(card.title)).toBeInTheDocument();
  });
});
