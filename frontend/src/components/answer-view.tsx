"use client";

// The answer set as a column of text with its citations in the margin.

import { useState } from "react";

import { copyText, draftSentences, type Numbered, receipt, shortName } from "@/lib/citations";
import type { Answer, Source } from "@/lib/types";

export type Pick = { statement: number; key: string };

const ROW = "grid grid-cols-1 gap-x-6 gap-y-2 py-1.5 @md:grid-cols-[minmax(0,1fr)_8.5rem]";
const SENTENCE = "m-0 font-serif text-[21px] leading-[1.6]";
const TEXT_LINK = "min-h-11 text-[13px] text-muted underline underline-offset-3 hover:text-ink";

export function DraftView({ draft }: { draft: string }) {
  const sentences = draftSentences(draft);
  return (
    <div aria-busy="true">
      {sentences.map((sentence, index) => (
        <div key={index} className={ROW}>
          <p className={`${SENTENCE} text-draft`}>
            {sentence}
            {index === sentences.length - 1 && (
              <span
                aria-hidden="true"
                className="ml-0.5 inline-block h-[1.1em] w-0.5 translate-y-[0.18em] animate-[caret_1s_steps(1)_infinite] bg-current"
              />
            )}
          </p>
        </div>
      ))}
      <p
        role="status"
        className={`font-mono text-xs leading-relaxed text-muted ${
          sentences.length > 0 ? "mt-5 border-t border-rule pt-3.5" : ""
        }`}
      >
        Writing… citations are checked when the answer is complete
      </p>
    </div>
  );
}

export function AnswerView({
  question,
  answer,
  byStatement,
  seconds,
  saved,
  sources,
  active,
  hoverKey,
  onSelect,
  onHover,
}: {
  question: string;
  answer: Answer;
  byStatement: Numbered[][];
  seconds: number;
  saved?: boolean;
  sources: Source[];
  active: Pick | null;
  /** The quote under the pointer, on either side, so its sentences can light up. */
  hoverKey?: string;
  onSelect: (pick: Pick) => void;
  onHover: (pick: Pick | null) => void;
}) {
  const [copied, setCopied] = useState<"yes" | "failed">();
  const [showSources, setShowSources] = useState(false);
  const unsupported = answer.statements.some((s) => !s.supported);
  const nothingVerified = answer.statements.every((s) => !s.supported);

  async function copy() {
    try {
      await navigator.clipboard.writeText(copyText(question, answer));
      setCopied("yes");
    } catch {
      setCopied("failed");
    }
  }

  return (
    <div>
      {nothingVerified && (
        <p role="alert" className="mt-0 mb-4 text-sm leading-relaxed text-warn">
          None of these sentences could be checked against the passages. Treat the whole answer as
          unverified.
        </p>
      )}
      {answer.statements.map((statement, index) => {
        const citations = byStatement[index];
        const first = citations[0];
        const selected = active?.statement === index;
        const hovered = citations.some((c) => c.key === hoverKey);
        return (
          <div
            key={index}
            className={ROW}
            onMouseEnter={() => first && onHover({ statement: index, key: first.key })}
            onMouseLeave={() => onHover(null)}
          >
            <p
              className={`${SENTENCE} ${
                statement.supported
                  ? "animate-[settle_600ms_ease-out_backwards]"
                  : "text-draft underline decoration-warn decoration-dotted decoration-[1.5px] underline-offset-[6px]"
              }`}
              style={{ animationDelay: `${index * 90}ms` }}
            >
              <span className={hovered ? "marked" : undefined}>{statement.text}</span>
            </p>
            <div className="flex flex-row flex-wrap gap-1.5 @md:flex-col @md:items-stretch @md:pt-1.5">
              {citations.map((citation) => {
                const on = selected && active?.key === citation.key;
                return (
                  <button
                    key={citation.key}
                    type="button"
                    data-note={`${index}-${citation.number}`}
                    aria-pressed={on}
                    // Starts with the words on the button, so voice control can name it.
                    aria-label={`[${citation.number}] p.${citation.page} ${shortName(citation.filename)}, open the quoted page`}
                    onClick={() => onSelect({ statement: index, key: citation.key })}
                    onFocus={() => onHover({ statement: index, key: citation.key })}
                    onBlur={() => onHover(null)}
                    className={`min-h-8 rounded-[3px] border px-2 py-1 text-left font-mono text-xs leading-snug ${
                      on
                        ? "border-highlight bg-highlight text-[#1c1b18]"
                        : "border-rule text-muted hover:border-muted"
                    }`}
                  >
                    [{citation.number}] p.{citation.page}{" "}
                    <span className="block max-w-32 truncate text-[10px]">
                      {shortName(citation.filename)}
                    </span>
                  </button>
                );
              })}
              {!statement.supported && (
                <span className="font-mono text-xs leading-normal text-warn">no verified quote</span>
              )}
            </div>
          </div>
        );
      })}

      <p
        className={`mt-5 mb-0 border-t border-rule pt-3.5 font-mono text-xs leading-relaxed ${
          unsupported || answer.rejected_citations ? "text-warn" : "text-muted"
        }`}
      >
        {receipt(answer, seconds, saved)}
      </p>
      <div className="mt-1 flex flex-wrap gap-x-5">
        <button type="button" onClick={copy} className={TEXT_LINK}>
          Copy with page references
        </button>
        <button
          type="button"
          aria-expanded={showSources}
          onClick={() => setShowSources((open) => !open)}
          className={TEXT_LINK}
        >
          {showSources ? "Hide" : "Show"} the passages sent to the model
        </button>
        <span role="status" className="self-center font-mono text-xs text-muted">
          {copied === "yes" && "Copied"}
          {copied === "failed" && "The browser would not allow copying"}
        </span>
      </div>
      {showSources && <Passages passages={sources} />}
    </div>
  );
}

export function Passages({ passages, scores }: { passages: Source[]; scores?: boolean }) {
  return (
    <ul className="mt-3 flex list-none flex-col gap-3 p-0">
      {passages.map((passage) => (
        <li key={passage.ref} className="rounded border border-rule bg-card px-4 py-3">
          <div className="mb-1.5 flex justify-between gap-3 font-mono text-xs text-muted">
            <span className="break-all">
              {shortName(passage.filename)} · p.{passage.page}
            </span>
            {scores && <span className="shrink-0">relevance {passage.score.toFixed(2)}</span>}
          </div>
          <div className="line-clamp-4 font-serif text-[15px] leading-normal">{passage.text}</div>
        </li>
      ))}
    </ul>
  );
}
