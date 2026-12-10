import { describe, expect, it } from "vitest";

import { coverageLines, isEmptyDraft } from "./generation";

const section = (source: string) => ({ key: "s-1", title: "T", source });

describe("isEmptyDraft", () => {
  it("is true when sections hold only their headings", () => {
    expect(
      isEmptyDraft([section("## Introduction {#sec-1}\n"), section("\n")]),
    ).toBe(true);
  });

  it("is false as soon as any section has text", () => {
    expect(
      isEmptyDraft([
        section("## Introduction {#sec-1}\n"),
        section("## Team {#sec-2}\n\nOur own words.\n"),
      ]),
    ).toBe(false);
  });
});

describe("coverageLines", () => {
  it("names every state in words, worst first, and skips empty ones", () => {
    const lines = coverageLines({
      supported: 5,
      partial: 0,
      conflict: 1,
      gap: 2,
      missing_input: 1,
      not_applicable: 1,
    });

    expect(lines).toEqual([
      "Conflict: 1",
      "Gap: 2",
      "Missing input: 1",
      "Supported: 5",
      "Not applicable: 1",
    ]);
  });

  it("gives nothing for no requirements", () => {
    expect(coverageLines({})).toEqual([]);
  });
});
