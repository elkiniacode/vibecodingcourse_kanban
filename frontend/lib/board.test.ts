import { describe, expect, it } from "vitest";
import { boardReducer, findColumnId, initialBoard } from "./board";

describe("boardReducer", () => {
  it("renames a column without changing the number of columns", () => {
    const state = boardReducer(initialBoard, { type: "rename-column", columnId: "backlog", title: "Ideas" });
    expect(state.columns).toHaveLength(5);
    expect(state.columns[0].title).toBe("Ideas");
  });

  it("ignores an empty column name", () => {
    expect(boardReducer(initialBoard, { type: "rename-column", columnId: "backlog", title: "  " })).toBe(initialBoard);
  });

  it("adds and deletes a card", () => {
    const added = boardReducer(initialBoard, {
      type: "add-card",
      columnId: "review",
      card: { id: "new-card", title: "New card", details: "Details" },
    });
    expect(added.columns[3].cards.at(-1)?.title).toBe("New card");

    const deleted = boardReducer(added, { type: "delete-card", columnId: "review", cardId: "new-card" });
    expect(deleted.columns[3].cards.some((card) => card.id === "new-card")).toBe(false);
  });

  it("moves a card between columns at the requested position", () => {
    const state = boardReducer(initialBoard, {
      type: "move-card",
      cardId: "card-1",
      fromColumnId: "backlog",
      toColumnId: "complete",
      toIndex: 1,
    });
    expect(state.columns[0].cards.some((card) => card.id === "card-1")).toBe(false);
    expect(state.columns[4].cards[1].id).toBe("card-1");
  });

  it("reorders a card within one column without duplicating it", () => {
    const state = boardReducer(initialBoard, {
      type: "move-card",
      cardId: "card-1",
      fromColumnId: "backlog",
      toColumnId: "backlog",
      toIndex: 2,
    });
    expect(state.columns[0].cards.map((card) => card.id)).toEqual(["card-2", "card-3", "card-1"]);
  });
});
describe("findColumnId", () => {
  it("finds columns from both column and card ids", () => {
    expect(findColumnId(initialBoard.columns, "planned")).toBe("planned");
    expect(findColumnId(initialBoard.columns, "card-8")).toBe("review");
    expect(findColumnId(initialBoard.columns, "missing")).toBeUndefined();
  });
});
