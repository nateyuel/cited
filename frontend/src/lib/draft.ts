// What to show while the model is still writing.

const NOT_IN_DOCUMENTS = "NOT_IN_DOCUMENTS";

// The same shapes the server reads: [c3: "quoted words"], or with the 【 】 brackets
// some models use, closed by ] 】 or }.
const CITATION = /\s*[[【]c\d+\s*:\s*["“][\s\S]+?["”]\s*[\]】}]/g;
const BARE_REFERENCE = /\s*[[【]c\d+[\]】]/g;
// A marker that has started to arrive but is not finished.
const PARTIAL_MARKER = /\s*[[【](?:c(?:\d+(?:\s*(?::[\s\S]*)?)?)?)?$/;

/**
 * The readable part of a partial reply: citation markers removed, including one that
 * is only half received, so raw markup never flashes on screen.
 */
export function draftText(raw: string): string {
  const start = raw.trimStart();
  // The model's "I cannot answer" reply is not text for the reader.
  if (start && (NOT_IN_DOCUMENTS.startsWith(start) || start.startsWith(NOT_IN_DOCUMENTS))) {
    return "";
  }
  return raw.replace(CITATION, "").replace(BARE_REFERENCE, "").replace(PARTIAL_MARKER, "").trim();
}
