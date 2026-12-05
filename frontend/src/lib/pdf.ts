// PDF.js, loaded only in the browser and only when a page is first drawn.
import type { PDFDocumentProxy } from "pdfjs-dist";

import { pdfUrl } from "./client";
import { visitorHeaders } from "./visitor";

// The legacy build supports browsers without the newest JavaScript features.

type PdfJs = typeof import("pdfjs-dist");

let library: Promise<PdfJs> | undefined;

/** Pass these with every document, so unembedded fonts and rare formats still draw. */
export const PDF_ASSETS = {
  cMapUrl: "/pdfjs/cmaps/",
  iccUrl: "/pdfjs/iccs/",
  standardFontDataUrl: "/pdfjs/standard_fonts/",
  wasmUrl: "/pdfjs/wasm/",
};

/** What PDF.js needs to fetch one of the library's files as this visitor. */
export function documentSource(documentId: number) {
  return { url: pdfUrl(documentId), httpHeaders: visitorHeaders(), ...PDF_ASSETS };
}

export function loadPdfJs(): Promise<PdfJs> {
  library ??= (import("pdfjs-dist/legacy/build/pdf.mjs") as Promise<PdfJs>).then((pdfjs) => {
    pdfjs.GlobalWorkerOptions.workerSrc = new URL(
      "pdfjs-dist/legacy/build/pdf.worker.min.mjs",
      import.meta.url,
    ).toString();
    return pdfjs;
  });
  return library;
}

const documents = new Map<number, Promise<PDFDocumentProxy>>();

/** One copy of each document, so turning between citations does not download it again. */
export function openDocument(documentId: number): Promise<PDFDocumentProxy> {
  let document = documents.get(documentId);
  if (!document) {
    document = loadPdfJs().then((pdfjs) => pdfjs.getDocument(documentSource(documentId)).promise);
    documents.set(documentId, document);
    // A failure must not be remembered, so the next attempt tries again.
    document.catch(() => documents.delete(documentId));
  }
  return document;
}
