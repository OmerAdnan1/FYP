import { describe, expect, it } from "vitest";

import {
  addRequirement,
  editRequirement,
  groupRequirements,
  keepAsIs,
  markNotApplicable,
  mergeRequirements,
  moveToGroup,
  renameGroup,
  requirementSummary,
  restoreApplicable,
  splitRequirement,
  unclearHint,
} from "./requirements";
import type { Requirement, RequirementGroup } from "./types";

function req(id: string, overrides: Partial<Requirement> = {}): Requirement {
  return {
    id,
    clause: id,
    text: `Requirement ${id}.`,
    kind: "content",
    priority: "must",
    groupId: "g1",
    origin: "extracted",
    source: { page: 1, clause: id },
    ...overrides,
  };
}

const groups: RequirementGroup[] = [
  { id: "g1", name: "Service desk" },
  { id: "g2", name: "Security" },
];

describe("editRequirement", () => {
  it("changes the text and marks an extracted requirement as edited", () => {
    const [edited] = editRequirement([req("1")], "1", "  New text.  ");
    expect(edited).toMatchObject({ text: "New text.", origin: "edited" });
  });

  it("keeps the origin of a split or added requirement", () => {
    const [edited] = editRequirement([req("1", { origin: "split" })], "1", "x");
    expect(edited.origin).toBe("split");
  });

  it("refuses empty text", () => {
    expect(() => editRequirement([req("1")], "1", "  ")).toThrow(
      "A requirement needs text.",
    );
  });

  it("never changes the list it was given", () => {
    const list = [req("1")];
    editRequirement(list, "1", "Other.");
    expect(list[0].text).toBe("Requirement 1.");
  });
});

describe("splitRequirement", () => {
  it("replaces one requirement with numbered parts in the same place", () => {
    const list = [req("a"), req("4.2(b)"), req("c")];
    const result = splitRequirement(list, "4.2(b)", [
      "Finish onboarding in 8 weeks.",
      "Name a delivery lead.",
    ]);
    expect(result.map((r) => r.clause)).toEqual([
      "a",
      "4.2(b)-1",
      "4.2(b)-2",
      "c",
    ]);
    expect(result[1]).toMatchObject({
      id: "4.2(b)-1",
      origin: "split",
      splitFrom: "4.2(b)",
      groupId: "g1",
      text: "Finish onboarding in 8 weeks.",
    });
  });

  it("needs at least two parts with text", () => {
    expect(() => splitRequirement([req("1")], "1", ["Only one."])).toThrow(
      "Split into at least two parts, each with text.",
    );
    expect(() => splitRequirement([req("1")], "1", ["One.", " "])).toThrow();
  });
});

describe("mergeRequirements", () => {
  it("joins the second into the first and removes the second", () => {
    const result = mergeRequirements([req("1"), req("2"), req("3")], "1", "3");
    expect(result.map((r) => r.id)).toEqual(["1", "2"]);
    expect(result[0]).toMatchObject({
      clause: "1 + 3",
      text: "Requirement 1. Requirement 3.",
      origin: "edited",
    });
  });

  it("refuses to merge a requirement with itself", () => {
    expect(() => mergeRequirements([req("1")], "1", "1")).toThrow(
      "Pick another requirement to merge with.",
    );
  });
});

describe("not applicable", () => {
  it("needs a reason, and can be undone", () => {
    expect(() => markNotApplicable([req("1")], "1", " ")).toThrow(
      "Say why it doesn't apply.",
    );
    const marked = markNotApplicable([req("1")], "1", "Tenders office");
    expect(marked[0].notApplicable).toBe("Tenders office");
    expect(restoreApplicable(marked, "1")[0].notApplicable).toBeUndefined();
  });
});

describe("moveToGroup and renameGroup", () => {
  it("moves a requirement to a known group only", () => {
    expect(moveToGroup([req("1")], groups, "1", "g2")[0].groupId).toBe("g2");
    expect(() => moveToGroup([req("1")], groups, "1", "nope")).toThrow(
      "Pick a group.",
    );
  });

  it("renames a group, refusing an empty or duplicate name", () => {
    expect(renameGroup(groups, "g1", " Help desk ")[0].name).toBe("Help desk");
    expect(() => renameGroup(groups, "g1", "")).toThrow(
      "A group needs a name.",
    );
    expect(() => renameGroup(groups, "g1", "security")).toThrow(
      "Another group already has that name.",
    );
  });
});

describe("keepAsIs", () => {
  it("records that a person checked an unclear requirement", () => {
    const [kept] = keepAsIs([req("1", { unclear: "no figure" })], "1");
    expect(kept).toMatchObject({ unclear: "no figure", keptAsIs: true });
  });
});

describe("addRequirement", () => {
  it("adds a person's requirement with no RFP source", () => {
    const result = addRequirement([req("1")], groups, {
      text: "Offer a pilot month.",
      groupId: "g2",
      priority: "should",
    });
    expect(result[1]).toMatchObject({
      id: "added-1",
      clause: "Added 1",
      origin: "added",
      groupId: "g2",
      priority: "should",
      source: null,
    });
    const again = addRequirement(result, groups, {
      text: "Another.",
      groupId: "g1",
      priority: "must",
    });
    expect(again[2].id).toBe("added-2");
  });

  it("needs text and a known group", () => {
    expect(() =>
      addRequirement([], groups, { text: "", groupId: "g1", priority: "must" }),
    ).toThrow("A requirement needs text.");
    expect(() =>
      addRequirement([], groups, { text: "x", groupId: "", priority: "must" }),
    ).toThrow("Pick a group.");
  });
});

describe("groupRequirements", () => {
  it("lists drafted requirements by group, and the rest as not drafted", () => {
    const list = [
      req("1"),
      req("2", { groupId: "g2" }),
      req("3", { notApplicable: "n/a" }),
      req("4", { groupId: null, kind: "evaluation", priority: null }),
    ];
    const { drafted, notDrafted } = groupRequirements(list, groups);
    expect(
      drafted.map((d) => [d.group.id, d.requirements.map((r) => r.id)]),
    ).toEqual([
      ["g1", ["1"]],
      ["g2", ["2"]],
    ]);
    expect(notDrafted.map((r) => r.id)).toEqual(["3", "4"]);
  });

  it("leaves out empty groups", () => {
    const { drafted } = groupRequirements([req("1")], groups);
    expect(drafted.map((d) => d.group.id)).toEqual(["g1"]);
  });
});

describe("requirementSummary", () => {
  it("counts requirements, used groups, unclear and not drafted", () => {
    const list = [
      req("1", { unclear: "vague" }),
      req("2", { unclear: "vague", keptAsIs: true }),
      req("3", { groupId: "g2" }),
      req("4", { groupId: null, kind: "submission" }),
    ];
    expect(requirementSummary(list, groups)).toEqual({
      total: 4,
      groups: 2,
      unclearToCheck: 1,
      unclearKept: 1,
      notDrafted: 1,
    });
  });
});

describe("unclearHint", () => {
  const summary = { total: 5, groups: 2, notDrafted: 0 };

  it("asks to check unclear requirements first", () => {
    expect(unclearHint({ ...summary, unclearToCheck: 2, unclearKept: 1 })).toBe(
      "2 unclear requirements still to check",
    );
  });

  it("says when unclear ones were kept as is", () => {
    expect(unclearHint({ ...summary, unclearToCheck: 0, unclearKept: 1 })).toBe(
      "1 unclear requirement left as is",
    );
  });

  it("is empty when nothing is unclear", () => {
    expect(
      unclearHint({ ...summary, unclearToCheck: 0, unclearKept: 0 }),
    ).toBeUndefined();
  });
});
