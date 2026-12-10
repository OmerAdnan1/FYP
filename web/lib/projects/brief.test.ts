import { describe, expect, it } from "vitest";

import {
  checkRfpFile,
  MAX_RFP_BYTES,
  suggestProjectName,
  validateBrief,
  type Brief,
} from "./brief";

const valid: Brief = {
  need: "A tender response to Beta for managed IT support.",
  counterpart: "Beta",
  deadline: "2027-01-15T12:00",
  projectName: "Tender response for Beta",
  file: { name: "beta-rfp.pdf", size: 1_000_000 },
};

describe("validateBrief", () => {
  it("accepts a complete brief", () => {
    expect(validateBrief(valid)).toEqual({});
  });

  it("needs the need, the counterpart and a project name", () => {
    expect(
      validateBrief({
        ...valid,
        need: "  ",
        counterpart: "",
        projectName: " ",
      }),
    ).toEqual({
      need: "Say what you need.",
      counterpart: "Name who the document is for.",
      projectName: "Give the project a name.",
    });
  });

  it("allows no deadline and no file, but checks them when given", () => {
    expect(validateBrief({ ...valid, deadline: "", file: null })).toEqual({});
    expect(validateBrief({ ...valid, deadline: "next week" })).toEqual({
      deadline: "Enter a date and time.",
    });
  });

  it("limits the need to 2,000 characters", () => {
    expect(validateBrief({ ...valid, need: "x".repeat(2001) }).need).toBe(
      "Keep it under 2,000 characters.",
    );
  });

  it("reports a file problem under file", () => {
    expect(
      validateBrief({ ...valid, file: { name: "rfp.xlsx", size: 10 } }).file,
    ).toBe("Upload a PDF or Word file.");
  });
});

describe("checkRfpFile", () => {
  it("accepts PDF and Word up to 50 MB", () => {
    expect(checkRfpFile({ name: "RFP.PDF", size: MAX_RFP_BYTES })).toBeNull();
    expect(checkRfpFile({ name: "rfp.docx", size: 10 })).toBeNull();
  });

  it("refuses other types, empty files and files over 50 MB", () => {
    expect(checkRfpFile({ name: "rfp.doc", size: 10 })).toBe(
      "Upload a PDF or Word file.",
    );
    expect(checkRfpFile({ name: "rfp.pdf", size: 0 })).toBe(
      "The file is empty.",
    );
    expect(checkRfpFile({ name: "rfp.pdf", size: MAX_RFP_BYTES + 1 })).toBe(
      "The file is larger than 50 MB.",
    );
  });
});

describe("suggestProjectName", () => {
  it("names a tender response after the counterpart", () => {
    expect(suggestProjectName(" Beta ")).toBe("Tender response for Beta");
  });

  it("suggests nothing without a counterpart", () => {
    expect(suggestProjectName("")).toBe("");
  });
});
