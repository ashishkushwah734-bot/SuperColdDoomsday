import { afterEach, describe, expect, it, vi } from "vitest";

import {
  fetchWithColdStartRetry,
  subscribeColdStartNotice,
  warmUpAuditServer,
} from "@/lib/apiClient";

describe("Cold-start warm-up and calm retry handling", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.useRealTimers();
  });

  it("fires non-blocking health warm-up ping on landing", async () => {
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(new Response(JSON.stringify({ status: "alive" }), { status: 200 }));

    warmUpAuditServer();

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0] ?? [];
    expect(String(url)).toMatch(/\/health\/live$/);
    expect(init?.cache).toBe("no-store");
  });

  it("shows calm cold-start status after slow delay, retries 503, and clears notice", async () => {
    const seenNotices: (string | null)[] = [];
    const unsubscribe = subscribeColdStartNotice((msg) => seenNotices.push(msg));

    let calls = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => {
      calls += 1;
      if (calls === 1) {
        return new Response("warming", { status: 503 });
      }
      return new Response(JSON.stringify({ ok: true }), { status: 200 });
    });

    const resp = await fetchWithColdStartRetry(
      "/api/v1/auth/guest",
      { method: "POST" },
      { slowThresholdMs: 20, maxRetries: 2, retryDelayMs: 5 }
    );

    unsubscribe();
    expect(resp.status).toBe(200);
    expect(calls).toBe(2);
    expect(seenNotices[0]).toBe(
      "Starting secure audit server, this takes a few seconds on first visit..."
    );
    expect(seenNotices[seenNotices.length - 1]).toBeNull();
  });
});
