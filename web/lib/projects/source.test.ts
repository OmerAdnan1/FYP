import { describe, expect, it } from "vitest";

import { ApiError, type User } from "../api";

import { DEMO_PROJECTS } from "./demo-data";
import {
  getChecklist,
  getEvidence,
  getProject,
  getRequirements,
  listProjects,
  type Fetcher,
} from "./source";

const me: User = {
  id: "u-author",
  org_id: "org-alpha",
  org_name: "Alpha",
  name: "Alpha Author",
  email: "author@alpha.example",
  role: "author",
};

const draftDocument = {
  id: "doc-1",
  title: "Tender for Beta",
  document_type: "tender_response",
  template_ref: "alpha-tender@v1",
  versions: [
    { id: "v-1", number: 1, state: "returned" },
    { id: "v-2", number: 2, state: "draft" },
  ],
};

const returnedDocument = {
  id: "doc-2",
  title: "Proposal for Gamma",
  document_type: "business_proposal",
  template_ref: "alpha-proposal@v1",
  versions: [{ id: "v-9", number: 1, state: "returned" }],
};

function version(id: string, overrides: object = {}) {
  return {
    id,
    author_id: me.id,
    sections: [
      {
        key: "pricing",
        title: "Pricing",
        source:
          "Fee {{< input monthly_fee >}}, start {{< input start_date >}}.",
      },
    ],
    inputs: { start_date: { value: "2027-02-12" } },
    ...overrides,
  };
}

/** A fake API: answers by path, 404 for anything it doesn't know. */
function fakeApi(responses: Record<string, unknown>): Fetcher {
  return async <T>(path: string): Promise<T> => {
    if (!(path in responses)) {
      throw new ApiError(404, "Not found.");
    }
    return responses[path] as T;
  };
}

const api = fakeApi({
  "/documents": [draftDocument, returnedDocument],
  "/versions/v-2": version("v-2"),
  "/versions/v-9": version("v-9", { author_id: "someone-else" }),
  "/documents/doc-1/coverage": {
    version_id: "v-2",
    head_sha: "abc",
    counts: { conflict: 1, gap: 1, supported: 5 },
    requirements: [
      { requirement_id: "r1", state: "conflict", section_key: "support" },
      { requirement_id: "r2", state: "gap", section_key: "security" },
      { requirement_id: "r3", state: "supported", section_key: "support" },
    ],
  },
  "/versions/v-9/comments": [
    { resolved: false, author_name: "Alpha Reviewer" },
    { resolved: false, author_name: "Alpha Reviewer" },
    { resolved: true, author_name: "Alpha Reviewer" },
  ],
});

describe("listProjects", () => {
  it("maps each real document to a project at its latest version", async () => {
    const { projects } = await listProjects(me, { api, demo: false });
    const [draft, returned] = projects;

    expect(draft).toMatchObject({
      id: "doc-1",
      title: "Tender for Beta",
      documentType: "tender_response",
      stage: "Draft",
      version: { id: "v-2", number: 2, state: "draft" },
      ownedByMe: true,
      demo: false,
    });
    expect(returned).toMatchObject({
      stage: "Draft",
      version: { id: "v-9", number: 1, state: "returned" },
      ownedByMe: false,
      commentCount: 2,
      reviewerName: "Alpha Reviewer",
    });
  });

  it("lists unsupplied inputs, conflicts and gaps as open items", async () => {
    const { projects } = await listProjects(me, { api, demo: false });
    expect(projects[0].openItems.map((item) => item.kind)).toEqual([
      "input",
      "conflict",
      "gap",
    ]);
    expect(projects[0].coverage).toEqual({
      conflict: 1,
      gap: 1,
      supported: 5,
    });
    expect(projects[0].history.map((event) => event.versionId)).toEqual([
      "v-2",
      "v-1",
    ]);
    expect(projects[0].openItems[0]).toMatchObject({
      title: "Monthly fee",
      shortLabel: "monthly fee",
    });
  });

  it("ignores coverage from an older version", async () => {
    const stale = fakeApi({
      "/documents": [draftDocument],
      "/versions/v-2": version("v-2", { inputs: {}, sections: [] }),
      "/documents/doc-1/coverage": {
        version_id: "v-1",
        head_sha: "abc",
        counts: { conflict: 1 },
        requirements: [
          { requirement_id: "r1", state: "conflict", section_key: "x" },
        ],
      },
    });
    const { projects } = await listProjects(me, { api: stale, demo: false });
    expect(projects[0].openItems).toEqual([]);
    expect(projects[0].coverage).toBeNull();
  });

  it("adds the demo projects only when demo data is on", async () => {
    const off = await listProjects(me, { api, demo: false });
    expect(off.projects.some((p) => p.demo)).toBe(false);
    expect(off.demo).toBe(false);

    const on = await listProjects(me, { api, demo: true });
    expect(on.projects).toHaveLength(2 + DEMO_PROJECTS.length);
    expect(on.demo).toBe(true);
  });

  it("passes on errors other than a missing coverage", async () => {
    const broken: Fetcher = async () => {
      throw new ApiError(500, "Server error.");
    };
    await expect(
      listProjects(me, { api: broken, demo: false }),
    ).rejects.toThrow("Server error.");
  });
});

describe("getProject", () => {
  it("finds a real project by its document id", async () => {
    const result = await getProject(me, "doc-1", { api, demo: false });
    expect(result?.data.title).toBe("Tender for Beta");
    expect(result?.demo).toBe(false);
  });

  it("finds a demo project only when demo data is on", async () => {
    const id = DEMO_PROJECTS[0].id;
    expect(await getProject(me, id, { api, demo: false })).toBeNull();
    expect((await getProject(me, id, { api, demo: true }))?.demo).toBe(true);
  });

  it("is null for an unknown id", async () => {
    expect(await getProject(me, "nope", { api, demo: true })).toBeNull();
  });
});

describe("step data with no API yet", () => {
  it("comes from the demo fixtures, marked demo, when demo data is on", async () => {
    expect(
      (await getRequirements(DEMO_PROJECTS[0].id, { demo: true }))?.demo,
    ).toBe(true);
    expect(
      (await getEvidence({ demo: true }))?.data.rows.length,
    ).toBeGreaterThan(0);
    expect(
      (await getChecklist({ demo: true }))?.data.inputs.length,
    ).toBeGreaterThan(0);
  });

  it("is null when demo data is off", async () => {
    expect(
      await getRequirements(DEMO_PROJECTS[0].id, { demo: false }),
    ).toBeNull();
    expect(await getEvidence({ demo: false })).toBeNull();
    expect(await getChecklist({ demo: false })).toBeNull();
  });
});

it("loads a real document's extracted requirements even when demo data is enabled", async () => {
  const api: Fetcher = async <T>(path: string) => {
    expect(path).toBe("/documents/doc-1/requirements");
    return {
      groups: [],
      requirements: [],
      excerpts: [],
      notes: { ignored_instruction_lines: 1 },
      set: { status: "ready" },
    } as T;
  };
  const result = await getRequirements("doc-1", { api, demo: true });
  expect(result?.demo).toBe(false);
  expect(result?.data.notes.ignoredInstructionLines).toBe(1);
});

it("maps skipped sections and the coverage ledger from the API", async () => {
  const api: Fetcher = async <T>() =>
    ({
      groups: [],
      requirements: [],
      excerpts: [],
      notes: {
        ignored_instruction_lines: 0,
        net_added: 3,
        skipped_sections: [
          {
            section_id: "S1",
            clause: "",
            heading: "Copyright",
            page: 1,
            reason: "Looks like boilerplate",
          },
        ],
        coverage: {
          processed: 4,
          no_requirement: 2,
          skipped_boilerplate: 2,
          unreadable: 0,
          failed: 1,
          ocr_pages: 0,
        },
      },
      set: { status: "ready" },
    }) as T;
  const notes = (await getRequirements("doc-1", { api }))?.data.notes;
  expect(notes?.netAdded).toBe(3);
  expect(notes?.skippedSections).toEqual([
    {
      sectionId: "S1",
      clause: "",
      heading: "Copyright",
      page: 1,
      reason: "Looks like boilerplate",
    },
  ]);
  expect(notes?.coverage).toEqual({
    processed: 4,
    noRequirement: 2,
    skippedBoilerplate: 2,
    unreadable: 0,
    failed: 1,
    ocrPages: 0,
  });
});

it("maps corrections, the revision and the original extraction from the API", async () => {
  const row = {
    id: "r-1-1",
    clause: "1.1-1",
    text: "Staff a help desk.",
    kind: "content",
    priority: "must",
    group_id: null,
    origin: "split",
    split_from: "r-1",
    unclear: null,
    kept_as_is: true,
    not_applicable: "Covered elsewhere",
    source: { page: 1, clause: "1.1", bbox: [1, 2, 3, 4] },
  };
  const api: Fetcher = async <T>() =>
    ({
      groups: [],
      requirements: [row],
      original: [{ ...row, id: "r-1", clause: "1.1", origin: "extracted" }],
      excerpts: [],
      notes: {},
      set: { status: "ready", revision: 3 },
    }) as T;
  const data = (await getRequirements("doc-1", { api }))?.data;
  expect(data?.revision).toBe(3);
  expect(data?.requirements[0]).toMatchObject({
    splitFrom: "r-1",
    keptAsIs: true,
    notApplicable: "Covered elsewhere",
    groupId: "ungrouped",
  });
  expect(data?.requirements[0].unclear).toBeUndefined();
  expect(data?.original.map((r) => r.clause)).toEqual(["1.1"]);
});
