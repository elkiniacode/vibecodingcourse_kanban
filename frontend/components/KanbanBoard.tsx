"use client";

import { useEffect, useMemo, useRef, useState } from "react";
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
import { AlertCircle, LayoutDashboard, LogOut, MessageSquare, RefreshCw } from "lucide-react";
import {
  ApiError,
  createCard,
  deleteCard,
  editCard,
  getBoard,
  moveCard,
  renameColumn,
} from "@/lib/api";
import { boardReducer, findColumnId, type BoardState, type Card } from "@/lib/board";
import { BoardColumn } from "./BoardColumn";
import { ChatSidebar } from "./ChatSidebar";
import { EditCardDialog } from "./EditCardDialog";
import { TaskCard } from "./TaskCard";

interface KanbanBoardProps {
  username?: string;
  onLogout?: () => void;
}

function mutationMessage(action: string, error: unknown): string {
  if (error instanceof ApiError && error.status === 409) {
    return `The board changed before we could ${action}. The latest board has been restored.`;
  }
  return `We could not ${action}. Your confirmed board has been preserved.`;
}

export function KanbanBoard({ username, onLogout }: KanbanBoardProps = {}) {
  const [board, setBoard] = useState<BoardState | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [mutationError, setMutationError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [activeCardId, setActiveCardId] = useState<string | null>(null);
  const [editingCard, setEditingCard] = useState<Card | null>(null);
  const [chatOpen, setChatOpen] = useState(() => (
    typeof window === "undefined" || !window.matchMedia?.("(max-width: 780px)").matches
  ));
  const [chatAutoFocus, setChatAutoFocus] = useState(false);
  const pendingRef = useRef(false);
  const editTrigger = useRef<HTMLButtonElement | null>(null);
  const chatTrigger = useRef<HTMLButtonElement | null>(null);
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 7 } }));

  async function load(signal?: AbortSignal) {
    setLoading(true);
    setLoadError(null);
    try {
      setBoard(await getBoard(signal));
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setLoadError("We could not load your board. Check the server and try again.");
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    getBoard(controller.signal)
      .then((loadedBoard) => {
        setBoard(loadedBoard);
        setLoading(false);
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setLoadError("We could not load your board. Check the server and try again.");
        setLoading(false);
      });
    return () => controller.abort();
  }, []);

  const activeCard = useMemo(
    () => board?.columns.flatMap((column) => column.cards).find((card) => card.id === activeCardId),
    [activeCardId, board],
  );

  async function persist(action: string, request: () => Promise<BoardState>): Promise<boolean> {
    if (pendingRef.current) return false;
    pendingRef.current = true;
    setPending(true);
    setMutationError(null);
    try {
      setBoard(await request());
      return true;
    } catch (error) {
      setMutationError(mutationMessage(action, error));
      return false;
    } finally {
      pendingRef.current = false;
      setPending(false);
    }
  }

  function closeEditor() {
    setEditingCard(null);
    requestAnimationFrame(() => editTrigger.current?.focus());
  }

  function closeChat() {
    setChatOpen(false);
    setChatAutoFocus(false);
    requestAnimationFrame(() => chatTrigger.current?.focus());
  }

  function toggleChat() {
    if (chatOpen) {
      closeChat();
      return;
    }
    setChatAutoFocus(true);
    setChatOpen(true);
  }

  function handleDragStart(event: DragStartEvent) {
    if (!pending) setActiveCardId(String(event.active.id));
  }

  async function handleDragEnd(event: DragEndEvent) {
    setActiveCardId(null);
    if (!event.over || !board || pendingRef.current) return;

    const cardId = String(event.active.id);
    const overId = String(event.over.id);
    const fromColumnId = findColumnId(board.columns, cardId);
    const toColumnId = findColumnId(board.columns, overId);
    if (!fromColumnId || !toColumnId) return;

    const targetColumn = board.columns.find((column) => column.id === toColumnId);
    if (!targetColumn) return;
    const targetIndex = targetColumn.cards.findIndex((card) => card.id === overId);
    const position = targetIndex >= 0
      ? targetIndex
      : fromColumnId === toColumnId
        ? Math.max(targetColumn.cards.length - 1, 0)
        : targetColumn.cards.length;
    const previous = board;
    const optimistic = boardReducer(board, {
      type: "move-card",
      cardId,
      fromColumnId,
      toColumnId,
      toIndex: position,
    });
    setBoard(optimistic);
    pendingRef.current = true;
    setPending(true);
    setMutationError(null);
    try {
      setBoard(await moveCard(cardId, toColumnId, position));
    } catch (error) {
      setBoard(previous);
      setMutationError(mutationMessage("move that task", error));
      try {
        setBoard(await getBoard());
      } catch {
        // The confirmed pre-drag state is already restored.
      }
    } finally {
      pendingRef.current = false;
      setPending(false);
    }
  }

  const topbar = (
    <header className="topbar">
      <a className="brand" href="#board" aria-label="Flowboard home">
        <span className="brand-mark"><LayoutDashboard size={18} strokeWidth={2.4} /></span>
        <span>flowboard</span>
      </a>
      {username && onLogout ? (
        <div className="topbar-actions" aria-label="Current user">
          <span className="signed-in-user">Signed in as {username}</span>
          <span className="avatar">{username.slice(0, 2).toUpperCase()}</span>
          {!loading && board ? (
            <button
              ref={chatTrigger}
              className="chat-toggle"
              type="button"
              onClick={toggleChat}
              aria-expanded={chatOpen}
              aria-controls="board-assistant"
            >
              <MessageSquare size={15} />
              {chatOpen ? "Hide AI" : "Ask AI"}
            </button>
          ) : null}
          <button className="logout-button" type="button" onClick={onLogout} disabled={pending}>
            <LogOut size={15} />
            Sign out
          </button>
        </div>
      ) : null}
    </header>
  );

  if (loading) {
    return (
      <main className="app-shell">
        {topbar}
        <section className="board-state" aria-live="polite">
          <span className="loading-mark"><LayoutDashboard size={24} /></span>
          <p>{"Loading your board\u2026"}</p>
        </section>
      </main>
    );
  }

  if (loadError || !board) {
    return (
      <main className="app-shell">
        {topbar}
        <section className="board-state" role="alert">
          <AlertCircle size={28} />
          <p>{loadError ?? "The board is unavailable."}</p>
          <button className="retry-button" type="button" onClick={() => void load()}>
            <RefreshCw size={15} /> Retry
          </button>
        </section>
      </main>
    );
  }

  return (
    <main className="app-shell" aria-busy={pending}>
      {topbar}
      <div className={`workspace${chatOpen ? " chat-is-open" : ""}`}>
        <div className="board-pane">
          <section className="board-heading" id="board">
            <div>
              <p className="eyebrow">Product team &middot; Q3</p>
              <h1>{board.title}</h1>
              <p className="subtitle">Shape the work that moves the product forward.</p>
            </div>
            <div className="board-meta">
              <span className="status-dot" />
              <span>{board.columns.reduce((sum, column) => sum + column.cards.length, 0)} active tasks</span>
            </div>
          </section>

          {mutationError ? (
            <div className="board-error" role="alert">
              <AlertCircle size={17} />
              <span>{mutationError}</span>
              <button type="button" onClick={() => setMutationError(null)}>Dismiss</button>
            </div>
          ) : null}

          <DndContext
            sensors={sensors}
            collisionDetection={closestCorners}
            onDragStart={handleDragStart}
            onDragEnd={handleDragEnd}
            onDragCancel={() => setActiveCardId(null)}
          >
            <section className="board" aria-label={`${board.title} Kanban board`}>
              {board.columns.map((column, index) => (
                <SortableContext key={column.id} items={column.cards.map((card) => card.id)} strategy={verticalListSortingStrategy}>
                  <BoardColumn
                    column={column}
                    columnIndex={index}
                    disabled={pending}
                    onRename={(title) => persist("rename that column", () => renameColumn(column.id, title))}
                    onCreate={(title, details) => persist("create that task", () => createCard(column.id, title, details))}
                    onDelete={(cardId) => void persist("delete that task", () => deleteCard(cardId))}
                    onEdit={(card, trigger) => {
                      editTrigger.current = trigger;
                      setEditingCard(card);
                    }}
                  />
                </SortableContext>
              ))}
            </section>
            <DragOverlay>{activeCard ? <TaskCard card={activeCard} overlay /> : null}</DragOverlay>
          </DndContext>
        </div>

        {chatOpen ? (
          <div id="board-assistant" className="chat-region">
            <button className="chat-backdrop" type="button" onClick={closeChat} aria-label="Dismiss AI assistant" />
            <ChatSidebar
              autoFocus={chatAutoFocus}
              disabled={pending}
              onBoardChange={setBoard}
              onClose={closeChat}
              onPendingChange={setPending}
            />
          </div>
        ) : null}
      </div>

      {editingCard ? (
        <EditCardDialog
          card={editingCard}
          pending={pending}
          onClose={closeEditor}
          onSave={(title, details) => persist("save that task", () => editCard(editingCard.id, title, details))}
        />
      ) : null}
    </main>
  );
}
