"use client";

import Link from "next/link";
import { useMemo, useState } from "react";

import { numberCitations } from "@/lib/citations";
import { useLibrary } from "@/lib/library";
import { useSession } from "@/lib/session";
import { useShortcuts } from "@/lib/shortcuts";
import { NARROW, useMediaQuery } from "@/lib/use-media";
import type { DocumentInfo } from "@/lib/types";

import { AnswerView, DraftView, type Pick } from "./answer-view";
import { AskForm } from "./ask-form";
import { EvidenceThread } from "./evidence-thread";
import { FailureView, RefusalView } from "./outcomes";
import { HistoryList, SessionRail } from "./session-rail";
import { QuietPane, ReadingPane, SourcePane, SourceSheet } from "./source-pane";

// Offered only when the demo documents are loaded, because they are written for them.
const DEMO = [
  { needs: "nist-ai-rmf", text: "Does the framework say how much risk an organization should accept?" },
  { needs: "nist-ai-rmf", text: "What are the four functions of the AI RMF Core?" },
  {
    needs: "nist-csf",
    text: "Which cloud provider does the Cybersecurity Framework recommend?",
    note: "The documents cannot answer this one",
  },
];

export function ReadingRoom() {
  const { state: library } = useLibrary();
  const { view, viewId, history, busy, ask, select, stop } = useSession();
  const documents: DocumentInfo[] = library.status === "ready" ? library.documents : [];
  const empty = library.status === "ready" && documents.length === 0;

  const answer = view.status === "answered" ? view.answer : null;
  const numbered = useMemo(() => (answer ? numberCitations(answer) : null), [answer]);
  const [chosen, setChosen] = useState<{ answer: unknown; pick: Pick } | null>(null);
  const [hover, setHover] = useState<Pick | null>(null);

  // Until the reader chooses, the first citation of the answer is selected.
  const firstStatement = numbered?.byStatement.findIndex((c) => c.length > 0) ?? -1;
  const active: Pick | null =
    chosen && chosen.answer === answer
      ? chosen.pick
      : numbered && firstStatement >= 0
        ? { statement: firstStatement, key: numbered.byStatement[firstStatement][0].key }
        : null;
  const shown = numbered?.citations.find((c) => c.key === active?.key);

  const choose = (pick: Pick) => setChosen({ answer, pick });
  const pickFor = (key: string): Pick => ({
    // The selected sentence keeps the selection if it quotes this too.
    statement: numbered!.byStatement[active?.statement ?? 0]?.some((c) => c.key === key)
      ? active!.statement
      : numbered!.byStatement.findIndex((c) => c.some((x) => x.key === key)),
    key,
  });

  // The thread follows the pointer, as long as its words are on the page being shown.
  const hovered = numbered?.citations.find((c) => c.key === hover?.key);
  const onShownPage =
    hovered && shown && hovered.document_id === shown.document_id && hovered.page === shown.page;
  const thread = onShownPage ? hover : active;
  const threadNumber = numbered?.citations.find((c) => c.key === thread?.key)?.number;

  // On a narrow screen the page is a sheet, opened by picking a citation.
  const narrow = useMediaQuery(NARROW);
  const [sheetFor, setSheetFor] = useState<unknown>(null);
  // Once the page sits beside the answer the sheet is gone, and it stays gone.
  if (!narrow && sheetFor !== null) setSheetFor(null);

  /** Select a citation and put the keyboard on its margin note, where Enter opens it. */
  function moveTo(statement: number, citation: number) {
    const target = numbered!.byStatement[statement][citation];
    choose({ statement, key: target.key });
    window.document
      .querySelector<HTMLElement>(`[data-note="${statement}-${target.number}"]`)
      ?.focus();
  }
  /** Where the keyboard is: the focused margin note, or else the selection. */
  function position() {
    const note = window.document.activeElement?.getAttribute("data-note");
    if (!numbered || !active) return null;
    if (!note) return { ...active, onNote: false };
    const [statement, number] = note.split("-").map(Number);
    const key = numbered.byStatement[statement].find((c) => c.number === number)!.key;
    return { statement, key, onNote: true };
  }
  // j and k pass over sentences that have nothing to cite.
  function moveSentence(by: 1 | -1) {
    const from = position();
    if (!from) return;
    const cited = numbered!.byStatement.flatMap((c, index) => (c.length > 0 ? [index] : []));
    const at = cited.indexOf(from.statement);
    // The first press only shows where the reader already is.
    const next = from.onNote ? Math.min(Math.max(at + by, 0), cited.length - 1) : at;
    const quoted = numbered!.byStatement[cited[next]].findIndex((c) => c.key === from.key);
    moveTo(cited[next], cited[next] === from.statement ? quoted : 0);
  }
  function moveQuote(by: 1 | -1) {
    const from = position();
    if (!from) return;
    const quotes = numbered!.byStatement[from.statement];
    const at = quotes.findIndex((c) => c.key === from.key);
    moveTo(from.statement, (at + by + quotes.length) % quotes.length);
  }
  useShortcuts({
    "/": () => window.document.getElementById("ask")?.focus(),
    j: () => moveSentence(1),
    k: () => moveSentence(-1),
    "[": () => moveQuote(-1),
    "]": () => moveQuote(1),
  });

  const source = numbered &&
    shown && {
      citations: numbered.citations,
      shown,
      document: documents.find((d) => d.id === shown.document_id),
      onPick: (key: string) => choose(pickFor(key)),
      onHover: (key: string | null) => setHover(key ? pickFor(key) : null),
    };

  return (
    <div className="flex flex-1 flex-col lg:flex-row lg:items-start">
      <SessionRail history={history} currentId={viewId} onSelect={select} documents={documents} />

      <main className="@container box-border min-w-0 flex-1 px-5 py-10 sm:px-10">
        <div className="mx-auto max-w-[45rem]">
          {history.length > 0 && (
            <details className="mb-8 xl:hidden">
              <summary className="eyebrow cursor-pointer py-2">This session</summary>
              <HistoryList history={history} currentId={viewId} onSelect={select} />
            </details>
          )}

          {view.status === "idle" ? (
            <>
              <h1 className="m-0 font-serif text-4xl leading-tight font-medium tracking-tight sm:text-5xl">
                Answers that show <span className="marked">where they came from</span>
              </h1>
              <p className="mt-5 max-w-xl font-serif text-xl leading-relaxed text-muted">
                Ask about your documents. Each sentence quotes the page it rests on, the quote is
                checked by the server, and when the documents do not hold the answer, Cited says so.
              </p>
              {empty && (
                <Link
                  href="/library"
                  className="mt-6 inline-flex h-11 items-center rounded-sm bg-ink px-5 text-sm font-medium text-paper"
                >
                  Add your first document
                </Link>
              )}
              {library.status === "failed" && (
                <p role="alert" className="mt-6 font-serif text-lg">
                  {library.message}
                </p>
              )}
              <Suggestions documents={documents} onAsk={ask} />
            </>
          ) : (
            <>
              <p className="eyebrow m-0">Question</p>
              <h1 className="mt-2.5 mb-0 font-serif text-[34px] leading-tight font-medium tracking-tight break-words">
                {view.question}
              </h1>
              <div aria-hidden="true" className="mt-7 mb-5 h-px bg-rule" />
            </>
          )}

          {view.status === "retrieving" && (
            <p role="status" className="font-mono text-xs text-muted">
              Searching the library
            </p>
          )}
          {view.status === "writing" && <DraftView draft={view.draft} />}
          {view.status === "answered" && numbered && (
            <AnswerView
              key={viewId}
              question={view.question}
              answer={view.answer}
              byStatement={numbered.byStatement}
              seconds={view.seconds}
              saved={view.saved}
              sources={view.sources}
              active={active}
              hoverKey={hover?.key}
              onSelect={(pick) => {
                choose(pick);
                setSheetFor(view.answer);
              }}
              onHover={setHover}
            />
          )}
          {view.status === "refused" && <RefusalView refusal={view.refusal} />}
          {view.status === "failed" && (
            <FailureView error={view.error} onRetry={() => ask(view.question)} />
          )}
          {/* Announced once when finished, not word by word while it streams. */}
          <p aria-live="polite" className="sr-only">
            {view.status === "answered" && "The answer is ready."}
            {view.status === "refused" && "No answer was found in the library."}
          </p>

          <AskForm busy={busy} disabled={empty} onAsk={ask} onStop={stop} />
        </div>
      </main>

      {view.status === "writing" ? (
        <ReadingPane sources={view.sources} />
      ) : source ? (
        !narrow ? (
          <SourcePane {...source} />
        ) : (
          sheetFor === answer && <SourceSheet {...source} onClose={() => setSheetFor(null)} />
        )
      ) : view.status === "refused" || view.status === "answered" ? (
        <QuietPane
          title="Nothing to highlight"
          note={
            view.status === "refused"
              ? "No sentence was written, so no page is cited."
              : "No sentence was verified, so no page is cited."
          }
        />
      ) : (
        <QuietPane
          title="The page appears here"
          note="Every cited sentence opens the page it quotes, with the words marked."
        />
      )}

      {thread && threadNumber && (
        <EvidenceThread
          from={`[data-note="${thread.statement}-${threadNumber}"]`}
          to={`[data-badge="${threadNumber}"]`}
        />
      )}
    </div>
  );
}

function Suggestions({
  documents,
  onAsk,
}: {
  documents: DocumentInfo[];
  onAsk: (question: string) => void;
}) {
  const available = DEMO.filter((q) => documents.some((d) => d.filename.startsWith(q.needs)));
  if (available.length === 0) return null;
  return (
    <section aria-labelledby="try" className="mt-10 border-t border-rule pt-5">
      <h2 id="try" className="eyebrow m-0">
        Try one
      </h2>
      <ul className="m-0 list-none p-0">
        {available.map((question) => (
          <li key={question.text} className="border-b border-rule">
            <button
              type="button"
              onClick={() => onAsk(question.text)}
              className="w-full py-3 text-left font-serif text-lg hover:bg-card"
            >
              {question.text}
              {question.note && (
                <span className="block font-mono text-[11px] text-muted">{question.note}</span>
              )}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
