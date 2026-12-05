// How chunk size changes whether the answering text is retrieved. One series, so the
// size in use is told apart by ink strength and by its label, not by colour.

import { count, type Report } from "@/lib/eval";

const CUTOFFS = [1, 3, 5] as const;

export function ChunkChart({
  sizes,
  inUse,
}: {
  sizes: Report["chunk_sizes"];
  inUse: number;
}) {
  return (
    <div className="grid gap-8 sm:grid-cols-3">
      {CUTOFFS.map((k) => (
        <figure key={k} className="m-0">
          <figcaption className="mb-3 text-sm">
            In the top {k === 1 ? "passage" : `${k} passages`}
          </figcaption>
          <ul className="m-0 flex list-none flex-col gap-0.5 p-0">
            {sizes.map((size) => {
              const summary = size.modes.hybrid_rerank;
              const share = summary[`evidence@${k}`];
              const found = count(share, summary.questions);
              const chosen = size.words === inUse;
              return (
                <li
                  key={size.words}
                  title={`${size.words} words per chunk: ${found} of ${summary.questions} questions`}
                  className="grid grid-cols-[4.5rem_1fr_2rem] items-center gap-2 font-mono text-xs"
                >
                  <span className={chosen ? "text-ink" : "text-muted"}>{size.words} words</span>
                  <span aria-hidden="true" className="block h-3.5 border-l border-muted">
                    <span
                      className={`block h-full rounded-r ${chosen ? "bg-ink" : "bg-muted/45"}`}
                      style={{ width: `${share * 100}%` }}
                    />
                  </span>
                  <span className={`text-right ${chosen ? "font-semibold" : "text-muted"}`}>
                    {found}
                  </span>
                </li>
              );
            })}
          </ul>
        </figure>
      ))}
    </div>
  );
}
