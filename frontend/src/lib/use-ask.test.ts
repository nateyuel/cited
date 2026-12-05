import { act, renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { sse, streamOf } from "@/test/stream";

import { useAsk } from "./use-ask";

const SOURCE = {
  ref: 1,
  chunk_id: 1,
  document_id: 1,
  filename: "doc.pdf",
  page: 3,
  text: "Risk is a composite measure.",
  score: 2.5,
};
const ANSWER = { statements: [], rejected_citations: 0 };

function respondWith(...events: string[]) {
  const fetch = vi.fn(async () => new Response(streamOf(...events)));
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

async function askOnce() {
  const hook = renderHook(() => useAsk());
  await act(() => hook.result.current.ask("What is risk?"));
  return hook.result.current.state;
}

describe("useAsk", () => {
  it("ends on the checked answer with the passages that were sent", async () => {
    const fetch = respondWith(
      sse("sources", [SOURCE]),
      sse("token", { text: "Risk" }),
      sse("answer", ANSWER),
      sse("done", {}),
    );

    const state = await askOnce();

    expect(state).toMatchObject({ status: "answered", sources: [SOURCE], answer: ANSWER });
    expect(fetch).toHaveBeenCalledWith(
      "http://localhost:8000/ask",
      expect.objectContaining({
        body: JSON.stringify({ question: "What is risk?", document_ids: null }),
      }),
    );
  });

  it("reports a refusal", async () => {
    respondWith(sse("refusal", { reason: "low_relevance", closest: [SOURCE] }), sse("done", {}));

    expect(await askOnce()).toMatchObject({ status: "refused" });
  });

  it("reports the server's error", async () => {
    respondWith(sse("error", { code: "rate_limited", message: "Limit." }), sse("done", {}));

    expect(await askOnce()).toMatchObject({
      status: "failed",
      error: { code: "rate_limited", message: "Limit." },
    });
  });

  it("treats a stream that stops without a result as a lost connection", async () => {
    respondWith(sse("sources", [SOURCE]), sse("token", { text: "Risk" }));

    expect(await askOnce()).toMatchObject({
      status: "failed",
      error: { code: "connection_lost" },
    });
  });

  it("explains an unreachable server", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new TypeError("refused"))));

    const state = await askOnce();

    expect(state).toMatchObject({ status: "failed" });
    expect(state.status === "failed" && state.error.message).toMatch(/Cannot reach/);
  });

  it("shows only the newest question when an older one is still running", async () => {
    let release: (response: Response) => void = () => {};
    const slow = new Promise<Response>((resolve) => (release = resolve));
    const fetch = vi
      .fn()
      .mockImplementationOnce(() => slow)
      .mockImplementationOnce(
        async () => new Response(streamOf(sse("answer", ANSWER), sse("done", {}))),
      );
    vi.stubGlobal("fetch", fetch);
    const hook = renderHook(() => useAsk());

    let first: Promise<void> = Promise.resolve();
    act(() => {
      first = hook.result.current.ask("old");
    });
    await act(() => hook.result.current.ask("new"));
    await act(async () => {
      release(new Response(streamOf(sse("error", { code: "x", message: "stale" }))));
      await first;
    });

    expect(hook.result.current.state).toMatchObject({ status: "answered", question: "new" });
  });
});
