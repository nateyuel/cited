// The evaluation page, set like a lab notebook. It is rendered on the server from the
// saved runs and shows no number that is not in them.

import {
  count,
  type EvalQuestion,
  MODE_NAMES,
  type ModelSummary,
  type Report,
  runDate,
  verdict,
} from "@/lib/eval";
import { shortName } from "@/lib/citations";

import { ChunkChart } from "./chunk-chart";

const CELL = "border-b border-rule py-2.5 pr-4 text-right align-top whitespace-nowrap";
const HEAD = "border-b border-ink py-2 pr-4 text-right align-bottom text-xs font-medium";
const ROW_HEAD = "border-b border-rule py-2.5 pr-4 text-left align-top font-normal";

function Section({
  id,
  title,
  note,
  children,
}: {
  id: string;
  title: string;
  note: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section aria-labelledby={id} className="mt-14 border-t border-rule pt-6">
      <h2 id={id} className="m-0 font-serif text-2xl font-medium">
        {title}
      </h2>
      <p className="mt-2 mb-5 max-w-2xl text-[15px] leading-relaxed text-muted">{note}</p>
      {children}
    </section>
  );
}

/** Wide tables scroll inside their own box, which the keyboard can reach. */
function Scroll({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div role="region" aria-label={label} tabIndex={0} className="overflow-x-auto">
      {children}
    </div>
  );
}

const MODEL_ROWS: { label: string; value: (m: ModelSummary) => string }[] = [
  {
    label: "Answerable questions it answered",
    value: (m) => `${m.answerable.answered} of ${m.answerable.questions}`,
  },
  {
    label: "Answers that quoted an expected page",
    value: (m) => `${m.answerable.cited_expected_page} of ${m.answerable.answered}`,
  },
  {
    label: "Sentences with a verified quote",
    value: (m) => `${m.verified_sentences} of ${m.sentences}`,
  },
  {
    label: "Citations rejected by the server",
    value: (m) => `${m.citations_rejected} of ${m.citations_rejected + m.citations_verified}`,
  },
  {
    label: "Unanswerable questions refused",
    value: (m) =>
      `${m.unanswerable.refused_before_model + m.unanswerable.refused_by_model} of ${m.unanswerable.questions}`,
  },
  {
    label: "of those, before the model was asked",
    value: (m) => `${m.unanswerable.refused_before_model}`,
  },
  { label: "Replies cut short or failed", value: (m) => `${m.answerable.errors + m.unanswerable.errors}` },
  { label: "Model time, median", value: (m) => `${m.seconds_p50.toFixed(1)} s` },
  { label: "Model time, 95th percentile", value: (m) => `${m.seconds_p95.toFixed(1)} s` },
];

function Models({ models }: { models: ModelSummary[] }) {
  return (
    <Scroll label="Results by model">
      <table className="w-full max-w-3xl border-collapse text-sm">
        <thead>
          <tr>
            <th scope="col" className="border-b border-ink py-2 text-left text-xs font-medium">
              Measure
            </th>
            {models.map((model) => (
              <th scope="col" key={model.provider} className={HEAD}>
                <span className="font-mono">{model.model}</span>
                <span className="block font-normal text-muted">{model.provider}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {MODEL_ROWS.map((row) => (
            <tr key={row.label}>
              <th scope="row" className={ROW_HEAD}>
                {row.label}
              </th>
              {models.map((model) => (
                <td key={model.provider} className={`${CELL} font-mono`}>
                  {row.value(model)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </Scroll>
  );
}

function Retrieval({ modes }: { modes: Report["retrieval"]["modes"] }) {
  return (
    <Scroll label="Results by retrieval method">
      <table className="w-full max-w-3xl border-collapse text-sm">
        <thead>
          <tr>
            <th scope="col" className="border-b border-ink py-2 text-left text-xs font-medium">
              Method
            </th>
            {["Top 1", "Top 3", "Top 5", "MRR", "Median time"].map((label) => (
              <th scope="col" key={label} className={HEAD}>
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Object.entries(modes).map(([mode, summary]) => (
            <tr key={mode}>
              <th scope="row" className={ROW_HEAD}>
                {MODE_NAMES[mode] ?? mode}
              </th>
              {([1, 3, 5] as const).map((k) => (
                <td key={k} className={`${CELL} font-mono`}>
                  {count(summary[`evidence@${k}`], summary.questions)}
                </td>
              ))}
              <td className={`${CELL} font-mono`}>{summary.mrr.toFixed(3)}</td>
              <td className={`${CELL} font-mono`}>
                {summary.latency_p50_ms >= 1000
                  ? `${(summary.latency_p50_ms / 1000).toFixed(1)} s`
                  : `${Math.round(summary.latency_p50_ms)} ms`}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Scroll>
  );
}

function Pipeline({ pipeline }: { pipeline: Report["pipeline"] }) {
  const steps = [
    {
      name: "Read",
      figure: `${pipeline.chunks} chunks`,
      note: `${pipeline.documents} documents, ${pipeline.pages} pages, up to ${pipeline.chunk_max_words} words each`,
    },
    {
      name: "Search",
      figure: `${pipeline.candidates} + ${pipeline.candidates}`,
      note: "closest by meaning and by keyword, fused into one list",
    },
    {
      name: "Rerank",
      figure: `${pipeline.rerank_depth} → ${pipeline.top_k}`,
      note: "a cross-encoder reads each candidate with the question",
    },
    {
      name: "Refuse or answer",
      figure: `below ${pipeline.refusal_threshold}`,
      note: "if the best passage scores lower, no model is asked",
    },
    {
      name: "Check",
      figure: "every quote",
      note: "a citation survives only if its words are in the passage",
    },
  ];
  return (
    <ol className="m-0 grid list-none gap-px border border-rule bg-rule p-0 sm:grid-cols-5">
      {steps.map((step) => (
        <li key={step.name} className="bg-paper p-4">
          <span className="eyebrow block">{step.name}</span>
          <span className="mt-2 block font-serif text-xl">{step.figure}</span>
          <span className="mt-1 block text-xs leading-relaxed text-muted">{step.note}</span>
        </li>
      ))}
    </ol>
  );
}

function Question({ question, models }: { question: EvalQuestion; models: ModelSummary[] }) {
  return (
    <li className="border-b border-rule">
      <details>
        <summary className="grid cursor-pointer gap-x-6 gap-y-1 py-3 md:grid-cols-[minmax(0,1fr)_auto]">
          <span className="font-serif text-[17px] leading-snug">{question.question}</span>
          <span className="flex flex-wrap gap-x-4 font-mono text-[11px] leading-6 text-muted">
            {!question.answerable && <span>not in the documents</span>}
            {question.answerable && (
              <span>
                {question.evidence_rank ? `answer text ranked ${question.evidence_rank}` : "answer text not retrieved"}
              </span>
            )}
            {models.map((model) => {
              const result = verdict(question, question.answers[model.provider]);
              return (
                <span key={model.provider} className={result.good ? "text-ink" : "text-warn"}>
                  {model.provider}: {result.word}
                </span>
              );
            })}
          </span>
        </summary>
        <div className="pb-6">
          {question.answerable && question.expected_doc && (
            <p className="mt-0 mb-4 text-sm leading-relaxed">
              Expected: {shortName(question.expected_doc)},{" "}
              {question.expected_pages.map((page) => `p.${page}`).join(", ")}, containing{" "}
              <span className="marked font-serif italic">“{question.evidence}”</span>
            </p>
          )}

          {models.map((model) => {
            const answer = question.answers[model.provider];
            return (
              <div key={model.provider} className="mb-4">
                <h3 className="eyebrow m-0">{model.model}</h3>
                {answer.statements ? (
                  answer.statements.map((statement, index) => (
                    <p key={index} className="mt-1.5 mb-0 font-serif text-base leading-relaxed">
                      <span className={statement.supported ? undefined : "text-draft"}>
                        {statement.text}
                      </span>{" "}
                      <span
                        className={`font-mono text-[11px] ${statement.supported ? "text-muted" : "text-warn"}`}
                      >
                        {statement.supported
                          ? statement.citations
                              .map((c) => `${shortName(c.filename)} p.${c.page}`)
                              .join(", ")
                          : "no verified quote"}
                      </span>
                    </p>
                  ))
                ) : (
                  <p className="mt-1.5 mb-0 text-sm text-muted">
                    {answer.outcome === "refused_low_relevance" &&
                      "Not asked: no passage scored high enough."}
                    {answer.outcome === "refused_by_model" &&
                      "Replied that the passages do not answer the question."}
                    {answer.outcome === "error" && `The reply failed (${answer.error}).`}
                  </p>
                )}
              </div>
            );
          })}

          <h3 className="eyebrow mt-5 mb-2">Passages retrieved</h3>
          <ol className="m-0 flex list-none flex-col gap-2 p-0">
            {question.passages.map((passage) => (
              <li
                key={passage.ref}
                className={`rounded border bg-card px-4 py-3 ${passage.has_evidence ? "border-ink" : "border-rule"}`}
              >
                <div className="flex flex-wrap justify-between gap-x-3 font-mono text-[11px] text-muted">
                  <span>
                    {passage.ref}. {shortName(passage.filename)} · p.{passage.page}
                    {passage.has_evidence && (
                      <span className="marked ml-2 text-ink">holds the answer</span>
                    )}
                  </span>
                  <span>relevance {passage.score.toFixed(2)}</span>
                </div>
                <p className="mt-1.5 mb-0 font-serif text-sm leading-normal">{passage.text}</p>
              </li>
            ))}
          </ol>
        </div>
      </details>
    </li>
  );
}

function measured(retrieval: string, answers: string): string {
  return runDate(retrieval) === runDate(answers)
    ? `Measured on ${runDate(retrieval)}.`
    : `Retrieval was measured on ${runDate(retrieval)}, the answers on ${runDate(answers)}.`;
}

export function EvalView({ report }: { report: Report }) {
  const { answers, retrieval, pipeline, questions } = report;
  const answerable = questions.filter((q) => q.answerable).length;
  const sizes = report.chunk_sizes;

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-5 py-10 sm:px-8">
      <p className="eyebrow">Evaluation</p>
      <h1 className="mt-2 mb-0 font-serif text-4xl font-medium tracking-tight">
        What was measured, and what it showed
      </h1>
      <p className="mt-4 max-w-2xl font-serif text-lg leading-relaxed text-muted">
        {questions.length} questions on two public NIST documents: {answerable} the documents
        answer, with the pages that answer them, and {questions.length - answerable} they cannot.{" "}
        {measured(retrieval.run, answers.run)}
      </p>

      <Section
        id="answers"
        title="Answers"
        note="Every model was given the same passages. A verified quote proves the words are on the cited page. It does not prove the sentence is right, and no judge scored that."
      >
        <Models models={answers.models} />
      </Section>

      <Section
        id="retrieval"
        title="Retrieval"
        note={`For how many of the ${answerable} answerable questions a retrieved passage holds the answering text. MRR rewards ranking the right page higher.`}
      >
        <Retrieval modes={retrieval.modes} />
      </Section>

      <Section
        id="chunks"
        title="Chunk size"
        note={`The same method at ${sizes.length} chunk sizes: for how many of the ${answerable} questions the answering text was retrieved. ${pipeline.chunk_max_words} words is in use. With so few questions, a gap of one or two is noise.`}
      >
        <ChunkChart sizes={sizes} inUse={pipeline.chunk_max_words} />
      </Section>

      <Section
        id="pipeline"
        title="How a question is answered"
        note="The settings these results were measured with."
      >
        <Pipeline pipeline={pipeline} />
      </Section>

      <Section
        id="questions"
        title="Every question"
        note="Open one to see what was retrieved and what each model wrote. The settings were chosen on these same questions, so expect somewhat worse results on new documents."
      >
        <ul className="m-0 list-none border-t border-rule p-0">
          {questions.map((question) => (
            <Question key={question.id} question={question} models={answers.models} />
          ))}
        </ul>
      </Section>
    </main>
  );
}
