import { act, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const dnd = vi.hoisted(() => ({
  onDragEnd: null as ((event: { active: { id: string }; over: { id: string } | null }) => void) | null,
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

describe("KanbanBoard drag completion", () => {
  it("moves a card into the column containing the drop target", () => {
    render(<KanbanBoard />);
    const plannedColumn = screen.getByRole("button", { name: "Planned" }).closest("article")!;

    act(() => dnd.onDragEnd?.({ active: { id: "card-1" }, over: { id: "card-5" } }));

    expect(within(plannedColumn).getByText("Customer interview synthesis")).toBeInTheDocument();
    expect(screen.getByText("10 active tasks")).toBeInTheDocument();
  });
});
