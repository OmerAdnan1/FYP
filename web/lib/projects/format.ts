/* Words and numbers the projects screens show, kept here so they can be tested. */

import type { OpenItem } from "./types";

const MINUTE = 60_000;
const DAY = 24 * 60 * MINUTE;

/**
 * "Just now", "12 min ago", "3 h ago", "Yesterday", "2 days ago", then "1 Dec"
 * ("28 Nov 2025" in another year). Null when the time is unknown.
 */
export function formatUpdated(
  iso: string | null,
  now: Date = new Date(),
): string | null {
  if (!iso) {
    return null;
  }
  const then = new Date(iso);
  const minutes = Math.floor((now.getTime() - then.getTime()) / MINUTE);
  if (minutes < 1) {
    return "Just now";
  }
  if (minutes < 60) {
    return `${minutes} min ago`;
  }
  const days = calendarDaysBetween(then, now);
  if (days === 0) {
    return `${Math.floor(minutes / 60)} h ago`;
  }
  if (days === 1) {
    return "Yesterday";
  }
  if (days < 7) {
    return `${days} days ago`;
  }
  return then.toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: then.getFullYear() === now.getFullYear() ? undefined : "numeric",
  });
}

/** Whole days between the two dates' calendar days, in local time. */
function calendarDaysBetween(earlier: Date, later: Date): number {
  const start = new Date(
    earlier.getFullYear(),
    earlier.getMonth(),
    earlier.getDate(),
  );
  const end = new Date(later.getFullYear(), later.getMonth(), later.getDate());
  // Rounded: a day with a clock change is 23 or 25 hours long.
  return Math.round((end.getTime() - start.getTime()) / DAY);
}

const KINDS: OpenItem["kind"][] = ["input", "conflict", "gap"];

/** "2 inputs", "1 conflict", "1 gap": one label per kind that has items. */
export function openItemCountLabels(
  items: OpenItem[],
): { kind: OpenItem["kind"]; label: string }[] {
  const labels: { kind: OpenItem["kind"]; label: string }[] = [];
  for (const kind of KINDS) {
    const count = items.filter((item) => item.kind === kind).length;
    if (count > 0) {
      labels.push({ kind, label: `${count} ${kind}${count === 1 ? "" : "s"}` });
    }
  }
  return labels;
}
