"use client";

import { FormEvent, KeyboardEvent, useEffect, useRef, useState } from "react";
import { Bot, RefreshCw, Send, Sparkles, X } from "lucide-react";
import {
  getChatHistory,
  sendChatMessage,
  type Board,
  type ChatMessage,
} from "@/lib/api";

const MAX_MESSAGE_LENGTH = 2000;

type DisplayMessage = ChatMessage & { appliedOperations?: string[] };

interface ChatSidebarProps {
  autoFocus?: boolean;
  disabled: boolean;
  onBoardChange: (board: Board) => void;
  onClose: () => void;
  onPendingChange: (pending: boolean) => void;
}

export function ChatSidebar({
  autoFocus = false,
  disabled,
  onBoardChange,
  onClose,
  onPendingChange,
}: ChatSidebarProps) {
  const [messages, setMessages] = useState<DisplayMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const sendingRef = useRef(false);
  const composerRef = useRef<HTMLTextAreaElement>(null);
  const endRef = useRef<HTMLDivElement>(null);

  async function loadHistory(signal?: AbortSignal) {
    setLoading(true);
    setLoadError(false);
    try {
      const history = await getChatHistory(signal);
      setMessages(history.messages);
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setLoadError(true);
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    getChatHistory(controller.signal)
      .then((history) => setMessages(history.messages))
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setLoadError(true);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (autoFocus) requestAnimationFrame(() => composerRef.current?.focus());
  }, [autoFocus]);

  useEffect(() => {
    function handleEscape(event: globalThis.KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    document.addEventListener("keydown", handleEscape);
    return () => document.removeEventListener("keydown", handleEscape);
  }, [onClose]);

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [messages, sending]);

  async function handleSubmit(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault();
    const message = draft.trim();
    if (!message || message.length > MAX_MESSAGE_LENGTH || disabled || sendingRef.current) return;

    sendingRef.current = true;
    setSending(true);
    setSendError(null);
    onPendingChange(true);
    try {
      const response = await sendChatMessage(message);
      const nextSequence = messages.length
        ? Math.max(...messages.map((item) => item.sequence)) + 1
        : 0;
      setMessages((current) => [
        ...current,
        { role: "user", content: message, sequence: nextSequence },
        {
          role: "assistant",
          content: response.message,
          sequence: nextSequence + 1,
          appliedOperations: response.appliedOperations,
        },
      ]);
      setDraft("");
      onBoardChange(response.board);
    } catch {
      setSendError("The AI could not complete that request. Your board was not changed. Try again.");
    } finally {
      sendingRef.current = false;
      setSending(false);
      onPendingChange(false);
      requestAnimationFrame(() => composerRef.current?.focus());
    }
  }

  function handleComposerKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void handleSubmit();
    }
  }

  const validationError = draft.length > MAX_MESSAGE_LENGTH
    ? `Keep your message under ${MAX_MESSAGE_LENGTH.toLocaleString()} characters.`
    : null;

  return (
    <aside className="chat-sidebar" aria-label="AI board assistant">
      <header className="chat-header">
        <div>
          <span className="chat-kicker"><Sparkles size={13} /> AI workspace</span>
          <h2>Board assistant</h2>
        </div>
        <button className="chat-close" type="button" onClick={onClose} aria-label="Close AI assistant">
          <X size={18} />
        </button>
      </header>

      <div className="chat-messages" aria-live="polite" aria-busy={loading || sending}>
        {loading ? <p className="chat-state">Loading conversation…</p> : null}
        {loadError ? (
          <div className="chat-state" role="alert">
            <p>Conversation history is unavailable.</p>
            <button type="button" onClick={() => void loadHistory()}>
              <RefreshCw size={13} /> Retry history
            </button>
          </div>
        ) : null}
        {!loading && !loadError && messages.length === 0 ? (
          <div className="chat-empty">
            <span><Bot size={20} /></span>
            <h3>Plan with your board</h3>
            <p>Ask me to create, edit, or move tasks. I can also answer questions without changing anything.</p>
          </div>
        ) : null}
        {messages.map((message) => (
          <article className={`chat-message chat-message-${message.role}`} key={message.sequence}>
            <span className="chat-role">{message.role === "user" ? "You" : "Flowboard AI"}</span>
            <p>{message.content}</p>
            {message.appliedOperations?.length ? (
              <div className="chat-changes" aria-label="Board changes">
                <strong>Board updated</strong>
                <ul>
                  {message.appliedOperations.map((operation) => <li key={operation}>{operation}</li>)}
                </ul>
              </div>
            ) : null}
          </article>
        ))}
        {sending ? (
          <div className="chat-thinking" role="status">
            <span /> <span /> <span />
            <span className="sr-only">AI is working…</span>
          </div>
        ) : null}
        <div ref={endRef} />
      </div>

      <form className="chat-composer" onSubmit={handleSubmit}>
        {sendError ? <p className="chat-error" role="alert">{sendError}</p> : null}
        {validationError ? <p className="chat-error" id="chat-validation">{validationError}</p> : null}
        <label htmlFor="chat-message">Message the board assistant</label>
        <div className="chat-input-row">
          <textarea
            id="chat-message"
            ref={composerRef}
            rows={3}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={handleComposerKeyDown}
            placeholder="Create a task, move work, or ask a question…"
            disabled={disabled || sending}
            aria-describedby={validationError ? "chat-validation chat-hint" : "chat-hint"}
            aria-invalid={Boolean(validationError)}
          />
          <button
            type="submit"
            aria-label="Send message"
            disabled={disabled || sending || !draft.trim() || Boolean(validationError)}
          >
            <Send size={17} />
          </button>
        </div>
        <p id="chat-hint">Enter to send. Shift+Enter for a new line.</p>
      </form>
    </aside>
  );
}
