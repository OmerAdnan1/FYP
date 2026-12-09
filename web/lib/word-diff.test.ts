import { describe, expect, it } from "vitest";

import { wordDiff } from "./word-diff";

/** The pieces written as text: [-removed-] and {+added+}. */
const marked = (before: string, after: string) =>
  wordDiff(before, after)
    .map(({ kind, text }) =>
      kind === "added"
        ? `{+${text}+}`
        : kind === "removed"
          ? `[-${text}-]`
          : text,
    )
    .join("");

describe("wordDiff", () => {
  it("marks only the changed word", () => {
    expect(
      marked("We deliver in six weeks.", "We deliver in eight weeks."),
    ).toBe("We deliver in [-six-]{+eight+} weeks.");
  });

  it("gives one unchanged piece for the same text", () => {
    expect(wordDiff("Same text.", "Same text.")).toEqual([
      { kind: "same", text: "Same text." },
    ]);
  });

  it("shows added lines", () => {
    expect(marked("## Plan\n", "## Plan\n\nNew line.\n")).toContain(
      "{+\nNew line.\n+}",
    );
  });

  it("keeps all the text of both versions", () => {
    const pieces = wordDiff("one two three", "one 2 three four");

    const before = pieces.filter((p) => p.kind !== "added").map((p) => p.text);
    const after = pieces.filter((p) => p.kind !== "removed").map((p) => p.text);
    expect(before.join("")).toBe("one two three");
    expect(after.join("")).toBe("one 2 three four");
  });
});
