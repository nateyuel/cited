"use client";

import { useState } from "react";

import { KeyHints } from "./key-hints";

export function AskForm({
  busy,
  disabled,
  onAsk,
  onStop,
}: {
  busy: boolean;
  disabled?: boolean;
  onAsk: (question: string) => void;
  onStop: () => void;
}) {
  const [question, setQuestion] = useState("");

  return (
    <form
      className="mt-12"
      onSubmit={(event) => {
        event.preventDefault();
        const asked = question.trim();
        if (!asked || disabled) return;
        setQuestion("");
        onAsk(asked);
      }}
    >
      <label htmlFor="ask" className="eyebrow block">
        Ask the library
      </label>
      <div className="mt-1.5 flex items-end gap-3.5">
        <input
          id="ask"
          type="text"
          value={question}
          maxLength={1000}
          disabled={disabled}
          autoComplete="off"
          onKeyDown={(event) => {
            // Hand the keyboard back to the shortcuts.
            if (event.key === "Escape") event.currentTarget.blur();
          }}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder={disabled ? "Add a document first" : "Ask about these documents"}
          className="min-w-0 flex-1 border-0 border-b-[1.5px] border-ink bg-transparent py-2.5 font-serif text-[22px] text-ink placeholder:text-muted disabled:opacity-60"
        />
        {busy && (
          <button type="button" onClick={onStop} className="h-11 rounded-sm border border-rule px-4 text-sm">
            Stop
          </button>
        )}
        <button
          type="submit"
          disabled={disabled || !question.trim()}
          className="h-11 rounded-sm bg-ink px-5 text-sm font-medium text-paper disabled:opacity-50"
        >
          Ask
        </button>
      </div>
      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
        <p className="m-0 font-mono text-[11px] text-muted">Every sentence has to quote its page</p>
        <KeyHints />
      </div>
    </form>
  );
}
