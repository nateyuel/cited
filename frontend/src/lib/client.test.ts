import { describe, expect, it } from "vitest";

import { errorMessage } from "./client";

describe("errorMessage", () => {
  it("uses the server's explanation, capitalised", () => {
    expect(errorMessage(422, '{"detail":"not a readable PDF"}')).toBe("Not a readable PDF");
  });

  it("falls back when the body is not the expected shape", () => {
    for (const body of ["<html>", '{"detail":[{"msg":"x"}]}']) {
      expect(errorMessage(502, body)).toMatch(/status 502/);
    }
  });
});
