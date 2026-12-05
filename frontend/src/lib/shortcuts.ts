"use client";

// Single-key shortcuts for the reading room. Because they need no modifier, the reader
// can turn them off, which WCAG 2.1.4 asks for.

import { useEffect, useEffectEvent, useSyncExternalStore } from "react";

const STORAGE_KEY = "cited-shortcuts";
const CHANGED = "cited-shortcuts-changed";

export type Shortcuts = Record<string, () => void>;

function subscribe(onChange: () => void): () => void {
  window.addEventListener(CHANGED, onChange);
  return () => window.removeEventListener(CHANGED, onChange);
}

function isEnabled(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) !== "off";
  } catch {
    return true;
  }
}

export function useShortcutsEnabled(): [boolean, (enabled: boolean) => void] {
  const enabled = useSyncExternalStore(subscribe, isEnabled, () => true);
  const set = (next: boolean) => {
    try {
      localStorage.setItem(STORAGE_KEY, next ? "on" : "off");
    } catch {
      return; // Storage refused: the choice cannot be kept, so nothing changes.
    }
    window.dispatchEvent(new Event(CHANGED));
  };
  return [enabled, set];
}

/** Keys that belong to whatever has focus, or to the browser, are left alone. */
function isTaken(event: KeyboardEvent): boolean {
  // AltGr reports itself as Ctrl+Alt, and many layouts need it to type [ and ].
  const modified =
    event.metaKey || ((event.ctrlKey || event.altKey) && !event.getModifierState("AltGraph"));
  const target = event.target as Element;
  return (
    event.defaultPrevented ||
    modified ||
    Boolean(target.closest?.("input, textarea, select, [contenteditable], dialog"))
  );
}

export function useShortcuts(shortcuts: Shortcuts): void {
  const [enabled] = useShortcutsEnabled();
  const handle = useEffectEvent((event: KeyboardEvent) => {
    if (isTaken(event)) return;
    const run = shortcuts[event.key];
    if (!run) return;
    event.preventDefault();
    run();
  });

  useEffect(() => {
    if (!enabled) return;
    window.addEventListener("keydown", handle);
    return () => window.removeEventListener("keydown", handle);
  }, [enabled]);
}
