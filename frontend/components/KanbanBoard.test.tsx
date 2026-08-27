import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { KanbanBoard } from "./KanbanBoard";

describe("KanbanBoard", () => {
  it("renders the fixed five-column board with dummy data", () => {
    render(<KanbanBoard />);
    expect(screen.getByRole("heading", { name: "Product roadmap" })).toBeInTheDocument();
    expect(screen.getAllByRole("article")).toHaveLength(5);
    expect(screen.getAllByRole("button", { name: "Add task" })).toHaveLength(5);
    expect(screen.getByText("10 active tasks")).toBeInTheDocument();
  });

  it("adds a task with a title and details", async () => {
    const user = userEvent.setup();
    render(<KanbanBoard />);
    const board = screen.getByLabelText("Product roadmap Kanban board");
    await user.click(within(board).getAllByRole("button", { name: "Add task" })[0]);
    const titleInput = screen.getByPlaceholderText("What needs doing?");
    await user.type(titleInput, "Write release notes");
    await user.type(screen.getByPlaceholderText("Add a little context…"), "Summarize the shipped improvements.");
    await user.click(within(titleInput.closest("form")!).getByRole("button", { name: "Add task" }));
    expect(screen.getByText("Write release notes")).toBeInTheDocument();
    expect(screen.getByText("11 active tasks")).toBeInTheDocument();
  });

  it("renames a column", async () => {
    const user = userEvent.setup();
    render(<KanbanBoard />);
    await user.click(screen.getByRole("button", { name: "Backlog" }));
    const input = screen.getByLabelText("Rename Backlog column");
    await user.clear(input);
    await user.type(input, "Ideas");
    await user.click(screen.getByRole("button", { name: "Save column name" }));
    expect(screen.getByRole("button", { name: "Ideas" })).toBeInTheDocument();
  });

  it("keeps the add form open when the title is empty", async () => {
    const user = userEvent.setup();
    render(<KanbanBoard />);
    await user.click(screen.getAllByRole("button", { name: "Add task" })[0]);
    const form = screen.getByPlaceholderText("What needs doing?").closest("form")!;

    await user.click(within(form).getByRole("button", { name: "Add task" }));

    expect(screen.getByPlaceholderText("What needs doing?")).toBeInTheDocument();
    expect(screen.getByText("10 active tasks")).toBeInTheDocument();
  });

  it("deletes an existing task", async () => {
    const user = userEvent.setup();
    render(<KanbanBoard />);
    await user.click(screen.getByRole("button", { name: "Delete Customer interview synthesis" }));
    expect(screen.queryByText("Customer interview synthesis")).not.toBeInTheDocument();
    expect(screen.getByText("9 active tasks")).toBeInTheDocument();
  });
});
