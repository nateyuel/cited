"use client";

import { useShortcutsEnabled } from "@/lib/shortcuts";

const HINTS = [
  { keys: ["/"], does: "ask" },
  { keys: ["j", "k"], does: "sentences" },
  { keys: ["[", "]"], does: "quotes" },
  { keys: ["esc"], does: "leave the box" },
];

/** Shown only where there is a precise pointer, which is a fair sign of a keyboard. */
export function KeyHints() {
  const [enabled, setEnabled] = useShortcutsEnabled();

  return (
    <div className="hidden flex-wrap items-center gap-x-3.5 gap-y-1 font-mono text-[11px] text-muted pointer-fine:flex">
      {enabled &&
        HINTS.map((hint) => (
          <span key={hint.does} className="flex items-center gap-1">
            {hint.keys.map((key) => (
              <kbd
                key={key}
                className="min-w-4 rounded-[3px] border border-rule px-1 text-center font-mono leading-4"
              >
                {key}
              </kbd>
            ))}
            {hint.does}
          </span>
        ))}
      <button
        type="button"
        onClick={() => setEnabled(!enabled)}
        className="min-h-6 underline underline-offset-3 hover:text-ink"
      >
        {enabled ? "Turn shortcuts off" : "Turn keyboard shortcuts on"}
      </button>
    </div>
  );
}
