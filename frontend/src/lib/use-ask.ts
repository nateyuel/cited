"use client";

// One question at a time: send it, follow the event stream, expose where it is.

import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, request } from "./client";
import { draftText } from "./draft";
import { readEvents } from "./sse";
import type { Answer, AskError, Refusal, Source } from "./types";

export type AskState =
  | { status: "idle" }
  | { status: "retrieving"; question: string }
  | { status: "writing"; question: string; sources: Source[]; draft: string }
  | {
      status: "answered";
      question: string;
      sources: Source[];
      answer: Answer;
      seconds: number;
      /** A recorded answer to a suggested question; `seconds` is how long it first took. */
      saved?: boolean;
    }
  | { status: "refused"; question: string; refusal: Refusal; seconds: number }
  | { status: "failed"; question: string; error: AskError };

const CONNECTION_LOST: AskError = {
  code: "connection_lost",
  message: "The connection dropped before the answer was complete. Ask again.",
};

/** A question that has reached its end, one way or another. */
export type Settled = Extract<AskState, { status: "answered" | "refused" | "failed" }>;

export function useAsk(onSettled?: (state: Settled) => void) {
  const [state, setState] = useState<AskState>({ status: "idle" });
  const current = useRef<AbortController | null>(null);

  useEffect(() => () => current.current?.abort(), []);

  const ask = useCallback(async (question: string, documentIds?: number[]) => {
    current.current?.abort();
    const controller = new AbortController();
    current.current = controller;
    // A newer question replaces this one; nothing from it may reach the screen after that.
    const show = (next: AskState) => {
      if (current.current !== controller || controller.signal.aborted) return;
      setState(next);
      if (next.status === "answered" || next.status === "refused" || next.status === "failed") {
        onSettled?.(next);
      }
    };
    const started = performance.now();
    const seconds = () => (performance.now() - started) / 1000;
    let sources: Source[] = [];
    let raw = "";
    let finished = false;
    let original: number | undefined;

    show({ status: "retrieving", question });
    try {
      const response = await request("/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, document_ids: documentIds ?? null }),
        signal: controller.signal,
      });
      if (!response.body) throw new ApiError(CONNECTION_LOST.message);
      for await (const event of readEvents(response.body)) {
        if (event.event === "saved") {
          original = event.data.seconds;
        } else if (event.event === "sources") {
          sources = event.data;
          show({ status: "writing", question, sources, draft: "" });
        } else if (event.event === "token") {
          raw += event.data.text;
          show({ status: "writing", question, sources, draft: draftText(raw) });
        } else if (event.event === "answer") {
          finished = true;
          show({
            status: "answered",
            question,
            sources,
            answer: event.data,
            seconds: original ?? seconds(),
            saved: original !== undefined,
          });
        } else if (event.event === "refusal") {
          finished = true;
          show({ status: "refused", question, refusal: event.data, seconds: seconds() });
        } else if (event.event === "error") {
          finished = true;
          show({ status: "failed", question, error: event.data });
        }
      }
      if (!finished) show({ status: "failed", question, error: CONNECTION_LOST });
    } catch (error) {
      if (controller.signal.aborted) return;
      const failure =
        error instanceof ApiError
          ? {
              code: error.status === 429 ? "limit_reached" : "request_failed",
              message: error.message,
            }
          : CONNECTION_LOST;
      show({ status: "failed", question, error: failure });
    }
  }, [onSettled]);

  const reset = useCallback(() => {
    current.current?.abort();
    current.current = null;
    setState({ status: "idle" });
  }, []);

  return { state, ask, reset };
}
