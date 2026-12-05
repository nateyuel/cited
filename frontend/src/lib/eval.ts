// The saved evaluation runs, as gathered by `cited eval report`, and how to read them.

export type Outcome = "answered" | "refused_low_relevance" | "refused_by_model" | "error";

export type ScoredCitation = {
  ref: number;
  filename: string;
  page: number;
  quote: string;
  on_expected_page: boolean;
};

export type ScoredAnswer = {
  outcome: Outcome;
  error?: string;
  seconds?: number;
  statements?: { text: string; supported: boolean; citations: ScoredCitation[] }[];
  rejected_citations?: number;
};

export type EvalPassage = {
  ref: number;
  filename: string;
  page: number;
  text: string;
  score: number;
  has_evidence: boolean;
};

export type EvalQuestion = {
  id: string;
  question: string;
  answerable: boolean;
  expected_doc: string | null;
  expected_pages: number[];
  evidence: string | null;
  rank: number | null;
  evidence_rank: number | null;
  passages: EvalPassage[];
  answers: Record<string, ScoredAnswer>;
};

export type ModeSummary = {
  questions: number;
  mrr: number;
  latency_p50_ms: number;
  "hit@5": number;
  "evidence@1": number;
  "evidence@3": number;
  "evidence@5": number;
};

export type ModelSummary = {
  provider: string;
  model: string;
  answerable: {
    questions: number;
    answered: number;
    refused: number;
    errors: number;
    cited_expected_page: number;
  };
  unanswerable: {
    questions: number;
    refused_before_model: number;
    refused_by_model: number;
    answered: number;
    errors: number;
  };
  sentences: number;
  verified_sentences: number;
  citations_verified: number;
  citations_rejected: number;
  citations_on_expected_page: number;
  model_calls: number;
  seconds_p50: number;
  seconds_p95: number;
};

export type Report = {
  retrieval: { run: string; modes: Record<string, ModeSummary> };
  chunk_sizes: {
    words: number;
    chunks: number;
    modes: Record<string, ModeSummary>;
  }[];
  answers: { run: string; models: ModelSummary[] };
  pipeline: {
    documents: number;
    pages: number;
    chunks: number;
    chunk_max_words: number;
    candidates: number;
    rerank_depth: number;
    top_k: number;
    refusal_threshold: number;
  };
  questions: EvalQuestion[];
};

export const MODE_NAMES: Record<string, string> = {
  vector: "Vector search",
  keyword: "Keyword search",
  hybrid: "Both, fused",
  hybrid_rerank: "Both, then reranked",
};

/** A share of the questions, as the count it was computed from. */
export function count(share: number, of: number): number {
  return Math.round(share * of);
}

/** "20261205T100747Z" reads as "5 December 2026". */
export function runDate(stamp: string): string {
  const date = new Date(`${stamp.slice(0, 4)}-${stamp.slice(4, 6)}-${stamp.slice(6, 8)}T00:00Z`);
  return date.toLocaleDateString("en-GB", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });
}

export type Verdict = { word: string; good: boolean };

/** One word for how a model did on one question. */
export function verdict(question: EvalQuestion, answer: ScoredAnswer): Verdict {
  if (answer.outcome === "error") return { word: "error", good: false };
  if (answer.outcome !== "answered") return { word: "refused", good: !question.answerable };
  if (!question.answerable) return { word: "answered anyway", good: false };
  const citations = (answer.statements ?? []).flatMap((s) => s.citations);
  if (citations.length === 0) return { word: "unverified", good: false };
  return citations.some((c) => c.on_expected_page)
    ? { word: "cited expected page", good: true }
    : { word: "cited another page", good: false };
}
