import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { count, type EvalQuestion, type Report, runDate, verdict } from "@/lib/eval";

import { EvalView } from "./eval-view";

const summary = {
  questions: 2,
  mrr: 0.75,
  latency_p50_ms: 2200,
  "hit@5": 1,
  "evidence@1": 0.5,
  "evidence@3": 1,
  "evidence@5": 1,
};

const citation = { ref: 1, filename: "handbook.pdf", page: 4, quote: "sign at the desk" };
const ANSWERABLE: EvalQuestion = {
  id: "a",
  question: "How do visitors get in?",
  answerable: true,
  expected_doc: "handbook.pdf",
  expected_pages: [4],
  evidence: "sign at the desk",
  rank: 1,
  evidence_rank: 1,
  passages: [
    { ref: 1, filename: "handbook.pdf", page: 4, text: "Visitors sign at the desk.", score: 3, has_evidence: true },
  ],
  answers: {
    groq: {
      outcome: "answered",
      seconds: 1,
      rejected_citations: 1,
      statements: [
        { text: "They sign in.", supported: true, citations: [{ ...citation, on_expected_page: true }] },
        { text: "It is free.", supported: false, citations: [] },
      ],
    },
  },
};
const UNANSWERABLE: EvalQuestion = {
  ...ANSWERABLE,
  id: "b",
  question: "Where can I park?",
  answerable: false,
  expected_doc: null,
  expected_pages: [],
  evidence: null,
  evidence_rank: null,
  passages: [],
  answers: { groq: { outcome: "refused_low_relevance" } },
};

const REPORT: Report = {
  retrieval: { run: "20261205T100747Z", modes: { hybrid_rerank: summary } },
  chunk_sizes: [
    { words: 120, chunks: 10, modes: { hybrid_rerank: summary } },
    { words: 400, chunks: 4, modes: { hybrid_rerank: { ...summary, "evidence@1": 0 } } },
  ],
  answers: {
    run: "20261206T080000Z",
    models: [
      {
        provider: "groq",
        model: "test-model",
        answerable: { questions: 1, answered: 1, refused: 0, errors: 0, cited_expected_page: 1 },
        unanswerable: {
          questions: 1,
          refused_before_model: 1,
          refused_by_model: 0,
          answered: 0,
          errors: 0,
        },
        sentences: 2,
        verified_sentences: 1,
        citations_verified: 1,
        citations_rejected: 1,
        citations_on_expected_page: 1,
        model_calls: 1,
        seconds_p50: 1,
        seconds_p95: 1,
      },
    ],
  },
  pipeline: {
    documents: 1,
    pages: 4,
    chunks: 10,
    chunk_max_words: 120,
    candidates: 30,
    rerank_depth: 20,
    top_k: 6,
    refusal_threshold: -1,
  },
  questions: [ANSWERABLE, UNANSWERABLE],
};

function row(name: string) {
  return screen.getByRole("row", { name: new RegExp(`^${name}`) });
}

describe("EvalView", () => {
  it("shows each model measure with what it is out of", () => {
    render(<EvalView report={REPORT} />);

    expect(within(row("Sentences with a verified quote")).getByRole("cell")).toHaveTextContent("1 of 2");
    expect(within(row("Citations rejected")).getByRole("cell")).toHaveTextContent("1 of 2");
    expect(within(row("Unanswerable questions refused")).getByRole("cell")).toHaveTextContent("1 of 1");
    expect(screen.getByText(/5 December 2026.*6 December 2026/)).toBeInTheDocument();
  });

  it("charts every chunk size as a number of questions", () => {
    render(<EvalView report={REPORT} />);

    expect(screen.getByTitle("120 words per chunk: 1 of 2 questions")).toBeInTheDocument();
    expect(screen.getByTitle("400 words per chunk: 0 of 2 questions")).toBeInTheDocument();
  });

  it("lets a reader open a question to see what was retrieved and written", () => {
    render(<EvalView report={REPORT} />);

    expect(screen.getByText("holds the answer")).toBeInTheDocument();
    expect(screen.getByText("no verified quote")).toBeInTheDocument();
    expect(screen.getByText("Not asked: no passage scored high enough.")).toBeInTheDocument();
  });
});

describe("reading the runs", () => {
  it("judges a refusal by whether the documents hold an answer", () => {
    const refusal = { outcome: "refused_by_model" as const };

    expect(verdict(ANSWERABLE, refusal)).toEqual({ word: "refused", good: false });
    expect(verdict(UNANSWERABLE, refusal)).toEqual({ word: "refused", good: true });
  });

  it("does not call an answer good unless a verified quote is on an expected page", () => {
    const answer = ANSWERABLE.answers.groq;
    expect(verdict(ANSWERABLE, answer).word).toBe("cited expected page");
    const unquoted = { ...answer, statements: [{ text: "x", supported: false, citations: [] }] };
    expect(verdict(ANSWERABLE, unquoted)).toEqual({ word: "unverified", good: false });
    expect(verdict(UNANSWERABLE, answer)).toEqual({ word: "answered anyway", good: false });
  });

  it("turns shares and run stamps back into what a reader expects", () => {
    expect(count(0.917, 36)).toBe(33);
    expect(runDate("20261205T100747Z")).toBe("5 December 2026");
  });
});
