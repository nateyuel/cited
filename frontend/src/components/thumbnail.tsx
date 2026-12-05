"use client";

// The real first page of a document, drawn by PDF.js.

import { useEffect, useRef, useState } from "react";

import { pdfUrl } from "@/lib/client";
import { loadPdfJs, PDF_ASSETS } from "@/lib/pdf";

const MAX_PIXEL_RATIO = 2;

export function Thumbnail({
  documentId,
  onTitle,
}: {
  documentId: number;
  onTitle?: (title: string) => void;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [status, setStatus] = useState<"drawing" | "ready" | "failed">("drawing");

  useEffect(() => {
    let cancelled = false;
    let destroy: (() => void) | undefined;

    async function draw() {
      const pdfjs = await loadPdfJs();
      if (cancelled) return;
      const task = pdfjs.getDocument({ url: pdfUrl(documentId), ...PDF_ASSETS });
      destroy = () => void task.destroy();
      const pdf = await task.promise;
      const { info } = await pdf.getMetadata();
      const title = (info as { Title?: string }).Title?.trim();
      const page = await pdf.getPage(1);
      const target = canvas.current;
      if (cancelled || !target) return;
      if (title) onTitle?.(title);
      const ratio = Math.min(window.devicePixelRatio || 1, MAX_PIXEL_RATIO);
      const width = target.clientWidth || 240;
      const scale = (width / page.getViewport({ scale: 1 }).width) * ratio;
      const viewport = page.getViewport({ scale });
      target.width = Math.floor(viewport.width);
      target.height = Math.floor(viewport.height);
      await page.render({ canvas: target, viewport }).promise;
      if (!cancelled) setStatus("ready");
    }

    draw().catch(() => {
      if (!cancelled) setStatus("failed");
    });
    return () => {
      cancelled = true;
      destroy?.();
    };
  }, [documentId, onTitle]);

  return (
    // Pages stay white at night, only dimmed, because they are pictures of paper.
    <div className="relative aspect-[612/792] overflow-hidden border border-rule bg-white">
      <canvas
        ref={canvas}
        aria-hidden="true"
        className={`block w-full transition-opacity duration-200 in-data-[theme=night]:brightness-90 ${
          status === "ready" ? "opacity-100" : "opacity-0"
        }`}
      />
      {status === "failed" && (
        <p className="absolute inset-0 flex items-center justify-center px-4 text-center font-mono text-xs text-[#6b675e]">
          Preview unavailable
        </p>
      )}
    </div>
  );
}
