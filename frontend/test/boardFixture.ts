import type { Board } from "@/lib/api";
import { initialBoard } from "@/lib/board";


export function makeBoard(): Board {
  return {
    id: "00000000-0000-0000-0000-000000000001",
    title: initialBoard.title,
    columns: initialBoard.columns.map((column, columnIndex) => ({
      ...column,
      id: `00000000-0000-0000-0000-00000000001${columnIndex}`,
      position: columnIndex,
      cards: column.cards.map((card, cardIndex) => ({
        ...card,
        id: `00000000-0000-0000-${columnIndex.toString().padStart(4, "0")}-${cardIndex.toString().padStart(12, "0")}`,
        position: cardIndex,
        updatedAt: "2026-08-27T12:00:00.000Z",
      })),
    })),
  };
}

export function cloneBoard(board: Board): Board {
  return structuredClone(board);
}
