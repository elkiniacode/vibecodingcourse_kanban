"use client";

import { Dispatch, FormEvent, useState } from "react";
import { useDroppable } from "@dnd-kit/core";
import { Check, Plus, X } from "lucide-react";
import type { BoardAction, Column } from "@/lib/board";
import { TaskCard } from "./TaskCard";

type Props = {
  column: Column;
  columnIndex: number;
  dispatch: Dispatch<BoardAction>;
};

export function BoardColumn({ column, columnIndex, dispatch }: Props) {
  const [renaming, setRenaming] = useState(false);
  const [columnTitle, setColumnTitle] = useState(column.title);
  const [adding, setAdding] = useState(false);
  const [title, setTitle] = useState("");
  const [details, setDetails] = useState("");
  const { setNodeRef, isOver } = useDroppable({ id: column.id });

  function saveColumnName(event: FormEvent) {
    event.preventDefault();
    if (!columnTitle.trim()) return;
    dispatch({ type: "rename-column", columnId: column.id, title: columnTitle });
    setRenaming(false);
  }

  function addCard(event: FormEvent) {
    event.preventDefault();
    if (!title.trim()) return;
    dispatch({
      type: "add-card",
      columnId: column.id,
      card: { id: crypto.randomUUID(), title: title.trim(), details: details.trim() },
    });
    setTitle("");
    setDetails("");
    setAdding(false);
  }

  return (
    <article ref={setNodeRef} className={`column ${isOver ? "column-over" : ""}`}>
      <div className="column-accent" data-accent={columnIndex} />
      <header className="column-header">
        {renaming ? (
          <form className="rename-form" onSubmit={saveColumnName}>
            <input
              aria-label={`Rename ${column.title} column`}
              value={columnTitle}
              onChange={(event) => setColumnTitle(event.target.value)}
              autoFocus
              maxLength={28}
            />
            <button className="icon-button confirm" type="submit" aria-label="Save column name"><Check size={16} /></button>
          </form>
        ) : (
          <button className="column-title" type="button" onClick={() => setRenaming(true)} title="Rename column">
            {column.title}
          </button>
        )}
        <div className="column-tools">
          <span className="count" aria-label={`${column.cards.length} cards`}>{column.cards.length}</span>
        </div>
      </header>

      <div className="card-list">
        {column.cards.map((card) => (
          <TaskCard
            key={card.id}
            card={card}
            onDelete={() => dispatch({ type: "delete-card", columnId: column.id, cardId: card.id })}
          />
        ))}
      </div>

      {adding ? (
        <form className="add-card-form" onSubmit={addCard}>
          <label>
            <span>Task title</span>
            <input value={title} onChange={(event) => setTitle(event.target.value)} autoFocus maxLength={80} placeholder="What needs doing?" />
          </label>
          <label>
            <span>Details</span>
            <textarea value={details} onChange={(event) => setDetails(event.target.value)} maxLength={280} placeholder="Add a little context…" rows={3} />
          </label>
          <div className="form-actions">
            <button className="cancel-button" type="button" onClick={() => setAdding(false)}><X size={16} /> Cancel</button>
            <button className="submit-button" type="submit">Add task</button>
          </div>
        </form>
      ) : (
        <button className="add-card-button" type="button" onClick={() => setAdding(true)}>
          <Plus size={17} /> Add task
        </button>
      )}
    </article>
  );
}
