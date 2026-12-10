import { describe, expect, it } from "vitest";

import { CLAIM_STATES, claimBadge } from "./badge-tones";

describe("claimBadge", () => {
  it("labels each claim state with its exact name (rule 3)", () => {
    expect(CLAIM_STATES.map((state) => claimBadge(state).label)).toEqual([
      "Supported",
      "Partial",
      "Conflict",
      "Gap",
      "Uncertain",
    ]);
  });

  it("gives each state the tone used in the mockups", () => {
    expect(claimBadge("Supported").tone).toBe("success");
    expect(claimBadge("Partial").tone).toBe("warning");
    expect(claimBadge("Conflict").tone).toBe("danger");
    expect(claimBadge("Gap").tone).toBe("gap");
    expect(claimBadge("Uncertain").tone).toBe("warning");
  });
});
