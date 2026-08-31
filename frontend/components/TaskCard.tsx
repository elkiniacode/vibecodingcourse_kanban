"use client";

import { MouseEvent } from "react";
import { useSortable } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { GripVertical, Pencil, Trash2 } from "lucide-react";
import type { Card } from "@/lib/board";

type Props = {
  card: Card;
  disabled?: boolean;
  onDelete?: () => void;
  onEdit?: (trigger: HTMLButtonElement) => void;
  overlay?: boolean;
};

export function TaskCard({ card, disabled = false, onDelete, onEdit, overlay = false }: Props) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({
    id: card.id,
    disabled,
  });
  const style = { transform: CSS.Transform.toString(transform), transition };

  function stopDrag(event: MouseEvent<HTMLButtonElement>) {
    event.stopPropagation();
  }

  return (
    <article
      ref={setNodeRef}
      style={style}
      className={`task-card ${isDragging ? "is-dragging" : ""} ${overlay ? "drag-overlay" : ""}`}
      aria-label={card.title}
      {...attributes}
      {...listeners}
    >
      <div className="card-topline">
        <span className="task-index">TASK</span>
        <GripVertical className="grip" size={16} aria-hidden="true" />
      </div>
      <h2>{card.title}</h2>
      {card.details ? <p>{card.details}</p> : null}
      {card.updatedAt ? <time dateTime={card.updatedAt}>Updated {card.updatedAt.slice(0, 10)}</time> : null}
      {onEdit || onDelete ? (
        <div className="card-actions">
          {onEdit ? (
            <button
              className="edit-button"
              type="button"
              aria-label={`Edit ${card.title}`}
              onPointerDown={(event) => event.stopPropagation()}
              onClick={(event) => {
                stopDrag(event);
                onEdit(event.currentTarget);
              }}
              disabled={disabled}
            >
              <Pencil size={14} /> Edit
            </button>
          ) : null}
          {onDelete ? (
            <button
              className="delete-button"
              type="button"
              aria-label={`Delete ${card.title}`}
              onPointerDown={(event) => event.stopPropagation()}
              onClick={(event) => {
                stopDrag(event);
                onDelete();
              }}
              disabled={disabled}
            >
              <Trash2 size={14} /> Delete
            </button>
          ) : null}
        </div>
      ) : null}
    </article>
  );
}
