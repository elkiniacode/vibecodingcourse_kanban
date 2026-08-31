import { afterEach, describe, expect, it, vi } from "vitest";
import { makeBoard } from "@/test/boardFixture";
import {
  AUTH_EXPIRED_EVENT,
  createCard,
  deleteCard,
  editCard,
  getBoard,
  getChatHistory,
  logout,
  moveCard,
  renameColumn,
  sendChatMessage,
} from "./api";

afterEach(() => vi.unstubAllGlobals());

describe("auth API", () => {
  it("announces an expired session when an authenticated request returns 401", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "Authentication is required." }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    const listener = vi.fn();
    window.addEventListener(AUTH_EXPIRED_EVENT, listener, { once: true });

    await expect(logout()).rejects.toMatchObject({ status: 401 });

    expect(listener).toHaveBeenCalledOnce();
  });
});

describe("board API", () => {
  it("uses relative same-origin routes and typed JSON bodies for every operation", async () => {
    const current = makeBoard();
    const columnId = current.columns[0].id;
    const cardId = current.columns[0].cards[0].id;
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(
      new Response(JSON.stringify(current), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    ));
    vi.stubGlobal("fetch", fetchMock);

    await getBoard();
    await renameColumn(columnId, "Ideas");
    await createCard(columnId, "New", "Details");
    await editCard(cardId, "Edited", "Changed");
    await deleteCard(cardId);
    await moveCard(cardId, current.columns[1].id, 2);

    expect(fetchMock.mock.calls.map(([path]) => path)).toEqual([
      "/api/board",
      `/api/columns/${columnId}`,
      `/api/columns/${columnId}/cards`,
      `/api/cards/${cardId}`,
      `/api/cards/${cardId}`,
      `/api/cards/${cardId}/move`,
    ]);
    expect(fetchMock.mock.calls.map(([, init]) => init?.method)).toEqual([
      undefined,
      "PATCH",
      "POST",
      "PATCH",
      "DELETE",
      "POST",
    ]);
    expect(fetchMock.mock.calls[5][1]?.body).toBe(JSON.stringify({
      columnId: current.columns[1].id,
      position: 2,
    }));
    for (const [, init] of fetchMock.mock.calls) {
      expect(init?.credentials).toBe("same-origin");
    }
  });
});

describe("chat API", () => {
  it("loads history and sends chat through relative same-origin routes", async () => {
    const current = makeBoard();
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ messages: [] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }))
      .mockResolvedValueOnce(new Response(JSON.stringify({
        message: "Done.",
        appliedOperations: [],
        board: current,
        provider: "openai",
        model: "gpt-4o-mini",
      }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }));
    vi.stubGlobal("fetch", fetchMock);

    await getChatHistory();
    await sendChatMessage("What is next?");

    expect(fetchMock.mock.calls.map(([path]) => path)).toEqual([
      "/api/chat/history",
      "/api/chat",
    ]);
    expect(fetchMock.mock.calls[1][1]).toMatchObject({
      method: "POST",
      credentials: "same-origin",
      body: JSON.stringify({ message: "What is next?" }),
    });
  });
});
