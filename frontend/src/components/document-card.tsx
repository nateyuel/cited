"use client";

import { useState } from "react";

import { formatDate, formatDateTime, plural } from "@/lib/format";
import type { DocumentInfo } from "@/lib/types";

import { Thumbnail } from "./thumbnail";

export function DocumentCard({
  document,
  onDelete,
}: {
  document: DocumentInfo;
  onDelete: (document: DocumentInfo) => void;
}) {
  // The title written inside the PDF reads better than a filename, when there is one.
  const [title, setTitle] = useState<string>();

  return (
    <li className="flex min-w-0 flex-col gap-3">
      <Thumbnail documentId={document.id} onTitle={setTitle} />
      <div className="flex flex-col gap-1">
        <h2 className="font-serif text-lg leading-snug font-medium break-words">
          {title ?? document.filename}
        </h2>
        {title && <p className="font-mono text-xs break-all text-muted">{document.filename}</p>}
        <p className="font-mono text-xs text-muted">
          {plural(document.page_count, "page")} · {plural(document.chunk_count, "passage")}
        </p>
        <div className="flex flex-wrap items-center justify-between gap-x-3">
          <span className="font-mono text-xs text-muted">
            {document.expires_at
              ? `Removed ${formatDateTime(document.expires_at)}`
              : `Added ${formatDate(document.created_at)}`}
          </span>
          {document.protected ? (
            <span className="flex min-h-11 items-center px-1 font-mono text-xs text-muted">
              Demo library
            </span>
          ) : (
            <button
              type="button"
              onClick={() => onDelete(document)}
              aria-label={`Delete ${document.filename}`}
              className="min-h-11 px-1 text-sm text-muted underline underline-offset-3 hover:text-warn"
            >
              Delete
            </button>
          )}
        </div>
      </div>
    </li>
  );
}
