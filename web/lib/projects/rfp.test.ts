import { describe, expect, it } from "vitest";

import {
  includeSection,
  rfpPageUrl,
  saveCorrection,
  uploadRfp,
  type Call,
} from "./rfp";

const noWait = { sleep: async () => {} };

/** A fake API that records each call and finishes the Job on the second check. */
function fakeApi() {
  const calls: { path: string; method: string; body: unknown }[] = [];
  let checks = 0;
  const call: Call = async <T>(path: string, init: RequestInit = {}) => {
    calls.push({ path, method: init.method ?? "GET", body: init.body });
    if (path.startsWith("/jobs/")) {
      checks += 1;
      return {
        id: "job-1",
        kind: "extract_requirements",
        state: checks < 2 ? "running" : "succeeded",
        attempts: 1,
        error_code: null,
        result: null,
      } as T;
    }
    return { id: "job-1", state: "queued" } as T;
  };
  return { calls, call };
}

describe("uploadRfp", () => {
  it("sends the file to the document and waits for the extraction Job", async () => {
    const { calls, call } = fakeApi();
    const file = new File(["%PDF-1.7"], "beta.pdf", {
      type: "application/pdf",
    });

    const job = await uploadRfp("doc-1", file, { call, ...noWait });

    expect(job.state).toBe("succeeded");
    expect(calls[0].path).toBe("/documents/doc-1/rfp");
    expect(calls[0].method).toBe("POST");
    expect((calls[0].body as FormData).get("file")).toBeInstanceOf(File);
    expect(calls.filter((c) => c.path === "/jobs/job-1")).toHaveLength(2);
  });
});

describe("includeSection", () => {
  it("asks for one skipped section and waits for its Job", async () => {
    const { calls, call } = fakeApi();

    const job = await includeSection("doc-1", "S1", { call, ...noWait });

    expect(job.state).toBe("succeeded");
    expect(calls[0]).toMatchObject({
      path: "/documents/doc-1/rfp/sections/S1/include",
      method: "POST",
    });
  });
});

describe("rfpPageUrl", () => {
  it("points at the page and boxes the clause", () => {
    expect(rfpPageUrl("doc 1", { page: 2, bbox: [72, 100.5, 400, 130] })).toBe(
      "http://localhost:8000/documents/doc%201/rfp/pages/2?box=72,100.5,400,130",
    );
  });

  it("is null for a Word RFP or a requirement added by hand", () => {
    expect(rfpPageUrl("doc-1", { page: null, bbox: null })).toBeNull();
    expect(rfpPageUrl("doc-1", null)).toBeNull();
  });
});

describe("saveCorrection", () => {
  it("posts the change with the revision it was based on", async () => {
    const { calls, call } = fakeApi();
    await saveCorrection(
      "doc-1",
      4,
      { action: "split", id: "r-1", parts: ["One.", "Two."] },
      { call },
    );
    expect(calls[0].path).toBe("/documents/doc-1/requirements/corrections");
    expect(calls[0].method).toBe("POST");
    expect(JSON.parse(calls[0].body as string)).toEqual({
      expected_revision: 4,
      action: "split",
      id: "r-1",
      parts: ["One.", "Two."],
    });
  });
});
