import { describe, expect, it } from "vitest";

import { claimSummary, problemMessage, targetsFor } from "./suggestions";

describe("targetsFor", () => {
  const source = "## T\n\nWe send laptops early.\n";

  it("sends the selected text of the open section", () => {
    const start = source.indexOf("We send");
    expect(
      targetsFor("selection", "s-1", { start, end: start + 7 }, [], source),
    ).toEqual([{ section_key: "s-1", passage: { text: "We send" } }]);
  });

  it("needs a selection with some text in it", () => {
    expect(targetsFor("selection", "s-1", null, [], source)).toBeNull();
    expect(
      targetsFor("selection", "s-1", { start: 4, end: 4 }, [], source),
    ).toBeNull();
    expect(
      targetsFor("selection", "s-1", { start: 4, end: 6 }, [], source),
    ).toBeNull(); // only blank lines
  });

  it("sends the open section without a passage", () => {
    expect(targetsFor("section", "s-1", null, [])).toEqual([
      { section_key: "s-1" },
    ]);
    expect(targetsFor("section", null, null, [])).toBeNull();
  });

  it("sends every ticked section for the whole document", () => {
    expect(targetsFor("document", "s-1", null, ["s-1", "s-2"])).toEqual([
      { section_key: "s-1" },
      { section_key: "s-2" },
    ]);
    expect(targetsFor("document", "s-1", null, [])).toBeNull();
  });
});

describe("claimSummary", () => {
  it("counts claim states in words, worst first", () => {
    expect(
      claimSummary([
        { state: "supported" },
        { state: "conflict" },
        { state: "supported" },
      ]),
    ).toBe("Claims: 1 conflict, 2 supported");
  });

  it("says when there are none", () => {
    expect(claimSummary([])).toBe("No claims");
  });
});

describe("problemMessage", () => {
  it("explains a stale proposal", () => {
    expect(problemMessage("stale", null)).toMatch(/changed/);
  });

  it("explains a failed proposal by its code", () => {
    expect(problemMessage("failed", "model_timeout")).toMatch(/too long/);
    expect(problemMessage("failed", "no_valid_text")).toMatch(/checks/);
  });

  it("falls back to the Job messages", () => {
    expect(problemMessage("failed", "memory_unavailable")).not.toBe("");
  });

  it("is empty for a usable proposal", () => {
    expect(problemMessage("ready", null)).toBe("");
  });
});
