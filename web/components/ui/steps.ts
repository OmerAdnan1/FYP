export type StepStatus = "done" | "current" | "upcoming";

/**
 * The status of each of `count` steps when the work is at `currentIndex` (0-based).
 * An index at or past the end means every step is done (an exported project).
 * Used by the stepper and by the stage bar in the projects list.
 */
export function stepStatuses(
  count: number,
  currentIndex: number,
): StepStatus[] {
  const current = Math.max(0, currentIndex);
  const statuses: StepStatus[] = [];
  for (let index = 0; index < count; index++) {
    if (index < current) {
      statuses.push("done");
    } else if (index === current) {
      statuses.push("current");
    } else {
      statuses.push("upcoming");
    }
  }
  return statuses;
}
