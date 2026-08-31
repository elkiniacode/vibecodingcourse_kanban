import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AUTH_EXPIRED_EVENT } from "@/lib/api";
import { makeBoard } from "@/test/boardFixture";
import { AuthenticatedApp } from "./AuthenticatedApp";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => vi.unstubAllGlobals());

describe("AuthenticatedApp", () => {
  it("shows a loading state while checking the session and does not render the board", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => undefined)));

    render(<AuthenticatedApp />);

    expect(screen.getByText("Checking your session…")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Product roadmap" })).not.toBeInTheDocument();
  });

  it("validates login fields and shows generic invalid-credential feedback", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse({ detail: "Authentication is required." }, 401))
      .mockResolvedValueOnce(jsonResponse({ detail: "The username or password is incorrect." }, 401));
    vi.stubGlobal("fetch", fetchMock);
    render(<AuthenticatedApp />);
    await screen.findByRole("heading", { name: "Sign in to your workspace" });

    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Enter your username and password.");

    await user.type(screen.getByLabelText("Username"), "user");
    await user.type(screen.getByLabelText("Password"), "wrong");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The username or password is incorrect.");
  });

  it("reveals the board after a valid login", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(jsonResponse({ detail: "Authentication is required." }, 401))
      .mockResolvedValueOnce(jsonResponse({ username: "user" }))
      .mockResolvedValueOnce(jsonResponse(makeBoard()))
      .mockResolvedValueOnce(jsonResponse({ messages: [] })));
    render(<AuthenticatedApp />);
    await screen.findByRole("heading", { name: "Sign in to your workspace" });

    await user.type(screen.getByLabelText("Username"), "user");
    await user.type(screen.getByLabelText("Password"), "password");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("heading", { name: "Product roadmap" })).toBeInTheDocument();
    expect(screen.getByText("Signed in as user")).toBeInTheDocument();
  });

  it("restores an existing session and signs out", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(jsonResponse({ username: "user" }))
      .mockResolvedValueOnce(jsonResponse(makeBoard()))
      .mockResolvedValueOnce(jsonResponse({ messages: [] }))
      .mockResolvedValueOnce(new Response(null, { status: 204 })));
    render(<AuthenticatedApp />);

    await screen.findByRole("heading", { name: "Product roadmap" });
    await user.click(screen.getByRole("button", { name: "Sign out" }));

    expect(await screen.findByRole("heading", { name: "Sign in to your workspace" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Product roadmap" })).not.toBeInTheDocument();
  });

  it("returns to login when an API request reports an expired session", async () => {
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(jsonResponse({ username: "user" }))
      .mockResolvedValueOnce(jsonResponse(makeBoard()))
      .mockResolvedValueOnce(jsonResponse({ messages: [] })));
    render(<AuthenticatedApp />);
    await screen.findByRole("heading", { name: "Product roadmap" });

    fireEvent(window, new Event(AUTH_EXPIRED_EVENT));

    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Your session expired."));
    expect(screen.queryByRole("heading", { name: "Product roadmap" })).not.toBeInTheDocument();
  });
});
