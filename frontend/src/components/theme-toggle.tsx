"use client";

import { useSyncExternalStore } from "react";

import { THEME_KEY } from "@/lib/theme";

function subscribe(onChange: () => void): () => void {
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, { attributeFilter: ["data-theme"] });
  return () => observer.disconnect();
}

const isNight = () => document.documentElement.dataset.theme === "night";

export function ThemeToggle() {
  const night = useSyncExternalStore(subscribe, isNight, () => false);

  function toggle() {
    const next = night ? "day" : "night";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem(THEME_KEY, next);
    } catch {
      // Private browsing may refuse storage; the choice then lasts for this visit.
    }
  }

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={night ? "Switch to day reading" : "Switch to night reading"}
      className="flex size-11 items-center justify-center rounded border border-rule"
    >
      <svg
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        aria-hidden="true"
      >
        <path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z" />
      </svg>
    </button>
  );
}
