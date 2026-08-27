import { afterEach, describe, expect, it, vi } from "vitest";
import { AUTH_EXPIRED_EVENT, logout } from "./api";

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
