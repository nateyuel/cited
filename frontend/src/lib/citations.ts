// Turning a checked answer into what the page shows: numbered citations, the
// verification receipt and text for the clipboard.

import { plural } from "./format";
import type { Answer, Citation } from "./types";

export type Numbered = Citation & { key: string; number: number };

const keyOf = (citation: Citation) => `${citation.chunk_id}:${citation.quote}`;

/** Each distinct quote gets one number, in the order the answer first uses it. */
export function numberCitations(answer: Answer): {
  citations: Numbered[];
  byStatement: Numbered[][];
} {
  const seen = new Map<string, Numbered>();
  const byStatement = answer.statements.map((statement) =>
    statement.citations.map((citation) => {
      const key = keyOf(citation);
      let numbered = seen.get(key);
      if (!numbered) {
        numbered = { ...citation, key, number: seen.size + 1 };
        seen.set(key, numbered);
      }
      return numbered;
    }),
  );
  return { citations: [...seen.values()], byStatement };
}

/** "nist-ai-rmf-1.0.pdf" reads as "nist-ai-rmf-1.0". */
export function shortName(filename: string): string {
  return filename.replace(/\.pdf$/i, "");
}

/** The documents and pages an answer rests on, for example "report p.3, p.7". */
function pagesCited(citations: Citation[]): string[] {
  const pages = new Map<string, Set<number>>();
  for (const { filename, page } of citations) {
    pages.set(filename, (pages.get(filename) ?? new Set()).add(page));
  }
  return [...pages].map(
    ([filename, numbers]) =>
      `${shortName(filename)} ${[...numbers]
        .sort((a, b) => a - b)
        .map((n) => `p.${n}`)
        .join(", ")}`,
  );
}

export function receipt(answer: Answer, seconds: number, saved = false): string {
  const total = answer.statements.length;
  const verified = answer.statements.filter((s) => s.supported).length;
  const rejected = answer.rejected_citations;
  return [
    plural(total, "sentence"),
    `${verified} verified`,
    `${plural(rejected, "citation")} rejected`,
    ...pagesCited(answer.statements.flatMap((s) => s.citations)),
    saved
      ? `saved answer, first written in ${seconds.toFixed(1)} s`
      : `answered in ${seconds.toFixed(1)} s`,
  ].join(" · ");
}

/** The answer with page references, ready to paste into a report. */
export function copyText(question: string, answer: Answer): string {
  const sentences = answer.statements.map((statement) => {
    const references = [
      ...new Set(statement.citations.map((c) => `${shortName(c.filename)}, p.${c.page}`)),
    ];
    // An unchecked sentence must not pass as a cited one once it leaves the app.
    const note = references.length ? references.join("; ") : "not verified";
    const body = statement.text.replace(/[.!?]+$/, "");
    const end = statement.text.slice(body.length) || ".";
    return `${body} (${note})${end}`;
  });
  return `${question}\n\n${sentences.join(" ")}`;
}

/** Sentences of a reply that is still arriving. */
export function draftSentences(draft: string): string[] {
  return draft.split(/(?<=[.!?])\s+/).filter(Boolean);
}
