"use client";

// A hairline from a margin note to its number beside the quoted line on the page. Decorative: it repeats what
// the numbering already says, so it is hidden on narrow screens and from readers.

import { useEffect, useState } from "react";

type Line = { x1: number; y1: number; x2: number; y2: number };

export function EvidenceThread({ from, to }: { from: string; to: string }) {
  const [line, setLine] = useState<Line | null>(null);

  useEffect(() => {
    let frame = 0;
    const measure = () => {
      const start = document.querySelector(from)?.getBoundingClientRect();
      const mark = document.querySelector(to);
      const end = mark?.getBoundingClientRect();
      const pane = mark?.closest("[data-source-pane]")?.getBoundingClientRect();
      // Only when the page sits beside the answer and the quoted line is in view.
      if (!start || !end || !pane || pane.left < start.right) return setLine(null);
      const y2 = end.top + end.height / 2;
      if (y2 < Math.max(pane.top, 0) || y2 > Math.min(pane.bottom, window.innerHeight)) {
        return setLine(null);
      }
      setLine({ x1: start.right, y1: start.top + start.height / 2, x2: end.left, y2 });
    };
    const schedule = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(measure);
    };
    schedule();
    // The page above may still be changing size while a canvas arrives.
    const observer = new ResizeObserver(schedule);
    observer.observe(document.body);
    const settled = setTimeout(schedule, 300);
    window.addEventListener("scroll", schedule, true);
    window.addEventListener("resize", schedule);
    return () => {
      cancelAnimationFrame(frame);
      clearTimeout(settled);
      observer.disconnect();
      window.removeEventListener("scroll", schedule, true);
      window.removeEventListener("resize", schedule);
    };
  }, [from, to]);

  if (!line) return null;
  const { x1, y1, x2, y2 } = line;
  const bend = (x2 - x1) / 2;

  return (
    <svg
      aria-hidden="true"
      data-testid="evidence-thread"
      className="pointer-events-none fixed inset-0 z-10 hidden size-full lg:block motion-reduce:hidden"
    >
      <path
        // A new path for each pair, so the line is drawn again.
        key={`${from} ${to}`}
        pathLength={1}
        strokeDasharray={1}
        className="animate-[draw_240ms_ease-out]"
        d={`M ${x1} ${y1} C ${x1 + bend} ${y1}, ${x2 - bend} ${y2}, ${x2} ${y2}`}
        fill="none"
        // A middle tone, visible both on the dark pane and on the white page.
        stroke="var(--draft)"
        strokeWidth="1"
      />
    </svg>
  );
}
