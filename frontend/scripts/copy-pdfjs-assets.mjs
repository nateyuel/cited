// PDF.js fetches these at run time for PDFs that do not embed their fonts or
// character maps, or that use image formats the browser cannot decode.
import { cp, rm } from "node:fs/promises";

const source = new URL("../node_modules/pdfjs-dist/", import.meta.url);
const target = new URL("../public/pdfjs/", import.meta.url);

await rm(target, { recursive: true, force: true });
for (const folder of ["cmaps", "iccs", "standard_fonts", "wasm"]) {
  await cp(new URL(`${folder}/`, source), new URL(`${folder}/`, target), { recursive: true });
}
