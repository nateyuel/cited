"use client";

// Beside the answer: the page behind the selected citation.

import { useEffect, useRef } from "react";

import { type Numbered, shortName } from "@/lib/citations";
import type { DocumentInfo, Source } from "@/lib/types";

import { Passages } from "./answer-view";
import { PageView } from "./page-view";

const PANE =
  "box-border border-t border-rule bg-panel px-5 py-7 sm:px-8 lg:sticky lg:top-0 lg:h-screen lg:w-[28rem] lg:shrink-0 lg:overflow-y-auto lg:border-t-0 lg:border-l min-[90rem]:w-[32rem]";

export function ReadingPane({ sources }: { sources: Source[] }) {
  return (
    <section aria-label="Source" className={PANE}>
      <p className="eyebrow mt-0 mb-1.5">Reading {sources.length} passages</p>
      <p className="mt-0 mb-1 text-sm leading-relaxed text-muted">
        Retrieved before the model starts writing. Each sentence is checked against them.
      </p>
      <Passages passages={sources} />
    </section>
  );
}

export function QuietPane({ title, note }: { title: string; note: string }) {
  return (
    <section aria-label="Source" className={`${PANE} hidden lg:block`}>
      <div className="flex h-full min-h-80 flex-col items-center justify-center gap-2 text-center">
        <p className="m-0 font-serif text-lg">{title}</p>
        <p className="m-0 max-w-72 text-sm leading-relaxed text-muted">{note}</p>
      </div>
    </section>
  );
}

export function SourcePane({
  citations,
  shown,
  document,
  onPick,
  onHover,
}: {
  citations: Numbered[];
  shown: Numbered;
  /** The library's record of the cited document, if it is still there. */
  document?: DocumentInfo;
  onPick: (key: string) => void;
  onHover: (key: string | null) => void;
}) {
  const pane = useRef<HTMLElement>(null);
  const onThisPage = citations.filter(
    (c) => c.document_id === shown.document_id && c.page === shown.page,
  );
  const at = citations.findIndex((c) => c.key === shown.key);
  const step = (by: number) =>
    onPick(citations[(at + by + citations.length) % citations.length].key);

  // Bring the marked words into view inside the pane, without moving the whole window.
  useEffect(() => {
    const box = pane.current;
    const mark = box?.querySelector(`[data-highlight="${shown.number}"]`);
    if (!box || !mark || box.scrollHeight <= box.clientHeight) return;
    const offset = mark.getBoundingClientRect().top - box.getBoundingClientRect().top;
    if (offset < 0 || offset > box.clientHeight * 0.8) {
      box.scrollBy({ top: offset - box.clientHeight / 3 });
    }
  }, [shown.number]);

  return (
    <section ref={pane} aria-label="Source" data-source-pane className={PANE}>
      <div className="mb-4 flex items-baseline justify-between gap-3">
        <p className="m-0 font-serif text-lg font-medium break-all">{shortName(shown.filename)}</p>
        <p className="m-0 font-mono text-xs whitespace-nowrap text-muted">
          page {shown.page}
          {document && ` of ${document.page_count}`}
        </p>
      </div>
      <PageView
        key={`${shown.document_id}-${shown.page}`}
        documentId={shown.document_id}
        page={shown.page}
        label={`Page ${shown.page} of ${shown.filename}`}
        onPick={onPick}
        onHover={onHover}
        marks={onThisPage.flatMap((c) =>
          c.highlight
            ? [
                {
                  key: c.key,
                  number: c.number,
                  highlight: c.highlight,
                  tone: c.key === shown.key ? ("active" as const) : ("faint" as const),
                },
              ]
            : [],
        )}
      />
      <p className="mt-4 mb-2 flex items-center gap-2 font-mono text-xs text-muted">
        <span
          aria-hidden="true"
          className={`h-2.5 w-3.5 rounded-xs ${
            shown.highlight?.exact ? "bg-highlight" : "border border-dashed border-muted"
          }`}
        />
        {!shown.highlight
          ? "The words could not be marked on the page"
          : shown.highlight.exact
            ? "exact quote, found on the page"
            : "passage outline: the exact words could not be located"}
      </p>
      <blockquote className="m-0 font-serif text-[17px] leading-normal italic">
        “{shown.quote}”
      </blockquote>
      {citations.length > 1 && (
        <div className="mt-4 flex gap-2.5">
          <button
            type="button"
            onClick={() => step(-1)}
            className="h-11 rounded-sm border border-rule px-3.5 text-[13px]"
          >
            Previous citation
          </button>
          <button
            type="button"
            onClick={() => step(1)}
            className="h-11 rounded-sm border border-rule px-3.5 text-[13px]"
          >
            Next citation
          </button>
        </div>
      )}
    </section>
  );
}
