import { describe, expect, it } from "vitest";

import {
  afterTemplateHref,
  DOCUMENT_TYPE_OPTIONS,
  LOOKS,
  lookLabel,
  looksFor,
} from "./templates";

describe("lookLabel", () => {
  it("names a known look", () => {
    expect(lookLabel("alpha-tender@v1")).toBe("Alpha tender response v1");
    expect(lookLabel("starter@v1")).toBe("Starter v1");
  });

  it("falls back to the ref for an unknown look", () => {
    expect(lookLabel("gamma-brand@v3")).toBe("gamma-brand v3");
  });
});

describe("looksFor", () => {
  it("offers Alpha's tender look only for tender responses", () => {
    expect(looksFor("tender_response").map((l) => l.ref)).toEqual([
      "alpha-tender@v1",
      "starter@v1",
    ]);
    expect(looksFor("business_proposal").map((l) => l.ref)).toEqual([
      "starter@v1",
    ]);
  });
});

describe("the outlines", () => {
  it("fills a tender's requirement sections from the RFP, and a proposal's never", () => {
    const sections = (id: string) =>
      DOCUMENT_TYPE_OPTIONS.find((option) => option.id === id)?.sections ?? [];
    expect(sections("tender_response").some((s) => s.fromRequirements)).toBe(
      true,
    );
    expect(sections("business_proposal").some((s) => s.fromRequirements)).toBe(
      false,
    );
  });

  it("has a look for every document type", () => {
    for (const option of DOCUMENT_TYPE_OPTIONS) {
      expect(looksFor(option.id).length).toBeGreaterThan(0);
    }
    expect(LOOKS.length).toBeGreaterThan(0);
  });
});

describe("afterTemplateHref", () => {
  it("reads the RFP for a tender and goes straight to evidence for a proposal", () => {
    expect(afterTemplateHref("p1", "tender_response")).toBe(
      "/projects/p1/requirements",
    );
    expect(afterTemplateHref("p1", "business_proposal")).toBe(
      "/projects/p1/evidence",
    );
  });
});
