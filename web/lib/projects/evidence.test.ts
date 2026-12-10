import { describe, expect, it } from "vitest";

import {
  countSourceUses,
  EVIDENCE_STATUSES,
  evidenceBadge,
  evidenceSummary,
  pairWithRequirements,
} from "./evidence";
import type { EvidenceRow, Requirement } from "./types";

function row(
  requirementId: string,
  status: EvidenceRow["status"],
  sources: string[] = [],
): EvidenceRow {
  return {
    requirementId,
    status,
    passages: sources.map((source) => ({
      quote: "…",
      source,
      location: "page 1",
    })),
  };
}

describe("evidenceBadge", () => {
  it("uses the exact claim-state names (rule 3) and Missing input", () => {
    expect(EVIDENCE_STATUSES.map((s) => evidenceBadge(s).label)).toEqual([
      "Supported",
      "Partial",
      "Conflict",
      "Gap",
      "Missing input",
    ]);
  });

  it("gives Missing input its own tone", () => {
    expect(evidenceBadge("Missing input").tone).toBe("brand");
    expect(evidenceBadge("Conflict").tone).toBe("danger");
  });
});

describe("evidenceSummary", () => {
  it("counts each status, in the fixed order, with its share", () => {
    const rows = [
      row("1", "Supported"),
      row("2", "Supported"),
      row("3", "Conflict"),
      row("4", "Missing input"),
    ];
    expect(evidenceSummary(rows)).toEqual([
      { status: "Supported", count: 2, share: 0.5 },
      { status: "Partial", count: 0, share: 0 },
      { status: "Conflict", count: 1, share: 0.25 },
      { status: "Gap", count: 0, share: 0 },
      { status: "Missing input", count: 1, share: 0.25 },
    ]);
  });

  it("has no shares for no rows", () => {
    expect(evidenceSummary([]).every((s) => s.share === 0)).toBe(true);
  });
});

describe("countSourceUses", () => {
  it("counts each requirement a source backs once", () => {
    const rows = [
      row("1", "Supported", ["SLA"]),
      row("2", "Conflict", ["SLA", "Case study"]),
      row("3", "Supported", ["SLA", "SLA"]),
    ];
    expect(countSourceUses(rows)).toEqual(
      new Map([
        ["SLA", 3],
        ["Case study", 1],
      ]),
    );
  });
});

describe("pairWithRequirements", () => {
  const requirement = (id: string) =>
    ({ id, clause: id, text: id }) as Requirement;

  it("follows the requirements' order and skips rows for unknown ones", () => {
    const pairs = pairWithRequirements(
      [row("b", "Gap"), row("x", "Gap"), row("a", "Supported")],
      [requirement("a"), requirement("b")],
    );
    expect(pairs.map((p) => [p.requirement.id, p.row.status])).toEqual([
      ["a", "Supported"],
      ["b", "Gap"],
    ]);
  });
});
