import { describe, expect, it } from "vitest";

import {
  filterCounts,
  filterProjects,
  nextStepSentence,
  nextStepTitle,
  openItemsBadge,
  progressIndex,
  resumeProject,
  stageFromVersionState,
  stageLabel,
  stepHref,
  stepPath,
} from "./stages";
import type { OpenItem, Project } from "./types";

function makeProject(overrides: Partial<Project> = {}): Project {
  return {
    id: "p1",
    title: "Tender response for Beta",
    subtitle: "",
    documentType: "tender_response",
    counterpart: "Beta",
    deadline: null,
    templateRef: "alpha-tender@v1",
    stage: "Draft",
    finished: false,
    version: { number: 2, state: "draft" },
    updatedAt: "2026-12-10T10:00:00Z",
    ownedByMe: true,
    hasRfp: true,
    openItems: [],
    unclearCount: 0,
    commentCount: 0,
    reviewerName: null,
    history: [],
    coverage: null,
    sourceCount: null,
    demo: true,
    ...overrides,
  };
}

const price: OpenItem = {
  kind: "input",
  title: "Price per seat",
  shortLabel: "price",
};
const startDate: OpenItem = {
  kind: "input",
  title: "Service start date",
  shortLabel: "start date",
};
const uptime: OpenItem = {
  kind: "conflict",
  title: "Uptime",
  shortLabel: "uptime",
};
const iso: OpenItem = { kind: "gap", title: "ISO 27001", shortLabel: "ISO" };

describe("stageFromVersionState", () => {
  it("puts drafts and returned versions back at Draft", () => {
    expect(stageFromVersionState("draft")).toBe("Draft");
    expect(stageFromVersionState("returned")).toBe("Draft");
  });

  it("puts submitted versions at Review and approved ones at Export", () => {
    expect(stageFromVersionState("submitted")).toBe("Review");
    expect(stageFromVersionState("approved")).toBe("Export");
  });
});

describe("progressIndex", () => {
  it("is the index of the stage", () => {
    expect(progressIndex(makeProject({ stage: "Brief" }))).toBe(0);
    expect(progressIndex(makeProject({ stage: "Draft" }))).toBe(5);
  });

  it("is past the last stage once the project is finished", () => {
    expect(
      progressIndex(makeProject({ stage: "Export", finished: true })),
    ).toBe(8);
  });
});

describe("stageLabel", () => {
  it("names the version state and number once a version exists", () => {
    expect(stageLabel(makeProject())).toBe("Draft · v2");
    expect(
      stageLabel(makeProject({ version: { number: 3, state: "submitted" } })),
    ).toBe("In review · v3");
    expect(
      stageLabel(makeProject({ version: { number: 1, state: "returned" } })),
    ).toBe("Returned · v1");
  });

  it("says Exported for a finished project", () => {
    expect(
      stageLabel(
        makeProject({
          finished: true,
          stage: "Export",
          version: { number: 2, state: "approved" },
        }),
      ),
    ).toBe("Exported · v2");
  });

  it("is the stage name before there is a version", () => {
    expect(
      stageLabel(makeProject({ stage: "Requirements", version: null })),
    ).toBe("Requirements");
  });
});

describe("openItemsBadge", () => {
  it("counts open items in a draft", () => {
    expect(
      openItemsBadge(makeProject({ openItems: [price, uptime, iso] })),
    ).toEqual({ label: "3 open", tone: "danger" });
  });

  it("says nothing is open for a clean draft", () => {
    expect(openItemsBadge(makeProject())).toEqual({
      label: "Nothing open",
      tone: "success",
    });
  });

  it("names the reviewer while a version is in review", () => {
    expect(
      openItemsBadge(
        makeProject({
          version: { number: 3, state: "submitted" },
          reviewerName: "Alpha Reviewer",
        }),
      ),
    ).toEqual({ label: "With Alpha Reviewer", tone: "neutral" });
    expect(
      openItemsBadge(
        makeProject({ version: { number: 3, state: "submitted" } }),
      ).label,
    ).toBe("With the reviewer");
  });

  it("counts comments on a returned version", () => {
    expect(
      openItemsBadge(
        makeProject({
          version: { number: 1, state: "returned" },
          commentCount: 1,
        }),
      ),
    ).toEqual({ label: "1 comment", tone: "warning" });
  });

  it("asks for the RFP and counts unclear requirements before drafting", () => {
    expect(
      openItemsBadge(
        makeProject({ stage: "Brief", version: null, hasRfp: false }),
      ),
    ).toEqual({ label: "Upload RFP", tone: "neutral" });
    expect(
      openItemsBadge(
        makeProject({ stage: "Requirements", version: null, unclearCount: 3 }),
      ),
    ).toEqual({ label: "3 unclear", tone: "warning" });
  });

  it("says Done for a finished project", () => {
    expect(openItemsBadge(makeProject({ finished: true }))).toEqual({
      label: "Done",
      tone: "success",
    });
  });
});

describe("filterProjects", () => {
  const mine = makeProject({ id: "mine" });
  const others = makeProject({ id: "others", ownedByMe: false });
  const inReview = makeProject({
    id: "review",
    version: { number: 1, state: "submitted" },
  });
  const exported = makeProject({ id: "done", finished: true });
  const all = [mine, others, inReview, exported];

  it("filters by owner, review and export", () => {
    expect(filterProjects(all, "all")).toHaveLength(4);
    expect(filterProjects(all, "mine").map((p) => p.id)).toEqual([
      "mine",
      "review",
      "done",
    ]);
    expect(filterProjects(all, "waiting_for_review").map((p) => p.id)).toEqual([
      "review",
    ]);
    expect(filterProjects(all, "exported").map((p) => p.id)).toEqual(["done"]);
  });

  it("counts every filter", () => {
    expect(filterCounts(all)).toEqual({
      all: 4,
      mine: 3,
      waiting_for_review: 1,
      exported: 1,
    });
  });
});

describe("resumeProject", () => {
  it("picks my most recently changed project that waits on me", () => {
    const older = makeProject({
      id: "older",
      updatedAt: "2026-12-01T10:00:00Z",
    });
    const newer = makeProject({
      id: "newer",
      updatedAt: "2026-12-09T10:00:00Z",
    });
    const notMine = makeProject({
      id: "not-mine",
      ownedByMe: false,
      updatedAt: "2026-12-10T09:00:00Z",
    });
    const inReview = makeProject({
      id: "in-review",
      version: { number: 1, state: "submitted" },
      updatedAt: "2026-12-10T09:00:00Z",
    });
    const finished = makeProject({
      id: "finished",
      finished: true,
      updatedAt: "2026-12-10T09:00:00Z",
    });
    expect(resumeProject([older, notMine, inReview, finished, newer])?.id).toBe(
      "newer",
    );
  });

  it("treats an unknown time as the oldest", () => {
    const unknown = makeProject({ id: "unknown", updatedAt: null });
    const known = makeProject({ id: "known" });
    expect(resumeProject([unknown, known])?.id).toBe("known");
    expect(resumeProject([unknown])?.id).toBe("unknown");
  });

  it("is null when nothing waits on me", () => {
    expect(resumeProject([makeProject({ ownedByMe: false })])).toBeNull();
  });
});

describe("nextStepSentence", () => {
  it("lists the inputs to fill and the conflicts to fix in a draft", () => {
    expect(
      nextStepSentence(makeProject({ openItems: [price, startDate, uptime] })),
    ).toBe(
      "Draft v2 is ready. Next: fill the price and start date, fix one conflict, then submit for review.",
    );
  });

  it("leaves gaps out: the reviewer acknowledges them", () => {
    expect(nextStepSentence(makeProject({ openItems: [iso] }))).toBe(
      "Draft v2 is ready. Next: submit for review.",
    );
  });

  it("counts several conflicts with a number", () => {
    expect(nextStepSentence(makeProject({ openItems: [uptime, uptime] }))).toBe(
      "Draft v2 is ready. Next: fix 2 conflicts, then submit for review.",
    );
  });

  it("points a returned version to the comments", () => {
    expect(
      nextStepSentence(
        makeProject({
          version: { number: 1, state: "returned" },
          commentCount: 3,
        }),
      ),
    ).toBe("v1 was returned with 3 comments. Next: read them and start v2.");
  });

  it("names the next step before there is a draft", () => {
    expect(
      nextStepSentence(
        makeProject({ stage: "Requirements", version: null, unclearCount: 2 }),
      ),
    ).toBe("Next: check 2 unclear requirements, then find the evidence.");
    expect(
      nextStepSentence(
        makeProject({ stage: "Brief", version: null, hasRfp: false }),
      ),
    ).toBe("Next: upload the RFP.");
  });
});

describe("nextStepTitle", () => {
  it("counts the open items in a draft", () => {
    expect(nextStepTitle(makeProject({ openItems: [price, uptime] }))).toBe(
      "Finish 2 open items in draft v2, then send it for review",
    );
    expect(nextStepTitle(makeProject({ openItems: [price] }))).toBe(
      "Finish 1 open item in draft v2, then send it for review",
    );
    expect(nextStepTitle(makeProject())).toBe("Send draft v2 for review");
  });

  it("covers review and export", () => {
    expect(
      nextStepTitle(
        makeProject({
          version: { number: 3, state: "submitted" },
          reviewerName: "Alpha Reviewer",
        }),
      ),
    ).toBe("Waiting for Alpha Reviewer to review v3");
    expect(
      nextStepTitle(
        makeProject({
          stage: "Export",
          version: { number: 2, state: "approved" },
        }),
      ),
    ).toBe("v2 is approved: export it to PDF and Word");
    expect(
      nextStepTitle(
        makeProject({
          finished: true,
          version: { number: 2, state: "approved" },
        }),
      ),
    ).toBe("Done: v2 is approved and exported");
  });
});

describe("stepHref", () => {
  it("links the steps before the draft to their pages", () => {
    const project = makeProject({ id: "p9" });
    expect(stepHref(project, "Template")).toBe("/projects/p9/template");
    expect(stepHref(project, "Requirements")).toBe("/projects/p9/requirements");
    expect(stepHref(project, "Evidence")).toBe("/projects/p9/evidence");
    expect(stepHref(project, "Checklist")).toBe("/projects/p9/checklist");
  });

  it("opens the editor for Draft, Review and Export of a real version", () => {
    const project = makeProject({
      version: { id: "v-7", number: 2, state: "draft" },
    });
    for (const stage of ["Draft", "Review", "Export"] as const) {
      expect(stepHref(project, stage)).toBe("/documents/versions/v-7");
    }
  });

  it("has no link where there is no page yet", () => {
    // Demo versions have no id, and a project's brief can't be reopened yet.
    expect(stepHref(makeProject(), "Draft")).toBeNull();
    expect(stepHref(makeProject(), "Brief")).toBeNull();
  });
});

describe("stepPath", () => {
  it("links steps from a document and version id, as the editor knows them", () => {
    expect(stepPath("doc-1", "v-2", "Evidence")).toBe(
      "/projects/doc-1/evidence",
    );
    expect(stepPath("doc-1", "v-2", "Review")).toBe("/documents/versions/v-2");
    expect(stepPath("doc-1", undefined, "Draft")).toBeNull();
  });
});
