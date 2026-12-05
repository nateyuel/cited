"use client";

// A native modal dialog: focus is trapped and Escape closes it without extra code.

import { useEffect, useRef, useState } from "react";

import { deleteDocument } from "@/lib/client";
import type { DocumentInfo } from "@/lib/types";

export function DeleteDialog({
  document,
  onClose,
  onDeleted,
}: {
  document: DocumentInfo;
  onClose: () => void;
  onDeleted: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  useEffect(() => {
    dialog.current?.showModal();
  }, []);

  async function confirm() {
    setBusy(true);
    setError(undefined);
    try {
      await deleteDocument(document.id);
      onDeleted();
    } catch (failure) {
      setError((failure as Error).message);
      setBusy(false);
    }
  }

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      aria-labelledby="delete-title"
      className="m-auto w-[min(26rem,calc(100vw-2rem))] rounded border border-rule bg-card p-6 text-ink backdrop:bg-black/40"
    >
      <h2 id="delete-title" className="font-serif text-xl font-medium">
        Delete this document?
      </h2>
      <p className="mt-2 text-sm leading-relaxed break-words text-muted">
        <span className="font-mono text-ink">{document.filename}</span> and its passages will be
        removed from the library. Answers will no longer cite it.
      </p>
      {error && (
        <p role="alert" className="mt-3 text-sm text-warn">
          {error}
        </p>
      )}
      <div className="mt-6 flex justify-end gap-3">
        <button
          type="button"
          onClick={() => dialog.current?.close()}
          className="h-11 rounded-sm border border-rule px-4 text-sm"
        >
          Keep it
        </button>
        <button
          type="button"
          onClick={confirm}
          disabled={busy}
          className="h-11 rounded-sm bg-warn px-4 text-sm font-medium text-paper disabled:opacity-60"
        >
          {busy ? "Deleting" : "Delete"}
        </button>
      </div>
    </dialog>
  );
}
