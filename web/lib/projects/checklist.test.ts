import { describe, expect, it } from "vitest";

import {
  checklistCounts,
  emptyInputValues,
  initialDecisions,
  isResolved,
  openItemsHint,
  validateInputs,
} from "./checklist";
import type { ChecklistItem, InputField } from "./types";

function item(
  id: string,
  status: ChecklistItem["status"],
  choices?: string[],
): ChecklistItem {
  return { requirementId: id, text: id, note: "", status, choices };
}

const items = [
  item("s", "Supported"),
  item("p", "Partial"),
  item("c", "Conflict", ["99.9%", "99.5%"]),
  item("g", "Gap"),
];

const fields: InputField[] = [
  { key: "monthly_fee", label: "Monthly fee", kind: "price" },
  { key: "start_date", label: "Start date", kind: "date" },
];

describe("initialDecisions", () => {
  it("ticks only what the evidence supports", () => {
    expect(initialDecisions(items)).toEqual({ s: { confirmed: true } });
  });
});

describe("isResolved", () => {
  it("needs a tick for Supported and Partial, and a pick for a Conflict", () => {
    expect(isResolved(items[0], { confirmed: true })).toBe(true);
    expect(isResolved(items[1], undefined)).toBe(false);
    expect(isResolved(items[1], { confirmed: true })).toBe(true);
    expect(isResolved(items[2], { confirmed: true })).toBe(false);
    expect(isResolved(items[2], { choice: "99.5%" })).toBe(true);
  });

  it("never resolves a Gap: it stays missing in the draft (rule 3)", () => {
    expect(isResolved(items[3], { confirmed: true })).toBe(false);
  });

  it("refuses a pick that isn't one of the sources' values", () => {
    expect(isResolved(items[2], { choice: "100%" })).toBe(false);
  });
});

describe("emptyInputValues", () => {
  it("starts every input empty: nothing is guessed (rule 4)", () => {
    expect(emptyInputValues(fields)).toEqual({
      monthly_fee: "",
      start_date: "",
    });
  });
});

describe("checklistCounts", () => {
  it("counts confirmed items and everything left open, inputs included", () => {
    const decisions = { ...initialDecisions(items), p: { confirmed: true } };
    expect(
      checklistCounts(items, decisions, { monthly_fee: "", start_date: "" }),
    ).toEqual({ confirmed: 2, total: 4, openItems: 4 });
    expect(
      checklistCounts(
        items,
        { ...decisions, c: { choice: "99.9%" } },
        { monthly_fee: "USD 30", start_date: " " },
      ),
    ).toEqual({ confirmed: 3, total: 4, openItems: 2 });
  });
});

describe("openItemsHint", () => {
  it("says how many open items the draft will show", () => {
    expect(openItemsHint(3)).toBe("3 open items will show in the draft");
    expect(openItemsHint(1)).toBe("1 open item will show in the draft");
    expect(openItemsHint(0)).toBe("Nothing open: the draft starts clean");
  });
});

describe("validateInputs", () => {
  it("allows leaving every input for the draft", () => {
    expect(validateInputs({ monthly_fee: "", start_date: "" }, "")).toBeNull();
  });

  it("needs a note on where given values came from", () => {
    expect(validateInputs({ monthly_fee: "USD 30", start_date: "" }, " ")).toBe(
      "Say where these values came from, for example who agreed them and when.",
    );
    expect(
      validateInputs(
        { monthly_fee: "USD 30", start_date: "" },
        "Agreed with finance, 8 Dec",
      ),
    ).toBeNull();
  });
});
