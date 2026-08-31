"use client";

import { FormEvent, KeyboardEvent, useState } from "react";
import { X } from "lucide-react";
import type { Card } from "@/lib/board";

type Props = {
  card: Card;
  pending: boolean;
  onClose: () => void;
  onSave: (title: string, details: string) => Promise<boolean>;
};

export function EditCardDialog({ card, pending, onClose, onSave }: Props) {
  const [title, setTitle] = useState(card.title);
  const [details, setDetails] = useState(card.details);
  const [validation, setValidation] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const nextTitle = title.trim();
    if (!nextTitle) {
      setValidation("Enter a task title.");
      return;
    }
    setValidation(null);
    if (await onSave(nextTitle, details.trim())) onClose();
  }

  function handleKeyDown(event: KeyboardEvent) {
    if (event.key === "Escape" && !pending) onClose();
  }

  return (
    <div
      className="dialog-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !pending) onClose();
      }}
    >
      <section
        className="edit-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="edit-card-title"
        onKeyDown={handleKeyDown}
      >
        <header>
          <div>
            <p className="eyebrow">Task details</p>
            <h2 id="edit-card-title">Edit task</h2>
          </div>
          <button className="icon-button" type="button" onClick={onClose} aria-label="Close edit task" disabled={pending}>
            <X size={18} />
          </button>
        </header>
        <form onSubmit={submit}>
          <label>
            Task title
            <input
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              autoFocus
              maxLength={80}
              disabled={pending}
            />
          </label>
          <label>
            Details
            <textarea
              value={details}
              onChange={(event) => setDetails(event.target.value)}
              maxLength={280}
              rows={5}
              disabled={pending}
            />
          </label>
          {validation ? <p className="field-error" role="alert">{validation}</p> : null}
          <div className="dialog-actions">
            <button className="cancel-button" type="button" onClick={onClose} disabled={pending}>Cancel</button>
            <button className="submit-button" type="submit" disabled={pending}>
              {pending ? "Saving\u2026" : "Save changes"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
