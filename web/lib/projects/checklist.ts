/*
 * The Checklist step (mockup p7): a person confirms what the response must contain and
 * gives the values only they know. Nothing is decided for them (rule 9), a Gap is
 * never confirmed away (rule 3), and inputs start empty (rule 4).
 */

import type { ChecklistItem, InputField } from "./types";

/** A person's decision on one item: a tick, or for a Conflict the value they picked. */
export type Decision = { confirmed?: boolean; choice?: string };
export type Decisions = Record<string, Decision>;

/** Ticked to start with: only what the evidence supports. */
export function initialDecisions(items: ChecklistItem[]): Decisions {
  const decisions: Decisions = {};
  for (const item of items) {
    if (item.status === "Supported") {
      decisions[item.requirementId] = { confirmed: true };
    }
  }
  return decisions;
}

/** True when the item won't show as open in the draft. */
export function isResolved(
  item: ChecklistItem,
  decision: Decision | undefined,
): boolean {
  switch (item.status) {
    case "Supported":
    case "Partial":
      return decision?.confirmed === true;
    case "Conflict":
      return Boolean(
        decision?.choice && item.choices?.includes(decision.choice),
      );
    case "Gap":
    case "Missing input":
      // A Gap stays missing until real evidence exists; inputs are filled below.
      return false;
  }
}

/** Every input empty: values come only from a person. */
export function emptyInputValues(fields: InputField[]): Record<string, string> {
  return Object.fromEntries(fields.map((field) => [field.key, ""]));
}

export function checklistCounts(
  items: ChecklistItem[],
  decisions: Decisions,
  inputValues: Record<string, string>,
): { confirmed: number; total: number; openItems: number } {
  const confirmed = items.filter((item) =>
    isResolved(item, decisions[item.requirementId]),
  ).length;
  const emptyInputs = Object.values(inputValues).filter(
    (value) => !value.trim(),
  ).length;
  return {
    confirmed,
    total: items.length,
    openItems: items.length - confirmed + emptyInputs,
  };
}

/** The footer's note next to "Build the draft". */
export function openItemsHint(openItems: number): string {
  if (openItems === 0) {
    return "Nothing open: the draft starts clean";
  }
  return `${openItems} open item${openItems === 1 ? "" : "s"} will show in the draft`;
}

/** Given values need a note on where they came from (rule 4); none given needs none. */
export function validateInputs(
  inputValues: Record<string, string>,
  sourceNote: string,
): string | null {
  const anyGiven = Object.values(inputValues).some((value) => value.trim());
  if (anyGiven && !sourceNote.trim()) {
    return "Say where these values came from, for example who agreed them and when.";
  }
  return null;
}
