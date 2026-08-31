import { act, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { cloneBoard, makeBoard } from "@/test/boardFixture";

const dnd = vi.hoisted(() => ({
  onDragEnd: null as ((event: { active: { id: string }; over: { id: string } | null }) => Promise<void> | void) | null,
}));

const api = vi.hoisted(() => ({
  getBoard: vi.fn(),
  moveCard: vi.fn(),
  getChatHistory: vi.fn(),
}));

vi.mock("@/lib/api", async (importOriginal) => ({
  ...await importOriginal<typeof import("@/lib/api")>(),
  getBoard: api.getBoard,
  moveCard: api.moveCard,
  getChatHistory: api.getChatHistory,
}));

vi.mock("@dnd-kit/core", async () => {
  const React = await import("react");
  return {
    DndContext: ({ children, onDragEnd }: { children: React.ReactNode; onDragEnd: typeof dnd.onDragEnd }) => {
      dnd.onDragEnd = onDragEnd;
      return React.createElement(React.Fragment, null, children);
    },
    DragOverlay: ({ children }: { children: React.ReactNode }) => React.createElement(React.Fragment, null, children),
    PointerSensor: function PointerSensor() {},
    closestCorners: vi.fn(),
    useDroppable: () => ({ setNodeRef: vi.fn(), isOver: false }),
    useSensor: vi.fn(),
    useSensors: () => [],
  };
});

vi.mock("@dnd-kit/sortable", async () => {
  const React = await import("react");
  return {
    SortableContext: ({ children }: { children: React.ReactNode }) => React.createElement(React.Fragment, null, children),
    useSortable: () => ({
      attributes: {},
      listeners: {},
      setNodeRef: vi.fn(),
      transform: null,
      transition: undefined,
      isDragging: false,
    }),
    verticalListSortingStrategy: {},
  };
});

vi.mock("@dnd-kit/utilities", () => ({ CSS: { Transform: { toString: () => undefined } } }));

import { KanbanBoard } from "./KanbanBoard";

beforeEach(() => {
  vi.clearAllMocks();
  dnd.onDragEnd = null;
  api.getChatHistory.mockResolvedValue({ messages: [] });
});

describe("KanbanBoard drag completion", () => {
  it("moves immediately and then adopts the canonical response", async () => {
    const current = makeBoard();
    const source = current.columns[0];
    const target = current.columns[1];
    const movedCard = source.cards[0];
    const canonical = cloneBoard(current);
    canonical.columns[0].cards.shift();
    canonical.columns[1].cards.splice(1, 0, { ...movedCard, position: 1 });
    let resolveMove!: (board: typeof canonical) => void;
    api.getBoard.mockResolvedValueOnce(current);
    api.moveCard.mockReturnValueOnce(new Promise((resolve) => {
      resolveMove = resolve;
    }));
    render(<KanbanBoard />);
    await screen.findByRole("heading", { name: "Product roadmap" });
    const plannedColumn = screen.getByRole("button", { name: "Planned" }).closest("article")!;

    act(() => {
      void dnd.onDragEnd?.({ active: { id: movedCard.id }, over: { id: target.cards[1].id } });
    });

    expect(within(plannedColumn).getByText(movedCard.title)).toBeInTheDocument();
    expect(api.moveCard).toHaveBeenCalledWith(movedCard.id, target.id, 1);

    await act(async () => resolveMove(canonical));
    expect(within(plannedColumn).getByText(movedCard.title)).toBeInTheDocument();
  });

  it("restores and refetches the confirmed board after persistence fails", async () => {
    const current = makeBoard();
    const source = current.columns[0];
    const target = current.columns[1];
    const movedCard = source.cards[0];
    api.getBoard.mockResolvedValueOnce(current).mockResolvedValueOnce(cloneBoard(current));
    api.moveCard.mockRejectedValueOnce(new Error("offline"));
    render(<KanbanBoard />);
    await screen.findByRole("heading", { name: "Product roadmap" });

    await act(async () => {
      await dnd.onDragEnd?.({ active: { id: movedCard.id }, over: { id: target.cards[0].id } });
    });

    const backlogColumn = screen.getByRole("button", { name: "Backlog" }).closest("article")!;
    expect(within(backlogColumn).getByText(movedCard.title)).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("confirmed board has been preserved");
    expect(api.getBoard).toHaveBeenCalledTimes(2);
  });
});
