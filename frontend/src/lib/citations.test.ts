import { describe, expect, it } from "vitest";

import { copyText, draftSentences, numberCitations, receipt } from "./citations";
import type { Answer, Citation } from "./types";

function citation(chunk: number, page: number, quote: string): Citation {
  return {
    ref: chunk,
    chunk_id: chunk,
    document_id: 1,
    filename: "report.pdf",
    page,
    quote,
    highlight: null,
  };
}

const FIRST = citation(1, 7, "the first quoted words here");
const SECOND = citation(2, 3, "the second quoted words here");

const ANSWER: Answer = {
  statements: [
    { text: "One.", supported: true, citations: [FIRST] },
    { text: "Two.", supported: true, citations: [SECOND, FIRST] },
    { text: "Three.", supported: false, citations: [] },
  ],
  rejected_citations: 1,
};

describe("numberCitations", () => {
  it("numbers each distinct quote once, in order of first use", () => {
    const { citations, byStatement } = numberCitations(ANSWER);

    expect(citations.map((c) => [c.number, c.page])).toEqual([
      [1, 7],
      [2, 3],
    ]);
    expect(byStatement.map((s) => s.map((c) => c.number))).toEqual([[1], [2, 1], []]);
  });
});

describe("receipt", () => {
  it("states what was verified, what was rejected and where it came from", () => {
    expect(receipt(ANSWER, 3.14)).toBe(
      "3 sentences · 2 verified · 1 citation rejected · report p.3, p.7 · answered in 3.1 s",
    );
  });
});

describe("copyText", () => {
  it("adds page references and marks unchecked sentences", () => {
    expect(copyText("Q?", ANSWER)).toBe(
      "Q?\n\nOne (report, p.7). Two (report, p.3; report, p.7). Three (not verified).",
    );
  });
});

describe("draftSentences", () => {
  it("splits what has arrived so far", () => {
    expect(draftSentences("One is done. Two is still")).toEqual(["One is done.", "Two is still"]);
    expect(draftSentences("")).toEqual([]);
  });
});
