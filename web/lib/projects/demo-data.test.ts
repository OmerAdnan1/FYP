import { describe, expect, it } from "vitest";

import {
  DEMO_CHECKLIST,
  DEMO_EVIDENCE,
  DEMO_GROUPS,
  DEMO_PROJECTS,
  DEMO_REQUIREMENTS,
  DEMO_SOURCES,
} from "./demo-data";
import { evidenceSummary } from "./evidence";
import { filterCounts } from "./stages";

// The screens join these lists by id; a broken reference would show an empty row.
describe("demo data", () => {
  const requirementIds = new Set(DEMO_REQUIREMENTS.map((r) => r.id));

  it("has unique ids", () => {
    expect(requirementIds.size).toBe(DEMO_REQUIREMENTS.length);
    expect(new Set(DEMO_PROJECTS.map((p) => p.id)).size).toBe(
      DEMO_PROJECTS.length,
    );
  });

  it("puts every drafted requirement in a known group", () => {
    const groupIds = new Set(DEMO_GROUPS.map((g) => g.id));
    for (const requirement of DEMO_REQUIREMENTS) {
      if (requirement.groupId !== null) {
        expect(groupIds).toContain(requirement.groupId);
      }
    }
  });

  it("only points evidence and checklist rows at known requirements", () => {
    for (const row of [...DEMO_EVIDENCE, ...DEMO_CHECKLIST]) {
      expect(requirementIds).toContain(row.requirementId);
    }
  });

  it("shows two passages for a Conflict and none for a Gap", () => {
    for (const row of DEMO_EVIDENCE) {
      if (row.status === "Conflict") expect(row.passages).toHaveLength(2);
      if (row.status === "Gap") expect(row.passages).toHaveLength(0);
    }
  });

  it("quotes old sources only as missing input, never as support (rule 4)", () => {
    const oldSources = new Set(
      DEMO_SOURCES.filter((s) => !s.current).map((s) => s.title),
    );
    for (const row of DEMO_EVIDENCE) {
      if (row.passages.some((p) => oldSources.has(p.source))) {
        expect(row.status).toBe("Missing input");
      }
    }
  });

  it("has one evidence row for every drafted requirement", () => {
    const drafted = DEMO_REQUIREMENTS.filter(
      (r) => r.groupId !== null && !r.notApplicable,
    ).map((r) => r.id);
    expect(DEMO_EVIDENCE.map((row) => row.requirementId).sort()).toEqual(
      drafted.sort(),
    );
  });

  it("agrees with the Beta tender's coverage on the overview", () => {
    const counts = Object.fromEntries(
      evidenceSummary(DEMO_EVIDENCE).map((s) => [s.status, s.count]),
    );
    const coverage = DEMO_PROJECTS[0].coverage;
    expect(counts).toEqual({
      Supported: coverage?.supported,
      Partial: coverage?.partial,
      Conflict: coverage?.conflict,
      Gap: coverage?.gap,
      "Missing input": coverage?.missing_input,
    });
  });

  it("matches the filter counts in the mockup", () => {
    expect(filterCounts(DEMO_PROJECTS)).toEqual({
      all: 6,
      mine: 4,
      waiting_for_review: 1,
      exported: 1,
    });
  });
});
