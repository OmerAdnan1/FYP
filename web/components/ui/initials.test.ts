import { describe, expect, it } from "vitest";

import { initials } from "./initials";

describe("initials", () => {
  it("takes the first letter of the first and last names", () => {
    expect(initials("Alpha Author")).toBe("AA");
    expect(initials("Sara Ahmed Raza")).toBe("SR");
  });

  it("uses one letter for a single name and ignores extra spaces", () => {
    expect(initials("  reviewer  ")).toBe("R");
  });

  it("returns a question mark for an empty name", () => {
    expect(initials("   ")).toBe("?");
  });
});
