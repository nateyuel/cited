import { expect, it } from "vitest";

import { type Mark, placeBadges } from "./page-view";

const mark = (number: number, y: number): Mark => ({
  key: String(number),
  number,
  tone: "faint",
  highlight: { rects: [[100, y, 200, y + 11]], page_width: 612, page_height: 792, exact: true },
});

it("puts numbers for quotes on one line side by side", () => {
  const placed = placeBadges([mark(1, 100), mark(2, 102), mark(3, 400)]);

  expect(placed.map((p) => p.column)).toEqual([0, 1, 0]);
});
