/** Helpers for Generate (M7): when it is offered, and how its coverage is shown. */

type SectionSource = { source: string };

/**
 * True when no section has anything but headings: a new document's start. The API uses the
 * same rule and refuses Generate (409) otherwise, so a person's work is never overwritten.
 */
export function isEmptyDraft(sections: SectionSource[]): boolean {
  return sections.every((section) =>
    section.source
      .split("\n")
      .every((line) => line.trim() === "" || line.trimStart().startsWith("#")),
  );
}

/** Coverage states in words (never colour alone), worst first. */
const STATE_NAMES: [string, string][] = [
  ["conflict", "Conflict"],
  ["gap", "Gap"],
  ["missing_input", "Missing input"],
  ["partial", "Partial"],
  ["supported", "Supported"],
  ["not_applicable", "Not applicable"],
];

/** One line per coverage state that has requirements, e.g. "Gap: 2". */
export function coverageLines(counts: Record<string, number>): string[] {
  return STATE_NAMES.filter(([state]) => (counts[state] ?? 0) > 0).map(
    ([state, name]) => `${name}: ${counts[state]}`,
  );
}
