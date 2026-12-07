import { describe, expect, it } from "vitest";

import { inputKeysIn, suppliedInput } from "./inputs";

describe("inputKeysIn", () => {
  it("lists each key once, in order of first use", () => {
    expect(
      inputKeysIn([
        "Price {{< input price_per_seat >}} and {{<input setup_fee>}}",
        'Again {{< input price_per_seat >}}; {{< gap "x" >}}',
      ]),
    ).toEqual(["price_per_seat", "setup_fee"]);
  });

  it("ignores keys the API would refuse", () => {
    expect(inputKeysIn(["{{< input Price >}} {{< input 1x >}}"])).toEqual([]);
  });
});

describe("suppliedInput", () => {
  it("is null for a missing, null or empty value", () => {
    const inputs = { a: { value: null }, b: { value: "" }, c: { value: "5" } };

    expect(suppliedInput(inputs, "a")).toBeNull();
    expect(suppliedInput(inputs, "b")).toBeNull();
    expect(suppliedInput(inputs, "missing")).toBeNull();
    expect(suppliedInput(inputs, "c")?.value).toBe("5");
  });
});
