import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { cloneBoard, makeBoard } from "@/test/boardFixture";

const api = vi.hoisted(() => ({
  getChatHistory: vi.fn(),
  sendChatMessage: vi.fn(),
}));

vi.mock("@/lib/api", async (importOriginal) => ({
  ...await importOriginal<typeof import("@/lib/api")>(),
  ...api,
}));

import { ChatSidebar } from "./ChatSidebar";

function renderSidebar(overrides: Partial<React.ComponentProps<typeof ChatSidebar>> = {}) {
  const props = {
    autoFocus: true,
    disabled: false,
    onBoardChange: vi.fn(),
    onClose: vi.fn(),
    onPendingChange: vi.fn(),
    ...overrides,
  };
  render(<ChatSidebar {...props} />);
  return props;
}

beforeEach(() => {
  vi.clearAllMocks();
  api.getChatHistory.mockResolvedValue({ messages: [] });
});

describe("ChatSidebar", () => {
  it("shows ordered persisted history and closes with Escape", async () => {
    const user = userEvent.setup();
    api.getChatHistory.mockResolvedValueOnce({
      messages: [
        { role: "user", content: "What is next?", sequence: 0 },
        { role: "assistant", content: "Review the launch card.", sequence: 1 },
      ],
    });
    const props = renderSidebar();

    expect(screen.getByText("Loading conversation…")).toBeInTheDocument();
    const messages = await screen.findAllByRole("article");
    expect(messages.map((message) => message.textContent)).toEqual([
      "YouWhat is next?",
      "Flowboard AIReview the launch card.",
    ]);
    const composer = screen.getByLabelText("Message the board assistant");
    await waitFor(() => expect(composer).toHaveFocus());
    await user.keyboard("{Escape}");
    expect(props.onClose).toHaveBeenCalledOnce();
  });

  it("sends with Enter, renders a text-only response, and replaces the canonical board", async () => {
    const user = userEvent.setup();
    const updated = cloneBoard(makeBoard());
    api.sendChatMessage.mockResolvedValueOnce({
      message: "There are two items in progress.",
      appliedOperations: [],
      board: updated,
      provider: "openai",
      model: "gpt-4o-mini",
    });
    const props = renderSidebar();
    await screen.findByText("Plan with your board");

    const composer = screen.getByLabelText("Message the board assistant");
    await user.type(composer, "What is in progress?{Enter}");

    expect(api.sendChatMessage).toHaveBeenCalledWith("What is in progress?");
    expect(await screen.findByText("There are two items in progress.")).toBeInTheDocument();
    expect(props.onBoardChange).toHaveBeenCalledWith(updated);
    expect(props.onPendingChange).toHaveBeenNthCalledWith(1, true);
    expect(props.onPendingChange).toHaveBeenLastCalledWith(false);
    expect(screen.queryByLabelText("Board changes")).not.toBeInTheDocument();
    expect(composer).toHaveValue("");
  });

  it("shows server-validated board changes and blocks duplicate submissions while pending", async () => {
    const user = userEvent.setup();
    const updated = cloneBoard(makeBoard());
    updated.columns[0].cards.push({
      id: "new",
      title: "Launch notes",
      details: "",
      position: 3,
      updatedAt: "2026-08-29T12:00:00.000Z",
    });
    let resolveChat!: (value: unknown) => void;
    api.sendChatMessage.mockReturnValueOnce(new Promise((resolve) => {
      resolveChat = resolve;
    }));
    renderSidebar();
    await screen.findByText("Plan with your board");

    const composer = screen.getByLabelText("Message the board assistant");
    await user.type(composer, "Create launch notes");
    await user.click(screen.getByRole("button", { name: "Send message" }));
    expect(screen.getByRole("status")).toHaveTextContent("AI is working");
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Send message" }));
    expect(api.sendChatMessage).toHaveBeenCalledOnce();

    await act(async () => resolveChat({
      message: "Created it.",
      appliedOperations: ['Created "Launch notes" in "Backlog".'],
      board: updated,
      provider: "openai",
      model: "gpt-4o-mini",
    }));

    const changes = await screen.findByLabelText("Board changes");
    expect(within(changes).getByText("Board updated")).toBeInTheDocument();
    expect(within(changes).getByText('Created "Launch notes" in "Backlog".')).toBeInTheDocument();
  });

  it("preserves the message after an error so the request can be retried", async () => {
    const user = userEvent.setup();
    api.sendChatMessage
      .mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValueOnce({
        message: "Done on retry.",
        appliedOperations: [],
        board: makeBoard(),
        provider: "anthropic",
        model: "claude-haiku-4-5-20251001",
      });
    renderSidebar();
    await screen.findByText("Plan with your board");

    const composer = screen.getByLabelText("Message the board assistant");
    await user.type(composer, "Try this request");
    await user.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Your board was not changed");
    expect(composer).toHaveValue("Try this request");
    await user.click(screen.getByRole("button", { name: "Send message" }));
    expect(await screen.findByText("Done on retry.")).toBeInTheDocument();
    expect(api.sendChatMessage).toHaveBeenCalledTimes(2);
  });

  it("allows Shift+Enter and reports the server message limit accessibly", async () => {
    const user = userEvent.setup();
    renderSidebar();
    await screen.findByText("Plan with your board");
    const composer = screen.getByLabelText("Message the board assistant");

    await user.type(composer, "first{Shift>}{Enter}{/Shift}second");
    expect(composer).toHaveValue("first\nsecond");
    expect(api.sendChatMessage).not.toHaveBeenCalled();

    fireEvent.change(composer, { target: { value: "x".repeat(2001) } });
    expect(screen.getByText("Keep your message under 2,000 characters.")).toBeInTheDocument();
    expect(composer).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
  });
});
