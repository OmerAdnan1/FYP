import { describe, expect, it } from "vitest";

import {
  formatDeadline,
  formatUpdated,
  openItemCountLabels,
  overviewStats,
} from "./format";
import type { OpenItem } from "./types";

// Local times, so the calendar-day rules don't depend on the test machine's time zone.
const now = new Date(2026, 11, 10, 10, 0); // 10 Dec 2026, 10:00

describe("formatUpdated", () => {
  it("counts minutes within the hour", () => {
    expect(
      formatUpdated(new Date(2026, 11, 10, 9, 48).toISOString(), now),
    ).toBe("12 min ago");
    expect(
      formatUpdated(new Date(2026, 11, 10, 9, 59, 40).toISOString(), now),
    ).toBe("Just now");
  });

  it("counts hours earlier the same day", () => {
    expect(formatUpdated(new Date(2026, 11, 10, 7, 0).toISOString(), now)).toBe(
      "3 h ago",
    );
  });

  it("says Yesterday, then days, within a week", () => {
    expect(formatUpdated(new Date(2026, 11, 9, 23, 0).toISOString(), now)).toBe(
      "Yesterday",
    );
    expect(formatUpdated(new Date(2026, 11, 8, 9, 0).toISOString(), now)).toBe(
      "2 days ago",
    );
    expect(formatUpdated(new Date(2026, 11, 4, 9, 0).toISOString(), now)).toBe(
      "6 days ago",
    );
  });

  it("gives the date after a week", () => {
    expect(formatUpdated(new Date(2026, 11, 1, 9, 0).toISOString(), now)).toBe(
      "1 Dec",
    );
    expect(formatUpdated(new Date(2026, 10, 28, 9, 0).toISOString(), now)).toBe(
      "28 Nov",
    );
  });

  it("adds the year for another year", () => {
    expect(formatUpdated(new Date(2025, 10, 28, 9, 0).toISOString(), now)).toBe(
      "28 Nov 2025",
    );
  });

  it("returns null when the time is unknown", () => {
    expect(formatUpdated(null, now)).toBeNull();
  });
});

describe("openItemCountLabels", () => {
  const item = (kind: OpenItem["kind"]): OpenItem => ({
    kind,
    title: kind,
    shortLabel: kind,
  });

  it("counts each kind, in the order inputs, conflicts, gaps", () => {
    expect(
      openItemCountLabels([
        item("gap"),
        item("input"),
        item("conflict"),
        item("input"),
      ]),
    ).toEqual([
      { kind: "input", label: "2 inputs" },
      { kind: "conflict", label: "1 conflict" },
      { kind: "gap", label: "1 gap" },
    ]);
  });

  it("leaves out kinds with none", () => {
    expect(openItemCountLabels([item("gap"), item("gap")])).toEqual([
      { kind: "gap", label: "2 gaps" },
    ]);
    expect(openItemCountLabels([])).toEqual([]);
  });
});

describe("formatDeadline", () => {
  it("gives the day, month, year and time", () => {
    expect(formatDeadline(new Date(2027, 0, 15, 12, 0).toISOString())).toBe(
      "15 Jan 2027, 12:00",
    );
  });
});

describe("overviewStats", () => {
  it("counts requirements, what was checked, and sources", () => {
    expect(
      overviewStats(
        {
          supported: 10,
          partial: 1,
          conflict: 1,
          gap: 1,
          missing_input: 2,
          not_applicable: 2,
        },
        6,
      ),
    ).toEqual([
      { label: "Requirements", value: 17, note: "2 not applicable" },
      {
        label: "Requirements checked",
        value: 15,
        note: "10 supported, 1 partial, 1 conflict, 1 gap, 2 missing input",
      },
      { label: "Sources used", value: 6, note: "All from your knowledge base" },
    ]);
  });

  it("leaves out sources when unknown and empty notes when nothing applies", () => {
    expect(overviewStats({ supported: 3 }, null)).toEqual([
      { label: "Requirements", value: 3, note: "All applicable" },
      { label: "Requirements checked", value: 3, note: "3 supported" },
    ]);
  });

  it("is empty before a draft was generated", () => {
    expect(overviewStats(null, null)).toEqual([]);
  });
});
