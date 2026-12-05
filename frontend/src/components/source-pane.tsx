"use client";

// The page behind the selected citation: beside the answer where there is room, and a
// sheet over it where there is not.

import { type RefObject, useEffect, useRef } from "react";

import { type Numbered, shortName } from "@/lib/citations";
import { plural } from "@/lib/format";
import type { DocumentInfo, Source } from "@/lib/types";

import { Passages } from "./answer-view";
import { PageView } from "./page-view";

const PANE =
  "box-border border-t border-rule bg-panel px-5 py-7 sm:px-8 lg:sticky lg:top-0 lg:h-screen lg:w-[28rem] lg:shrink-0 lg:overflow-y-auto lg:border-t-0 lg:border-l min-[90rem]:w-[32rem]";

export function ReadingPane({ sources }: { sources: Source[] }) {
  return (
    <section aria-label="Source" className={PANE}>
      <p className="eyebrow mt-0 mb-1.5">Reading {plural(sources.length, "passage")}</p>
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

type SourceProps = {
  citations: Numbered[];
  shown: Numbered;
  /** The library's record of the cited document, if it is still there. */
  document?: DocumentInfo;
  onPick: (key: string) => void;
  onHover: (key: string | null) => void;
};

/** Bring the marked words into view inside the box, without moving the whole window. */
function useRevealMark(box: RefObject<HTMLElement | null>, number: number) {
  useEffect(() => {
    const scroller = box.current;
    const mark = scroller?.querySelector(`[data-highlight="${number}"]`);
    if (!scroller || !mark || scroller.scrollHeight <= scroller.clientHeight) return;
    const offset = mark.getBoundingClientRect().top - scroller.getBoundingClientRect().top;
    if (offset < 0 || offset > scroller.clientHeight * 0.8) {
      scroller.scrollBy({ top: offset - scroller.clientHeight / 3 });
    }
  }, [box, number]);
}

function SourceTitle({ shown, document }: Pick<SourceProps, "shown" | "document">) {
  return (
    <>
      <p className="m-0 min-w-0 font-serif text-lg font-medium break-all">
        {shortName(shown.filename)}
      </p>
      <p className="m-0 ml-auto font-mono text-xs whitespace-nowrap text-muted">
        page {shown.page}
        {document && ` of ${document.page_count}`}
      </p>
    </>
  );
}

function SourceDetail({ citations, shown, onPick, onHover }: Omit<SourceProps, "document">) {
  const onThisPage = citations.filter(
    (c) => c.document_id === shown.document_id && c.page === shown.page,
  );
  const at = citations.findIndex((c) => c.key === shown.key);
  const step = (by: number) =>
    onPick(citations[(at + by + citations.length) % citations.length].key);

  return (
    <>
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
    </>
  );
}

export function SourcePane({ document, ...source }: SourceProps) {
  const pane = useRef<HTMLElement>(null);
  useRevealMark(pane, source.shown.number);

  return (
    <section ref={pane} aria-label="Source" data-source-pane className={PANE}>
      <div className="mb-4 flex items-baseline justify-between gap-3">
        <SourceTitle shown={source.shown} document={document} />
      </div>
      <SourceDetail {...source} />
    </section>
  );
}

/** A native modal dialog, so focus is held inside and Escape closes it. */
export function SourceSheet({
  document,
  onClose,
  ...source
}: SourceProps & { onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const body = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const sheet = dialog.current;
    sheet?.showModal();
    // Next.js keeps a left page mounted but hidden. Closing here means the reader
    // does not come back to a sheet from an earlier visit.
    return () => sheet?.close();
  }, []);
  // After showModal: a closed dialog has no size to scroll in.
  useRevealMark(body, source.shown.number);

  return (
    <dialog
      ref={dialog}
      aria-label="Source"
      // The close event is queued, so ignore one that a reopening has overtaken.
      onClose={() => !dialog.current?.open && onClose()}
      // A click on the dialog element itself is a click on the backdrop.
      onClick={(event) => event.target === dialog.current && dialog.current?.close()}
      className="fixed inset-x-0 top-auto bottom-0 m-0 max-h-[90dvh] w-full max-w-full flex-col rounded-t-lg border-0 border-t border-rule bg-panel p-0 text-ink backdrop:bg-black/40 open:flex open:animate-[rise_220ms_ease-out]"
    >
      <div className="flex items-center gap-3 border-b border-rule py-2 pr-3 pl-5">
        <SourceTitle shown={source.shown} document={document} />
        <button
          type="button"
          onClick={() => dialog.current?.close()}
          className="h-11 shrink-0 rounded-sm border border-rule px-3.5 text-[13px]"
        >
          Close
        </button>
      </div>
      <div ref={body} className="min-h-0 overflow-y-auto overscroll-contain px-5 pt-4 pb-6">
        <div className="mx-auto max-w-[32rem]">
          <SourceDetail {...source} />
        </div>
      </div>
    </dialog>
  );
}
