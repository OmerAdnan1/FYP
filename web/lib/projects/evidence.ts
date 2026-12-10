/* The Evidence step's counts and labels (mockup p6). */

import { claimBadge, type BadgeTone } from "../../components/ui/badge-tones";
import type { EvidenceRow, EvidenceStatus, Requirement } from "./types";

/** In the order the summary and the bar show them. */
export const EVIDENCE_STATUSES: EvidenceStatus[] = [
  "Supported",
  "Partial",
  "Conflict",
  "Gap",
  "Missing input",
];

/** A status badge: the exact claim-state name (rule 3), or "Missing input" (rule 4). */
export function evidenceBadge(status: EvidenceStatus): {
  label: EvidenceStatus;
  tone: BadgeTone;
} {
  return {
    label: status,
    tone: status === "Missing input" ? "brand" : claimBadge(status).tone,
  };
}

/** How many rows have each status, and their share of all rows (for the bar). */
export function evidenceSummary(
  rows: EvidenceRow[],
): { status: EvidenceStatus; count: number; share: number }[] {
  return EVIDENCE_STATUSES.map((status) => {
    const count = rows.filter((row) => row.status === status).length;
    return { status, count, share: rows.length ? count / rows.length : 0 };
  });
}

/** How many requirements each source is quoted for (once per requirement). */
export function countSourceUses(rows: EvidenceRow[]): Map<string, number> {
  const uses = new Map<string, number>();
  for (const row of rows) {
    for (const source of new Set(row.passages.map((p) => p.source))) {
      uses.set(source, (uses.get(source) ?? 0) + 1);
    }
  }
  return uses;
}

/** Each row with its requirement, in the requirements' order; unknown ids are skipped. */
export function pairWithRequirements(
  rows: EvidenceRow[],
  requirements: Requirement[],
): { requirement: Requirement; row: EvidenceRow }[] {
  return requirements.flatMap((requirement) => {
    const row = rows.find((r) => r.requirementId === requirement.id);
    return row ? [{ requirement, row }] : [];
  });
}
