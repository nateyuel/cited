"use client";

// The questions of this visit. It lives above the pages, so an answer keeps arriving
// while the reader looks at the library, and it is kept in sessionStorage only.

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { type AskState, type Settled, useAsk } from "./use-ask";

const STORAGE_KEY = "cited-session";
const MAX_ENTRIES = 20;

export type Entry = { id: string; state: Settled };

type Session = {
  /** What the reading room shows: the running question or a finished one. */
  view: AskState;
  viewId: string | null;
  history: Entry[];
  busy: boolean;
  ask: (question: string) => void;
  select: (id: string) => void;
  stop: () => void;
};

const SessionContext = createContext<Session | null>(null);

function restore(): Entry[] {
  try {
    const saved: unknown = JSON.parse(sessionStorage.getItem(STORAGE_KEY) ?? "[]");
    return Array.isArray(saved) ? (saved as Entry[]) : [];
  } catch {
    return [];
  }
}

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [history, setHistory] = useState<Entry[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [restored, setRestored] = useState(false);

  const record = useCallback((state: Settled) => {
    const entry = { id: crypto.randomUUID(), state };
    setHistory((all) => [entry, ...all].slice(0, MAX_ENTRIES));
    setSelected(entry.id);
  }, []);
  const { state, ask, reset } = useAsk(record);

  // Read after the first render: the server cannot see sessionStorage.
  useEffect(() => {
    const saved = restore();
    queueMicrotask(() => {
      // React's development mode runs effects twice; an entry must not appear twice.
      setHistory((current) => {
        const known = new Set(current.map((entry) => entry.id));
        return [...current, ...saved.filter((entry) => !known.has(entry.id))];
      });
      setRestored(true);
    });
  }, []);

  useEffect(() => {
    if (!restored) return;
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(history));
    } catch {
      // Storage may be full or refused; the session then lasts until reload.
    }
  }, [history, restored]);

  const busy = state.status === "retrieving" || state.status === "writing";
  const view = history.find((entry) => entry.id === selected)?.state ?? state;

  const value = useMemo<Session>(
    () => ({
      view,
      viewId: selected,
      history,
      busy,
      ask: (question) => {
        setSelected(null);
        void ask(question);
      },
      select: (id) => {
        reset();
        setSelected(id);
      },
      stop: () => {
        setSelected(null);
        reset();
      },
    }),
    [view, selected, history, busy, ask, reset],
  );

  return <SessionContext value={value}>{children}</SessionContext>;
}

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession needs a SessionProvider");
  return session;
}
