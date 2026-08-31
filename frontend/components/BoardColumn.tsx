"use client";

import { FormEvent, useState } from "react";
import { useDroppable } from "@dnd-kit/core";
import { Check, Plus, X } from "lucide-react";
import type { Card, Column } from "@/lib/board";
import { TaskCard } from "./TaskCard";

type Props = {
  column: Column;
  columnIndex: number;
  disabled: boolean;
  onRename: (title: string) => Promise<boolean>;
  onCreate: (title: string, details: string) => Promise<boolean>;
  onDelete: (cardId: string) => void;
  onEdit: (card: Card, trigger: HTMLButtonElement) => void;
};

export function BoardColumn({
  column,
  columnIndex,
  disabled,
  onRename,
  onCreate,
  onDelete,
  onEdit,
}: Props) {
  const [renaming, setRenaming] = useState(false);
  const [columnTitle, setColumnTitle] = useState(column.title);
  const [adding, setAdding] = useState(false);
  const [title, setTitle] = useState("");
  const [details, setDetails] = useState("");
  const [validation, setValidation] = useState<string | null>(null);
  const { setNodeRef, isOver } = useDroppable({ id: column.id, disabled });

  async function saveColumnName(event: FormEvent) {
    event.preventDefault();
    const nextTitle = columnTitle.trim();
    if (!nextTitle) {
      setValidation("Enter a column name.");
      return;
    }
    setValidation(null);
    if (await onRename(nextTitle)) setRenaming(false);
  }

  async function addCard(event: FormEvent) {
    event.preventDefault();
    const nextTitle = title.trim();
    if (!nextTitle) {
      setValidation("Enter a task title.");
      return;
    }
    setValidation(null);
    if (!(await onCreate(nextTitle, details.trim()))) return;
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
              disabled={disabled}
            />
            <button className="icon-button confirm" type="submit" aria-label="Save column name" disabled={disabled}>
              <Check size={16} />
            </button>
          </form>
        ) : (
          <button
            className="column-title"
            type="button"
            onClick={() => {
              setColumnTitle(column.title);
              setValidation(null);
              setRenaming(true);
            }}
            title="Rename column"
            disabled={disabled}
          >
            {column.title}
          </button>
        )}
        <div className="column-tools">
          <span className="count" aria-label={`${column.cards.length} cards`}>{column.cards.length}</span>
        </div>
      </header>

      {validation && renaming ? <p className="field-error" role="alert">{validation}</p> : null}
      <div className="card-list">
        {column.cards.length ? column.cards.map((card) => (
          <TaskCard
            key={card.id}
            card={card}
            disabled={disabled}
            onDelete={() => onDelete(card.id)}
            onEdit={(trigger) => onEdit(card, trigger)}
          />
        )) : <p className="empty-column">No tasks yet.</p>}
      </div>

      {adding ? (
        <form className="add-card-form" onSubmit={addCard}>
          <label>
            <span>Task title</span>
            <input
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              autoFocus
              maxLength={80}
              placeholder="What needs doing?"
              disabled={disabled}
            />
          </label>
          <label>
            <span>Details</span>
            <textarea
              value={details}
              onChange={(event) => setDetails(event.target.value)}
              maxLength={280}
              placeholder={"Add a little context\u2026"}
              rows={3}
              disabled={disabled}
            />
          </label>
          {validation ? <p className="field-error" role="alert">{validation}</p> : null}
          <div className="form-actions">
            <button className="cancel-button" type="button" onClick={() => setAdding(false)} disabled={disabled}>
              <X size={16} /> Cancel
            </button>
            <button className="submit-button" type="submit" disabled={disabled}>
              {disabled ? "Saving\u2026" : "Add task"}
            </button>
          </div>
        </form>
      ) : (
        <button
          className="add-card-button"
          type="button"
          onClick={() => {
            setValidation(null);
            setAdding(true);
          }}
          disabled={disabled}
        >
          <Plus size={17} /> Add task
        </button>
      )}
    </article>
  );
}
