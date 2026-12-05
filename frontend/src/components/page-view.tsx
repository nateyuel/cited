"use client";

// One page of a PDF with the cited words marked on it.

import { useEffect, useRef, useState } from "react";

import { boxStyle, mergeLines } from "@/lib/geometry";
import { openDocument } from "@/lib/pdf";
import type { Highlight } from "@/lib/types";

const MAX_PIXEL_RATIO = 2;
const A4_LETTER_FALLBACK = 612 / 792;

export type Mark = {
  key: string;
  number: number;
  highlight: Highlight;
  tone: "active" | "faint";
};

/** Two quotes on the same line get their numbers side by side. */
export function placeBadges(marks: Mark[]) {
  const lines: number[] = [];
  return marks
    .filter((mark) => mark.highlight.rects.length > 0)
    .map((mark) => {
      const [, y0] = mark.highlight.rects[0];
      const column = lines.filter((line) => Math.abs(line - y0) < 6).length;
      lines.push(y0);
      return { mark, column, top: boxStyle(mark.highlight.rects[0], mark.highlight).top };
    });
}

const FILL = {
  active: "bg-[rgb(242_214_75/0.6)] outline-[rgb(28_27_24/0.55)]",
  faint: "bg-[rgb(242_214_75/0.25)] outline-transparent",
};

export function PageView({
  documentId,
  page,
  label,
  marks,
  onPick,
  onHover,
}: {
  documentId: number;
  page: number;
  label: string;
  marks: Mark[];
  onPick: (key: string) => void;
  onHover: (key: string | null) => void;
}) {
  const frame = useRef<HTMLElement>(null);
  const holder = useRef<HTMLDivElement>(null);
  const [aspect, setAspect] = useState<number>();
  const [status, setStatus] = useState<"drawing" | "ready" | "failed">("drawing");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    let cancelRender: (() => void) | undefined;

    async function draw() {
      const pdf = await openDocument(documentId);
      const proxy = await pdf.getPage(page);
      const target = holder.current;
      if (cancelled || !target) return;
      const base = proxy.getViewport({ scale: 1 });
      setAspect(base.width / base.height);
      const ratio = Math.min(window.devicePixelRatio || 1, MAX_PIXEL_RATIO);
      const viewport = proxy.getViewport({
        scale: ((target.clientWidth || 480) / base.width) * ratio,
      });
      // A fresh canvas each time: PDF.js refuses to draw twice into one at once.
      const canvas = document.createElement("canvas");
      canvas.width = Math.floor(viewport.width);
      canvas.height = Math.floor(viewport.height);
      canvas.className = "block w-full";
      const task = proxy.render({ canvas, viewport });
      cancelRender = () => task.cancel();
      await task.promise;
      if (cancelled) return;
      target.replaceChildren(canvas);
      setStatus("ready");
    }

    draw().catch(() => {
      if (!cancelled) setStatus("failed");
    });
    return () => {
      cancelled = true;
      cancelRender?.();
    };
  }, [documentId, page, attempt]);

  const size = marks[0]?.highlight;
  const shape = aspect ?? (size ? size.page_width / size.page_height : A4_LETTER_FALLBACK);

  return (
    <figure
      ref={frame}
      // Pages stay white at night, only dimmed, because they are pictures of paper.
      className="relative m-0 overflow-hidden border border-rule bg-white shadow-[0_1px_2px_rgb(28_27_24/0.06)] in-data-[theme=night]:brightness-90"
      style={{ aspectRatio: shape }}
    >
      <div ref={holder} role="img" aria-label={label} />
      {status === "drawing" && (
        <p
          role="status"
          className="absolute inset-0 flex items-center justify-center font-mono text-xs text-[#6b675e]"
        >
          Drawing the page
        </p>
      )}
      {status === "failed" && (
        <div
          role="alert"
          className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-white px-6 text-center text-sm text-[#1c1b18]"
        >
          This page could not be drawn. The document may have been removed from the library.
          <button
            type="button"
            onClick={() => {
              setStatus("drawing");
              setAttempt((n) => n + 1);
            }}
            className="h-11 rounded-sm border border-[#dcd6c8] px-4"
          >
            Try again
          </button>
        </div>
      )}
      {status !== "failed" &&
        marks.flatMap((mark) =>
          mergeLines(mark.highlight.rects).map((rect, index) => (
            // The margin notes are the keyboard and screen reader route to these.
            <span
              key={`${mark.key}-${index}`}
              aria-hidden="true"
              data-highlight={index === 0 ? mark.number : undefined}
              onClick={() => onPick(mark.key)}
              onMouseEnter={() => onHover(mark.key)}
              onMouseLeave={() => onHover(null)}
              className={`absolute cursor-pointer rounded-xs mix-blend-multiply outline-1 transition-colors ${
                FILL[mark.tone]
              } ${mark.highlight.exact ? "outline" : "outline-dashed !bg-[rgb(242_214_75/0.15)]"} ${
                // The highlighter passes over the words each time a quote is chosen.
                mark.tone === "active" ? "animate-[swipe_240ms_ease-out]" : ""
              }`}
              style={boxStyle(rect, mark.highlight)}
            />
          )),
        )}
      {/* Numbers sit in the page margin, level with their quote, so they cover no words. */}
      {status !== "failed" &&
        placeBadges(marks).map(({ mark, top, column }) => (
          <span
            key={mark.key}
            aria-hidden="true"
            data-badge={mark.number}
            onClick={() => onPick(mark.key)}
            onMouseEnter={() => onHover(mark.key)}
            onMouseLeave={() => onHover(null)}
            className={`absolute size-4 -translate-y-0.5 cursor-pointer rounded-full border border-[#1c1b18] text-center font-mono text-[10px] leading-[14px] ${
              mark.tone === "active" ? "bg-[#1c1b18] text-[#f6f3ec]" : "bg-white text-[#1c1b18]"
            }`}
            style={{ top, left: `calc(3% + ${column * 1.125}rem)` }}
          >
            {mark.number}
          </span>
        ))}
    </figure>
  );
}
