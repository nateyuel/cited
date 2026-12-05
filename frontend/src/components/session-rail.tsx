"use client";

import { shortName } from "@/lib/citations";
import { plural } from "@/lib/format";
import type { Entry } from "@/lib/session";
import type { DocumentInfo } from "@/lib/types";

export function HistoryList({
  history,
  currentId,
  onSelect,
}: {
  history: Entry[];
  currentId: string | null;
  onSelect: (id: string) => void;
}) {
  return (
    <ul className="m-0 list-none p-0">
      {history.map((entry) => {
        const current = entry.id === currentId;
        return (
          <li key={entry.id}>
            <button
              type="button"
              aria-current={current ? "true" : undefined}
              onClick={() => onSelect(entry.id)}
              className={`flex min-h-11 w-full items-baseline gap-2.5 py-2 text-left text-sm leading-snug ${
                current ? "text-ink" : "text-muted hover:text-ink"
              }`}
            >
              <span
                aria-hidden="true"
                className={`size-1.5 shrink-0 -translate-y-px rounded-full ${
                  current ? "bg-highlight" : "bg-transparent"
                }`}
              />
              <span className="break-words">{entry.state.question}</span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

export function SessionRail({
  history,
  currentId,
  onSelect,
  documents,
}: {
  history: Entry[];
  currentId: string | null;
  onSelect: (id: string) => void;
  documents: DocumentInfo[];
}) {
  return (
    <aside
      aria-label="This session"
      className="box-border hidden w-60 shrink-0 flex-col gap-10 self-stretch border-r border-rule py-8 pr-5 pl-8 xl:flex"
    >
      <div>
        <p className="eyebrow mt-0 mb-3.5">This session</p>
        {history.length === 0 ? (
          <p className="m-0 text-sm text-muted">No questions yet.</p>
        ) : (
          <HistoryList history={history} currentId={currentId} onSelect={onSelect} />
        )}
      </div>
      <div>
        <p className="eyebrow mt-0 mb-3">Library</p>
        <ul className="m-0 flex list-none flex-col gap-2.5 p-0 text-[13px] leading-normal">
          {documents.map((document) => (
            <li key={document.id}>
              <span className="break-all">{shortName(document.filename)}</span>
              <span className="block font-mono text-[11px] text-muted">
                {plural(document.page_count, "page")} · {plural(document.chunk_count, "passage")}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </aside>
  );
}
