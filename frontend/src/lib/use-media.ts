"use client";

import { useCallback, useSyncExternalStore } from "react";

/** Below Tailwind's `lg`: the page no longer fits beside the answer. */
export const NARROW = "(max-width: 63.99rem)";

export function useMediaQuery(query: string): boolean {
  const subscribe = useCallback(
    (onChange: () => void) => {
      const media = window.matchMedia?.(query);
      media?.addEventListener("change", onChange);
      return () => media?.removeEventListener("change", onChange);
    },
    [query],
  );
  return useSyncExternalStore(
    subscribe,
    () => window.matchMedia?.(query).matches ?? false,
    () => false,
  );
}
