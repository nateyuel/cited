"use client";

import { useCallback, useRef, useState } from "react";

import { uploadDocument } from "./client";

export type Upload = {
  key: number;
  name: string;
  stage: "waiting" | "uploading" | "reading" | "failed";
  error?: string;
};

function rejection(file: File, maxMb: number): string | undefined {
  if (!file.name.toLowerCase().endsWith(".pdf")) return "Only PDF files can be added.";
  if (file.size > maxMb * 1024 * 1024) return `PDF is larger than ${maxMb} MB.`;
}

/** Upload files one after another, so the server indexes one document at a time. */
export function useUploads(onAdded: () => Promise<void>, maxMb: number) {
  const [uploads, setUploads] = useState<Upload[]>([]);
  const queue = useRef(Promise.resolve());
  const nextKey = useRef(0);

  const update = useCallback((key: number, change: Partial<Upload>) => {
    setUploads((all) => all.map((u) => (u.key === key ? { ...u, ...change } : u)));
  }, []);

  const dismiss = useCallback((key: number) => {
    setUploads((all) => all.filter((u) => u.key !== key));
  }, []);

  const add = useCallback(
    (files: Iterable<File>) => {
      for (const file of files) {
        const key = nextKey.current++;
        const error = rejection(file, maxMb);
        setUploads((all) => [
          ...all,
          { key, name: file.name, stage: error ? "failed" : "waiting", error },
        ]);
        if (error) continue;
        queue.current = queue.current.then(async () => {
          update(key, { stage: "uploading" });
          try {
            await uploadDocument(file, () => update(key, { stage: "reading" }));
            await onAdded();
            dismiss(key);
          } catch (failure) {
            update(key, { stage: "failed", error: (failure as Error).message });
            // A connection can drop after the server has stored the file, so the shelf
            // is refreshed either way rather than trusting the error.
            await onAdded();
          }
        });
      }
    },
    [dismiss, maxMb, onAdded, update],
  );

  return { uploads, add, dismiss };
}
