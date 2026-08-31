export const AUTH_EXPIRED_EVENT = "flowboard:auth-expired";

export interface Session {
  username: string;
}

export interface Card {
  id: string;
  title: string;
  details: string;
  position: number;
  updatedAt: string;
}

export interface BoardColumn {
  id: string;
  title: string;
  position: number;
  cards: Card[];
}

export interface Board {
  id: string;
  title: string;
  columns: BoardColumn[];
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  sequence: number;
}

export interface ChatHistory {
  messages: ChatMessage[];
}

export interface ChatResponse {
  message: string;
  appliedOperations: string[];
  board: Board;
  provider: string;
  model: string;
}

interface ApiErrorBody {
  detail?: string;
}

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(
  path: string,
  init?: RequestInit,
  notifyOnUnauthorized = true,
): Promise<T> {
  const response = await fetch(path, {
    ...init,
    credentials: "same-origin",
    headers: init?.body ? { "Content-Type": "application/json", ...init.headers } : init?.headers,
  });

  if (!response.ok) {
    if (response.status === 401 && notifyOnUnauthorized && typeof window !== "undefined") {
      window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
    }
    const body = (await response.json().catch(() => ({}))) as ApiErrorBody;
    throw new ApiError(response.status, body.detail ?? "The request could not be completed.");
  }

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export function getSession(signal?: AbortSignal): Promise<Session> {
  return request<Session>("/api/auth/session", { signal }, false);
}

export function login(username: string, password: string): Promise<Session> {
  return request<Session>(
    "/api/auth/login",
    { method: "POST", body: JSON.stringify({ username, password }) },
    false,
  );
}

export function logout(): Promise<void> {
  return request<void>("/api/auth/logout", { method: "POST" });
}

export function getBoard(signal?: AbortSignal): Promise<Board> {
  return request<Board>("/api/board", { signal });
}

export function renameColumn(columnId: string, title: string): Promise<Board> {
  return request<Board>(`/api/columns/${columnId}`, {
    method: "PATCH",
    body: JSON.stringify({ title }),
  });
}

export function createCard(columnId: string, title: string, details: string): Promise<Board> {
  return request<Board>(`/api/columns/${columnId}/cards`, {
    method: "POST",
    body: JSON.stringify({ title, details }),
  });
}

export function editCard(cardId: string, title: string, details: string): Promise<Board> {
  return request<Board>(`/api/cards/${cardId}`, {
    method: "PATCH",
    body: JSON.stringify({ title, details }),
  });
}

export function deleteCard(cardId: string): Promise<Board> {
  return request<Board>(`/api/cards/${cardId}`, { method: "DELETE" });
}

export function moveCard(cardId: string, columnId: string, position: number): Promise<Board> {
  return request<Board>(`/api/cards/${cardId}/move`, {
    method: "POST",
    body: JSON.stringify({ columnId, position }),
  });
}

export function getChatHistory(signal?: AbortSignal): Promise<ChatHistory> {
  return request<ChatHistory>("/api/chat/history", { signal });
}

export function sendChatMessage(message: string): Promise<ChatResponse> {
  return request<ChatResponse>("/api/chat", {
    method: "POST",
    body: JSON.stringify({ message }),
  });
}
