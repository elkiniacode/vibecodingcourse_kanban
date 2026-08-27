"use client";

import { useMemo, useReducer, useState } from "react";
import {
  DndContext,
  DragEndEvent,
  DragOverlay,
  DragStartEvent,
  PointerSensor,
  useSensor,
  useSensors,
  closestCorners,
} from "@dnd-kit/core";
import { SortableContext, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { LayoutDashboard, LogOut } from "lucide-react";
import { boardReducer, findColumnId, initialBoard } from "@/lib/board";
import { BoardColumn } from "./BoardColumn";
import { TaskCard } from "./TaskCard";

interface KanbanBoardProps {
  username?: string;
  onLogout?: () => void;
}

export function KanbanBoard({ username, onLogout }: KanbanBoardProps = {}) {
  const [board, dispatch] = useReducer(boardReducer, initialBoard);
  const [activeCardId, setActiveCardId] = useState<string | null>(null);
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 7 } }));

  const activeCard = useMemo(
    () => board.columns.flatMap((column) => column.cards).find((card) => card.id === activeCardId),
    [activeCardId, board.columns],
  );

  function handleDragStart(event: DragStartEvent) {
    setActiveCardId(String(event.active.id));
  }

  function handleDragEnd(event: DragEndEvent) {
    setActiveCardId(null);
    if (!event.over) return;

    const cardId = String(event.active.id);
    const overId = String(event.over.id);
    const fromColumnId = findColumnId(board.columns, cardId);
    const toColumnId = findColumnId(board.columns, overId);
    if (!fromColumnId || !toColumnId) return;

    const targetColumn = board.columns.find((column) => column.id === toColumnId);
    const targetIndex = targetColumn?.cards.findIndex((card) => card.id === overId);
    dispatch({
      type: "move-card",
      cardId,
      fromColumnId,
      toColumnId,
      toIndex: targetIndex === undefined || targetIndex < 0 ? undefined : targetIndex,
    });
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <a className="brand" href="#board" aria-label="Flowboard home">
          <span className="brand-mark"><LayoutDashboard size={18} strokeWidth={2.4} /></span>
          <span>flowboard</span>
        </a>
        {username && onLogout ? (
          <div className="topbar-actions" aria-label="Current user">
            <span className="signed-in-user">Signed in as {username}</span>
            <span className="avatar">{username.slice(0, 2).toUpperCase()}</span>
            <button className="logout-button" type="button" onClick={onLogout}>
              <LogOut size={15} />
              Sign out
            </button>
          </div>
        ) : null}
      </header>

      <section className="board-heading" id="board">
        <div>
          <p className="eyebrow">Product team · Q3</p>
          <h1>Product roadmap</h1>
          <p className="subtitle">Shape the work that moves the product forward.</p>
        </div>
        <div className="board-meta">
          <span className="status-dot" />
          <span>{board.columns.reduce((sum, column) => sum + column.cards.length, 0)} active tasks</span>
        </div>
      </section>

      <DndContext
        sensors={sensors}
        collisionDetection={closestCorners}
        onDragStart={handleDragStart}
        onDragEnd={handleDragEnd}
        onDragCancel={() => setActiveCardId(null)}
      >
        <section className="board" aria-label="Product roadmap Kanban board">
          {board.columns.map((column, index) => (
            <SortableContext key={column.id} items={column.cards.map((card) => card.id)} strategy={verticalListSortingStrategy}>
              <BoardColumn column={column} columnIndex={index} dispatch={dispatch} />
            </SortableContext>
          ))}
        </section>
        <DragOverlay>{activeCard ? <TaskCard card={activeCard} overlay /> : null}</DragOverlay>
      </DndContext>
    </main>
  );
}
