import type { Highlight } from "./types";

const PADDING_POINTS = 1.5;

/** Place a rectangle given in PDF points over a page drawn at any size. */
export function boxStyle(
  [x0, y0, x1, y1]: Highlight["rects"][number],
  { page_width, page_height }: Pick<Highlight, "page_width" | "page_height">,
) {
  const percent = (value: number, of: number) => `${((value / of) * 100).toFixed(3)}%`;
  return {
    left: percent(x0 - PADDING_POINTS, page_width),
    top: percent(y0 - PADDING_POINTS, page_height),
    width: percent(x1 - x0 + 2 * PADDING_POINTS, page_width),
    height: percent(y1 - y0 + 2 * PADDING_POINTS, page_height),
  };
}

/**
 * One box per line of text. A search returns a box for each change of font, which
 * would draw a single quoted line as a row of fragments.
 */
export function mergeLines(rects: Highlight["rects"]): Highlight["rects"] {
  const lines: Highlight["rects"] = [];
  for (const [x0, y0, x1, y1] of rects) {
    const last = lines.at(-1);
    const middle = (y0 + y1) / 2;
    // The same line, and near enough sideways not to be the next column.
    if (last && middle > last[1] && middle < last[3] && x0 - last[2] < y1 - y0) {
      lines[lines.length - 1] = [
        Math.min(last[0], x0),
        Math.min(last[1], y0),
        Math.max(last[2], x1),
        Math.max(last[3], y1),
      ];
    } else {
      lines.push([x0, y0, x1, y1]);
    }
  }
  return lines;
}
