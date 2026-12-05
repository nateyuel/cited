// PDF.js, loaded only in the browser and only when a page is first drawn.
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
