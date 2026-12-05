// The two ways a question can end without an answer. Neither is dressed up as one.

import type { AskError, Refusal } from "@/lib/types";

import { Passages } from "./answer-view";

const CLOSEST_SHOWN = 3;

export function RefusalView({ refusal }: { refusal: Refusal }) {
  const closest = [...refusal.closest].sort((a, b) => b.score - a.score).slice(0, CLOSEST_SHOWN);
  const why =
    refusal.reason === "low_relevance"
      ? "Nothing in the library is close enough to this question, so the model was not asked."
      : "The model read the closest passages and found no answer in them, so Cited did not write one.";

  return (
    <div>
      <p className="mt-2 mb-1.5 font-serif text-2xl leading-normal">
        The library does not answer this.
      </p>
      <p className="mt-0 mb-5 max-w-xl text-[15px] leading-relaxed text-muted">
        {why}
        {closest.length > 0 && " These came closest:"}
      </p>
      <Passages passages={closest} scores />
    </div>
  );
}

const HEADINGS: Record<string, string> = {
  rate_limited: "The model is at its usage limit.",
  unauthorized: "The model would not accept its key.",
  unavailable: "The model is not answering.",
  incomplete: "The answer was cut short.",
  not_configured: "No model is set up yet.",
  connection_lost: "The connection was lost.",
  limit_reached: "The demo has reached a limit.",
};

export function FailureView({ error, onRetry }: { error: AskError; onRetry: () => void }) {
  return (
    <div role="alert">
      <p className="mt-2 mb-1.5 font-serif text-2xl leading-normal">
        {HEADINGS[error.code] ?? "This question could not be answered."}
      </p>
      <p className="mt-0 mb-5 max-w-xl text-[15px] leading-relaxed text-muted">{error.message}</p>
      <button type="button" onClick={onRetry} className="h-11 rounded-sm border border-rule px-4 text-sm">
        Ask again
      </button>
    </div>
  );
}
