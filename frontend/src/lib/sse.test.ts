import { describe, expect, it } from "vitest";

import { sse, streamOf } from "@/test/stream";

import { readEvents } from "./sse";

async function collect(body: ReadableStream<Uint8Array>) {
  const events = [];
  for await (const event of readEvents(body)) events.push(event);
  return events;
}

const STREAM = sse("token", { text: "Risk café" }) + sse("done", {});

describe("readEvents", () => {
  it("reads events whole", async () => {
    expect(await collect(streamOf(STREAM))).toEqual([
      { event: "token", data: { text: "Risk café" } },
      { event: "done", data: {} },
    ]);
  });

  it("gives the same events however the bytes are split", async () => {
    const bytes = new TextEncoder().encode(STREAM);
    const expected = await collect(streamOf(STREAM));
    // Every split point, including the middle of the two bytes of "é".
    for (let cut = 1; cut < bytes.length; cut++) {
      expect(await collect(streamOf(bytes.slice(0, cut), bytes.slice(cut)))).toEqual(expected);
    }
  });

  it("accepts CRLF line endings", async () => {
    expect(await collect(streamOf(STREAM.replaceAll("\n", "\r\n")))).toHaveLength(2);
  });

  it("drops a final event that was cut off", async () => {
    expect(await collect(streamOf(sse("done", {}), 'event: token\ndata: {"te'))).toHaveLength(1);
  });
});
