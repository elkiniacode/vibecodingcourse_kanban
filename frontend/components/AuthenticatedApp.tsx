"use client";

import { FormEvent, useEffect, useState } from "react";
import { LayoutDashboard, LogIn } from "lucide-react";
import { ApiError, AUTH_EXPIRED_EVENT, getSession, login, logout, Session } from "@/lib/api";
import { KanbanBoard } from "./KanbanBoard";

type AuthState =
  | { status: "checking" }
  | { status: "anonymous"; message?: string }
  | { status: "authenticated"; session: Session };

export function AuthenticatedApp() {
  const [auth, setAuth] = useState<AuthState>({ status: "checking" });
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    getSession(controller.signal)
      .then((session) => setAuth({ status: "authenticated", session }))
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        const message = error instanceof ApiError && error.status === 401
          ? undefined
          : "We could not check your session. Please sign in to continue.";
        setAuth({ status: "anonymous", message });
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    function handleExpiredSession() {
      setPassword("");
      setAuth({ status: "anonymous", message: "Your session expired. Please sign in again." });
    }
    window.addEventListener(AUTH_EXPIRED_EVENT, handleExpiredSession);
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, handleExpiredSession);
  }, []);

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!username || !password) {
      setAuth({ status: "anonymous", message: "Enter your username and password." });
      return;
    }

    setSubmitting(true);
    setAuth({ status: "anonymous" });
    try {
      const session = await login(username, password);
      setPassword("");
      setAuth({ status: "authenticated", session });
    } catch (error) {
      const message = error instanceof ApiError && error.status === 401
        ? "The username or password is incorrect."
        : "Sign in is unavailable right now. Please try again.";
      setAuth({ status: "anonymous", message });
    } finally {
      setSubmitting(false);
    }
  }

  async function handleLogout() {
    try {
      await logout();
      setUsername("");
      setPassword("");
      setAuth({ status: "anonymous" });
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 401)) {
        setAuth({ status: "authenticated", session: auth.status === "authenticated" ? auth.session : { username: "user" } });
      }
    }
  }

  if (auth.status === "checking") {
    return (
      <main className="session-loading" aria-live="polite">
        <span className="loading-mark"><LayoutDashboard size={24} /></span>
        <p>Checking your session…</p>
      </main>
    );
  }

  if (auth.status === "anonymous") {
    return (
      <main className="login-page">
        <section className="login-panel" aria-labelledby="login-title">
          <div className="login-brand" aria-label="Flowboard">
            <span className="brand-mark"><LayoutDashboard size={19} strokeWidth={2.4} /></span>
            <span>flowboard</span>
          </div>
          <p className="eyebrow">Welcome back</p>
          <h1 id="login-title">Sign in to your workspace</h1>
          <p className="login-intro">Keep your product roadmap moving from one focused place.</p>
          <form className="login-form" onSubmit={handleLogin} noValidate>
            <label>
              Username
              <input
                autoComplete="username"
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                disabled={submitting}
              />
            </label>
            <label>
              Password
              <input
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                disabled={submitting}
              />
            </label>
            {auth.message ? <p className="login-error" role="alert">{auth.message}</p> : null}
            <button className="login-button" type="submit" disabled={submitting}>
              <LogIn size={16} />
              {submitting ? "Signing in…" : "Sign in"}
            </button>
          </form>
        </section>
        <aside className="login-art" aria-hidden="true">
          <span className="login-art-line" />
          <p>Clarify the work.</p>
          <strong>Move ideas forward.</strong>
        </aside>
      </main>
    );
  }

  return <KanbanBoard username={auth.session.username} onLogout={handleLogout} />;
}
