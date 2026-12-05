"use client";

import { useState } from "react";

import { useLibrary } from "@/lib/library";
import type { DocumentInfo } from "@/lib/types";
import { useUploads } from "@/lib/use-uploads";

import { DeleteDialog } from "./delete-dialog";
import { DocumentCard } from "./document-card";
import { DropZone } from "./drop-zone";

export function LibraryView() {
  const { state, config, reload } = useLibrary();
  const { uploads, add, dismiss } = useUploads(reload, config.max_upload_mb);
  const [deleting, setDeleting] = useState<DocumentInfo>();

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-10 sm:px-8">
      <p className="eyebrow">Library</p>
      <h1 className="mt-2 font-serif text-4xl font-medium tracking-tight">
        The documents answers can cite
      </h1>
      <div className="mt-8">
        <DropZone config={config} uploads={uploads} onFiles={add} onDismiss={dismiss} />
      </div>

      {state.status === "loading" && (
        <p role="status" className="mt-10 font-mono text-xs text-muted">
          Opening the library
        </p>
      )}
      {state.status === "failed" && (
        <div role="alert" className="mt-10 border-t border-rule pt-6">
          <p className="font-serif text-lg">{state.message}</p>
          <button
            type="button"
            onClick={() => void reload()}
            className="mt-3 h-11 rounded-sm border border-rule px-4 text-sm"
          >
            Try again
          </button>
        </div>
      )}
      {state.status === "ready" && state.documents.length === 0 && (
        <p className="mt-10 max-w-xl border-t border-rule pt-6 font-serif text-lg text-muted">
          The shelf is empty. Add a PDF and every answer about it will point back to its pages.
        </p>
      )}
      {state.status === "ready" && state.documents.length > 0 && (
        <ul className="mt-10 grid grid-cols-2 gap-x-4 gap-y-10 border-t border-rule pt-8 sm:grid-cols-[repeat(auto-fill,minmax(14rem,1fr))] sm:gap-x-8">
          {state.documents.map((document) => (
            <DocumentCard key={document.id} document={document} onDelete={setDeleting} />
          ))}
        </ul>
      )}

      {deleting && (
        <DeleteDialog
          document={deleting}
          onClose={() => setDeleting(undefined)}
          onDeleted={() => {
            setDeleting(undefined);
            void reload();
          }}
        />
      )}
    </main>
  );
}
