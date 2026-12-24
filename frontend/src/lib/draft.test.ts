import { describe, expect, it } from "vitest";

import { draftText } from "./draft";

const REPLY = 'Risk is a composite [c1: "measure of [an] event"]. It varies [c2: “by context and use”].';

describe("draftText", () => {
  it("removes complete citation markers and the space before them", () => {
    expect(draftText(REPLY)).toBe("Risk is a composite. It varies.");
  });

  it("never shows markup, wherever the stream has got to", () => {
    for (let end = 0; end <= REPLY.length; end++) {
      expect(draftText(REPLY.slice(0, end))).not.toMatch(/\[c|\[$|["“”]/);
    }
  });

  it("removes markers in the 【 】 brackets some models use, as they stream", () => {
    const native = 'Tiers vary【c3: "rigor of an organization"}. They progress【c1】.';
    expect(draftText(native)).toBe("Tiers vary. They progress.");
    for (let end = 0; end <= native.length; end++) {
      expect(draftText(native.slice(0, end))).not.toMatch(/【|["“”]/);
    }
  });

  it("keeps brackets that are not citations", () => {
    expect(draftText("See [GV.OC-01] for details")).toBe("See [GV.OC-01] for details");
  });

  it("hides the model's refusal sentinel while it arrives", () => {
    for (const partial of ["NOT", "NOT_IN_DOC", "NOT_IN_DOCUMENTS", " NOT_IN_DOCUMENTS."]) {
      expect(draftText(partial)).toBe("");
    }
    expect(draftText("Notably, risk varies")).toBe("Notably, risk varies");
  });
});
