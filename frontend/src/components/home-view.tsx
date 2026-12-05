"use client";

import Link from "next/link";

import { plural } from "@/lib/format";
import { useLibrary } from "@/lib/library";

export function HomeView() {
  const { state } = useLibrary();

  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-5 py-16 sm:px-8">
      <h1 className="font-serif text-4xl leading-tight font-medium tracking-tight sm:text-5xl">
        Answers that show <span className="marked">where they came from</span>
      </h1>
      <p className="mt-5 max-w-xl font-serif text-xl leading-relaxed text-muted">
        Ask about your documents. Each sentence quotes the page it rests on, the quote is checked
        by the server, and when the documents do not hold the answer, Cited says so.
      </p>

      <section aria-labelledby="holdings" className="mt-12 border-t border-rule pt-6">
        <h2 id="holdings" className="eyebrow">
          In the library
        </h2>
        {state.status === "loading" && (
          <p role="status" className="mt-4 font-mono text-xs text-muted">
            Opening the library
          </p>
        )}
        {state.status === "failed" && (
          <p role="alert" className="mt-4 font-serif text-lg">
            {state.message}
          </p>
        )}
        {state.status === "ready" && (
          <>
            <ul className="mt-2">
              {state.documents.map((document) => (
                <li
                  key={document.id}
                  className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 border-b border-rule py-3"
                >
                  <span className="font-serif text-lg break-all">{document.filename}</span>
                  <span className="font-mono text-xs text-muted">
                    {plural(document.page_count, "page")}
                  </span>
                </li>
              ))}
            </ul>
            {state.documents.length === 0 && (
              <p className="mt-2 font-serif text-lg">Nothing yet.</p>
            )}
            <Link
              href="/library"
              className="mt-6 inline-flex h-11 items-center rounded-sm bg-ink px-5 text-sm font-medium text-paper"
            >
              {state.documents.length === 0 ? "Add your first document" : "Open the library"}
            </Link>
          </>
        )}
      </section>
    </main>
  );
}
