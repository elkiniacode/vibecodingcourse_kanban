export const AUTH_EXPIRED_EVENT = "flowboard:auth-expired";

export interface Session {
  username: string;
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
