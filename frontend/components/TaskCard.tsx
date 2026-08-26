"use client";

import { useSortable } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { GripVertical, Trash2 } from "lucide-react";
import type { Card } from "@/lib/board";

type Props = {
  card: Card;
  onDelete?: () => void;
  overlay?: boolean;
};

export function TaskCard({ card, onDelete, overlay = false }: Props) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({ id: card.id });
  const style = { transform: CSS.Transform.toString(transform), transition };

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
      {onDelete ? (
        <button
          className="delete-button"
          type="button"
          aria-label={`Delete ${card.title}`}
          onPointerDown={(event) => event.stopPropagation()}
          onClick={onDelete}
        >
          <Trash2 size={15} /> Delete
        </button>
      ) : null}
    </article>
  );
}
