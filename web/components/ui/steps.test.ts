import { describe, expect, it } from "vitest";

import { stepStatuses } from "./steps";

describe("stepStatuses", () => {
  it("marks steps before the current one done and the rest upcoming", () => {
    expect(stepStatuses(5, 2)).toEqual([
      "done",
      "done",
      "current",
      "upcoming",
      "upcoming",
    ]);
  });

  it("has every step upcoming but the first at the start", () => {
    expect(stepStatuses(3, 0)).toEqual(["current", "upcoming", "upcoming"]);
  });

  it("marks every step done when the current index is past the end", () => {
    expect(stepStatuses(3, 3)).toEqual(["done", "done", "done"]);
  });

  it("clamps an index outside the steps instead of failing", () => {
    expect(stepStatuses(2, -1)).toEqual(["current", "upcoming"]);
    expect(stepStatuses(2, 9)).toEqual(["done", "done"]);
  });
});
