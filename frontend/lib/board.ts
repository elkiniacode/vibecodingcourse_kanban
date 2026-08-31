export type Card = {
  id: string;
  title: string;
  details: string;
  position?: number;
  updatedAt?: string;
};

export type Column = {
  id: string;
  title: string;
  position?: number;
  cards: Card[];
};

export type BoardState = {
  id?: string;
  title: string;
  columns: Column[];
};

export type BoardAction =
  | { type: "rename-column"; columnId: string; title: string }
  | { type: "add-card"; columnId: string; card: Card }
  | { type: "delete-card"; columnId: string; cardId: string }
  | { type: "move-card"; cardId: string; fromColumnId: string; toColumnId: string; toIndex?: number };

export const initialBoard: BoardState = {
  id: "fixture-board",
  title: "Product roadmap",
  columns: [
    {
      id: "backlog",
      title: "Backlog",
      cards: [
        { id: "card-1", title: "Customer interview synthesis", details: "Pull recurring themes from the last six discovery calls." },
        { id: "card-2", title: "Mobile navigation audit", details: "Review tap targets and information hierarchy on small screens." },
        { id: "card-3", title: "Pricing page refresh", details: "Outline a clearer comparison of plans and included features." },
      ],
    },
    {
      id: "planned",
      title: "Planned",
      cards: [
        { id: "card-4", title: "Onboarding checklist", details: "Design the first-run checklist for new workspaces." },
        { id: "card-5", title: "Notification preferences", details: "Define the minimal controls for email and in-app updates." },
      ],
    },
    {
      id: "progress",
      title: "In progress",
      cards: [
        { id: "card-6", title: "Analytics dashboard", details: "Build the first pass of activation and retention metrics." },
        { id: "card-7", title: "Empty states", details: "Create friendly guidance for all core product surfaces." },
      ],
    },
    {
      id: "review",
      title: "In review",
      cards: [
        { id: "card-8", title: "Workspace invitations", details: "QA invite links, validation, and confirmation messages." },
      ],
    },
    {
      id: "complete",
      title: "Complete",
      cards: [
        { id: "card-9", title: "Design token cleanup", details: "Consolidated type, spacing, and color primitives." },
        { id: "card-10", title: "Quarterly roadmap", details: "Aligned the release sequence with product and support." },
      ],
    },
  ],
};

export function boardReducer(state: BoardState, action: BoardAction): BoardState {
  switch (action.type) {
    case "rename-column": {
      const title = action.title.trim();
      if (!title) return state;
      return {
        ...state,
        columns: state.columns.map((column) =>
          column.id === action.columnId ? { ...column, title } : column,
        ),
      };
    }
    case "add-card":
      return {
        ...state,
        columns: state.columns.map((column) =>
          column.id === action.columnId
            ? { ...column, cards: [...column.cards, action.card] }
            : column,
        ),
      };
    case "delete-card":
      return {
        ...state,
        columns: state.columns.map((column) =>
          column.id === action.columnId
            ? { ...column, cards: column.cards.filter((card) => card.id !== action.cardId) }
            : column,
        ),
      };
    case "move-card": {
      const source = state.columns.find((column) => column.id === action.fromColumnId);
      const card = source?.cards.find((item) => item.id === action.cardId);
      if (!card) return state;

      const withoutCard = state.columns.map((column) => ({
        ...column,
        cards: column.cards.filter((item) => item.id !== action.cardId),
      }));
      return {
        ...state,
        columns: withoutCard.map((column) => {
          if (column.id !== action.toColumnId) return column;
          const cards = [...column.cards];
          const targetIndex = Math.min(action.toIndex ?? cards.length, cards.length);
          cards.splice(targetIndex, 0, card);
          return { ...column, cards };
        }),
      };
    }
  }
}
export function findColumnId(columns: Column[], itemId: string): string | undefined {
  if (columns.some((column) => column.id === itemId)) return itemId;
  return columns.find((column) => column.cards.some((card) => card.id === itemId))?.id;
}
