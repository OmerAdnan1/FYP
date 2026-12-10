/*
 * A person's corrections to the extracted requirements (mockup p5). Each function
 * returns a new list and never changes the one it was given, so the first extraction
 * is always kept ("Show original"). The later requirements backend should follow
 * the same rules.
 */

import type { Priority, Requirement, RequirementGroup } from "./types";

/** A correction that can't be made, with a message to show the person. */
export class RequirementEditError extends Error {}

function fail(message: string): never {
  throw new RequirementEditError(message);
}

function cleanText(text: string): string {
  const trimmed = text.trim();
  return trimmed || fail("A requirement needs text.");
}

function update(
  list: Requirement[],
  id: string,
  change: (requirement: Requirement) => Requirement,
): Requirement[] {
  return list.map((requirement) =>
    requirement.id === id ? change(requirement) : requirement,
  );
}

export function editRequirement(
  list: Requirement[],
  id: string,
  text: string,
): Requirement[] {
  const clean = cleanText(text);
  return update(list, id, (r) => ({
    ...r,
    text: clean,
    // Split and added requirements keep saying so; an extracted one is now edited.
    origin: r.origin === "extracted" ? "edited" : r.origin,
  }));
}

/** "4.2(b)" becomes "4.2(b)-1", "4.2(b)-2", … in the same place in the list. */
export function splitRequirement(
  list: Requirement[],
  id: string,
  parts: string[],
): Requirement[] {
  const texts = parts.map((part) => part.trim());
  if (texts.length < 2 || texts.some((text) => !text)) {
    fail("Split into at least two parts, each with text.");
  }
  return list.flatMap((r) =>
    r.id !== id
      ? [r]
      : texts.map((text, index) => ({
          ...r,
          id: `${r.id}-${index + 1}`,
          clause: `${r.clause}-${index + 1}`,
          text,
          origin: "split" as const,
          splitFrom: r.clause,
        })),
  );
}

/** Joins `otherId` into `keepId`: one requirement, both texts, both clauses. */
export function mergeRequirements(
  list: Requirement[],
  keepId: string,
  otherId: string,
): Requirement[] {
  const other = list.find((r) => r.id === otherId);
  if (keepId === otherId || !other) {
    fail("Pick another requirement to merge with.");
  }
  return update(list, keepId, (r) => ({
    ...r,
    clause: `${r.clause} + ${other.clause}`,
    text: `${r.text} ${other.text}`,
    origin: "edited",
  })).filter((r) => r.id !== otherId);
}

export function markNotApplicable(
  list: Requirement[],
  id: string,
  reason: string,
): Requirement[] {
  const clean = reason.trim() || fail("Say why it doesn't apply.");
  return update(list, id, (r) => ({ ...r, notApplicable: clean }));
}

export function restoreApplicable(
  list: Requirement[],
  id: string,
): Requirement[] {
  return update(list, id, (r) => ({ ...r, notApplicable: undefined }));
}

export function moveToGroup(
  list: Requirement[],
  groups: RequirementGroup[],
  id: string,
  groupId: string,
): Requirement[] {
  if (!groups.some((group) => group.id === groupId)) {
    fail("Pick a group.");
  }
  return update(list, id, (r) => ({ ...r, groupId }));
}

/** A person checked an unclear requirement and kept it: it stays marked unclear. */
export function keepAsIs(list: Requirement[], id: string): Requirement[] {
  return update(list, id, (r) => ({ ...r, keptAsIs: true }));
}

export function renameGroup(
  groups: RequirementGroup[],
  id: string,
  name: string,
): RequirementGroup[] {
  const clean = name.trim() || fail("A group needs a name.");
  const taken = groups.some(
    (group) =>
      group.id !== id && group.name.toLowerCase() === clean.toLowerCase(),
  );
  if (taken) {
    fail("Another group already has that name.");
  }
  return groups.map((group) =>
    group.id === id ? { ...group, name: clean } : group,
  );
}

export type NewRequirement = {
  text: string;
  groupId: string;
  priority: Priority;
};

/** A requirement a person adds: no RFP clause, numbered "Added 1", "Added 2", … */
export function addRequirement(
  list: Requirement[],
  groups: RequirementGroup[],
  { text, groupId, priority }: NewRequirement,
): Requirement[] {
  const clean = cleanText(text);
  if (!groups.some((group) => group.id === groupId)) {
    fail("Pick a group.");
  }
  const number = list.filter((r) => r.origin === "added").length + 1;
  return [
    ...list,
    {
      id: `added-${number}`,
      clause: `Added ${number}`,
      text: clean,
      kind: "content",
      priority,
      groupId,
      origin: "added",
      source: null,
    },
  ];
}

/** Drafted when it has a group and still applies; otherwise listed as not drafted. */
function isDrafted(r: Requirement): boolean {
  return r.groupId !== null && !r.notApplicable;
}

export function groupRequirements(
  list: Requirement[],
  groups: RequirementGroup[],
): {
  drafted: { group: RequirementGroup; requirements: Requirement[] }[];
  notDrafted: Requirement[];
} {
  const drafted = groups
    .map((group) => ({
      group,
      requirements: list.filter((r) => isDrafted(r) && r.groupId === group.id),
    }))
    .filter((entry) => entry.requirements.length > 0);
  return { drafted, notDrafted: list.filter((r) => !isDrafted(r)) };
}

export function requirementSummary(
  list: Requirement[],
  groups: RequirementGroup[],
) {
  const unclear = list.filter((r) => r.unclear && isDrafted(r));
  return {
    total: list.length,
    groups: groupRequirements(list, groups).drafted.length,
    unclearToCheck: unclear.filter((r) => !r.keptAsIs).length,
    unclearKept: unclear.filter((r) => r.keptAsIs).length,
    notDrafted: list.filter((r) => !isDrafted(r)).length,
  };
}

/** The footer's note next to "Find our evidence", or undefined when nothing is unclear. */
export function unclearHint(
  summary: ReturnType<typeof requirementSummary>,
): string | undefined {
  const plural = (n: number) => (n === 1 ? "" : "s");
  if (summary.unclearToCheck > 0) {
    return `${summary.unclearToCheck} unclear requirement${plural(summary.unclearToCheck)} still to check`;
  }
  if (summary.unclearKept > 0) {
    return `${summary.unclearKept} unclear requirement${plural(summary.unclearKept)} left as is`;
  }
  return undefined;
}
