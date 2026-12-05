"use client";

import { useState } from "react";

import type { Upload } from "@/lib/use-uploads";

const STAGES: Record<Exclude<Upload["stage"], "failed">, string> = {
  waiting: "Waiting",
  uploading: "Uploading",
  reading: "Reading pages and indexing",
};

export function DropZone({
  uploads,
  onFiles,
  onDismiss,
}: {
  uploads: Upload[];
  onFiles: (files: File[]) => void;
  onDismiss: (key: number) => void;
}) {
  const [over, setOver] = useState(false);

  return (
    <div>
      <label
        onDragOver={(event) => {
          event.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(event) => {
          event.preventDefault();
          setOver(false);
          onFiles(Array.from(event.dataTransfer.files));
        }}
        className={`flex cursor-pointer flex-col items-center gap-1 rounded border border-dashed px-6 py-8 text-center transition-colors focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-warn ${
          over ? "border-ink bg-card" : "border-muted/60 hover:bg-card"
        }`}
      >
        <span className="font-serif text-lg">
          Drop PDFs here, or <span className="marked">choose files</span>
        </span>
        <span className="font-mono text-xs text-muted">
          Up to 25 MB each · the text must be selectable, not scanned
        </span>
        <input
          type="file"
          accept="application/pdf,.pdf"
          multiple
          className="sr-only"
          onChange={(event) => {
            onFiles(Array.from(event.target.files ?? []));
            // Lets the same file be chosen again after a failure.
            event.target.value = "";
          }}
        />
      </label>

      <ul aria-live="polite" className="mt-3 flex flex-col gap-2 empty:hidden">
        {uploads.map((upload) => (
          <li
            key={upload.key}
            className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 border-b border-rule py-2"
          >
            <span className="font-mono text-xs break-all">{upload.name}</span>
            {upload.stage === "failed" ? (
              <span className="flex items-center gap-3">
                <span className="text-sm text-warn">{upload.error}</span>
                <button
                  type="button"
                  onClick={() => onDismiss(upload.key)}
                  className="min-h-11 text-sm underline underline-offset-3"
                >
                  Dismiss
                </button>
              </span>
            ) : (
              <span className="flex items-center gap-2 text-sm text-muted">
                {upload.stage !== "waiting" && (
                  <span
                    aria-hidden="true"
                    className="size-1.5 animate-pulse rounded-full bg-highlight"
                  />
                )}
                {STAGES[upload.stage]}
              </span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
