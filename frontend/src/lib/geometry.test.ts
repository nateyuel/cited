import { expect, it } from "vitest";

import { boxStyle, mergeLines } from "./geometry";

it("places a point rectangle as percentages of the page, with a little padding", () => {
  expect(boxStyle([61.5, 81, 306, 94.5], { page_width: 612, page_height: 810 })).toEqual({
    left: "9.804%",
    top: "9.815%",
    width: "40.441%",
    height: "2.037%",
  });
});

it("joins the fragments of a line, and keeps lines and columns apart", () => {
  expect(
    mergeLines([
      [100, 10, 150, 20],
      [152, 11, 190, 20],
      [400, 10, 450, 20],
      [100, 24, 160, 34],
    ]),
  ).toEqual([
    [100, 10, 190, 20],
    [400, 10, 450, 20],
    [100, 24, 160, 34],
  ]);
});
