"use client";

// The document list, shared by the header and the pages.

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { listDocuments } from "./client";
import type { DocumentInfo } from "./types";

export type LibraryState =
  | { status: "loading" }
  | { status: "ready"; documents: DocumentInfo[] }
  | { status: "failed"; message: string };

type Library = { state: LibraryState; reload: () => Promise<void> };

const LibraryContext = createContext<Library | null>(null);

async function load(signal?: AbortSignal): Promise<LibraryState> {
  try {
    return { status: "ready", documents: await listDocuments(signal) };
  } catch (error) {
    return { status: "failed", message: (error as Error).message };
  }
}

export function LibraryProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<LibraryState>({ status: "loading" });

  const reload = useCallback(async () => setState(await load()), []);

  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal).then((next) => {
      if (!controller.signal.aborted) setState(next);
    });
    return () => controller.abort();
  }, []);

  const value = useMemo(() => ({ state, reload }), [state, reload]);
  return <LibraryContext value={value}>{children}</LibraryContext>;
}

export function useLibrary(): Library {
  const library = useContext(LibraryContext);
  if (!library) throw new Error("useLibrary needs a LibraryProvider");
  return library;
}
