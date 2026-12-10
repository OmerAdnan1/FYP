/*
 * Where a project stands in the guided flow, and the words the screens use for it.
 * Pure functions, so the projects list, the resume card and the overview agree.
 */

import type { BadgeTone } from "../../components/ui/badge-tones";

import { STAGES, type Project, type Stage, type VersionState } from "./types";

/**
 * The stage of a project whose latest version is in `state`. A returned version
 * goes back to Draft: the author edits it into a new version.
 */
export function stageFromVersionState(state: VersionState): Stage {
  switch (state) {
    case "draft":
    case "returned":
      return "Draft";
    case "submitted":
      return "Review";
    case "approved":
    case "superseded":
      return "Export";
  }
}

/** The project's position for the stepper and stage bar; past the end when finished. */
export function progressIndex(project: Project): number {
  return project.finished ? STAGES.length : STAGES.indexOf(project.stage);
}

const VERSION_STATE_LABELS: Record<VersionState, string> = {
  draft: "Draft",
  submitted: "In review",
  approved: "Approved",
  returned: "Returned",
  superseded: "Superseded",
};

/** The text above the stage bar, e.g. "Draft · v2" or "Requirements". */
export function stageLabel(project: Project): string {
  const { version } = project;
  if (project.finished && version) {
    return `Exported · v${version.number}`;
  }
  if (version) {
    return `${VERSION_STATE_LABELS[version.state]} · v${version.number}`;
  }
  return project.stage;
}

/** The badge in the list's "Open items" column. */
export function openItemsBadge(project: Project): {
  label: string;
  tone: BadgeTone;
} {
  const { version } = project;
  if (project.finished) {
    return { label: "Done", tone: "success" };
  }
  if (version?.state === "submitted") {
    return { label: `With ${reviewerOf(project)}`, tone: "neutral" };
  }
  if (version?.state === "returned") {
    return {
      label: plural(project.commentCount, "comment"),
      tone: "warning",
    };
  }
  if (version?.state === "approved") {
    return { label: "Ready to export", tone: "brand" };
  }
  if (project.openItems.length > 0) {
    return { label: `${project.openItems.length} open`, tone: "danger" };
  }
  if (!project.hasRfp && project.documentType === "tender_response") {
    return { label: "Upload RFP", tone: "neutral" };
  }
  if (project.unclearCount > 0) {
    return { label: `${project.unclearCount} unclear`, tone: "warning" };
  }
  return { label: "Nothing open", tone: "success" };
}

export const PROJECT_FILTERS = [
  { id: "all", label: "All" },
  { id: "mine", label: "Mine" },
  { id: "waiting_for_review", label: "Waiting for review" },
  { id: "exported", label: "Exported" },
] as const;

export type ProjectFilter = (typeof PROJECT_FILTERS)[number]["id"];

export function filterProjects(
  projects: Project[],
  filter: ProjectFilter,
): Project[] {
  switch (filter) {
    case "all":
      return projects;
    case "mine":
      return projects.filter((project) => project.ownedByMe);
    case "waiting_for_review":
      return projects.filter(
        (project) => project.version?.state === "submitted",
      );
    case "exported":
      return projects.filter((project) => project.finished);
  }
}

export function filterCounts(
  projects: Project[],
): Record<ProjectFilter, number> {
  return {
    all: projects.length,
    mine: filterProjects(projects, "mine").length,
    waiting_for_review: filterProjects(projects, "waiting_for_review").length,
    exported: filterProjects(projects, "exported").length,
  };
}

/**
 * The project for the "Pick up where you left off" card: mine, not finished,
 * not waiting on a reviewer, most recently changed. Null when there is none.
 */
export function resumeProject(projects: Project[]): Project | null {
  const waitingOnMe = projects.filter(
    (project) =>
      project.ownedByMe &&
      !project.finished &&
      project.version?.state !== "submitted",
  );
  if (waitingOnMe.length === 0) {
    return null;
  }
  return waitingOnMe.reduce((latest, project) =>
    timeOf(project) > timeOf(latest) ? project : latest,
  );
}

/** A project's last change in milliseconds; 0 (oldest) when unknown. */
function timeOf(project: Project): number {
  return project.updatedAt ? Date.parse(project.updatedAt) : 0;
}

/** The resume card's sentence, e.g. "Draft v2 is ready. Next: fill the price, …". */
export function nextStepSentence(project: Project): string {
  const { version } = project;
  if (project.finished) {
    return "Done: the approved version is exported.";
  }
  if (version?.state === "returned") {
    return `v${version.number} was returned with ${plural(project.commentCount, "comment")}. Next: read them and start v${version.number + 1}.`;
  }
  if (version?.state === "submitted") {
    return `v${version.number} is with ${reviewerOf(project)}.`;
  }
  if (version?.state === "approved") {
    return `v${version.number} is approved. Next: export it to PDF and Word.`;
  }
  if (version) {
    return `Draft v${version.number} is ready. Next: ${draftSteps(project)}.`;
  }
  return `Next: ${beforeDraftStep(project)}.`;
}

/** The overview's heading for "Your next step" (mockup p2). */
export function nextStepTitle(project: Project): string {
  const { version } = project;
  if (project.finished && version) {
    return `Done: v${version.number} is approved and exported`;
  }
  if (version?.state === "submitted") {
    return `Waiting for ${reviewerOf(project)} to review v${version.number}`;
  }
  if (version?.state === "returned") {
    return `Read the comments on v${version.number}, then start v${version.number + 1}`;
  }
  if (version?.state === "approved") {
    return `v${version.number} is approved: export it to PDF and Word`;
  }
  if (version) {
    const count = project.openItems.length;
    return count === 0
      ? `Send draft v${version.number} for review`
      : `Finish ${plural(count, "open item")} in draft v${version.number}, then send it for review`;
  }
  const step = beforeDraftStep(project);
  return step.charAt(0).toUpperCase() + step.slice(1);
}

/** What to do in a draft: fill inputs, fix conflicts, submit. Gaps are the reviewer's. */
function draftSteps(project: Project): string {
  const inputs = project.openItems
    .filter((item) => item.kind === "input")
    .map((item) => item.shortLabel);
  const conflicts = project.openItems.filter(
    (item) => item.kind === "conflict",
  ).length;

  const steps: string[] = [];
  if (inputs.length > 0) {
    steps.push(`fill the ${joinWithAnd(inputs)}`);
  }
  if (conflicts === 1) {
    steps.push("fix one conflict");
  } else if (conflicts > 1) {
    steps.push(`fix ${conflicts} conflicts`);
  }
  if (steps.length === 0) {
    return "submit for review";
  }
  return `${steps.join(", ")}, then submit for review`;
}

function beforeDraftStep(project: Project): string {
  switch (project.stage) {
    case "Brief":
      return project.hasRfp ? "choose the template" : "upload the RFP";
    case "Template":
      return "choose the template";
    case "Requirements":
      return project.unclearCount > 0
        ? `check ${plural(project.unclearCount, "unclear requirement")}, then find the evidence`
        : "find the evidence";
    case "Evidence":
      return "check the evidence, then the checklist";
    default:
      return "confirm the checklist, then build the draft";
  }
}

function reviewerOf(project: Project): string {
  return project.reviewerName ?? "the reviewer";
}

function plural(count: number, noun: string): string {
  return `${count} ${noun}${count === 1 ? "" : "s"}`;
}

function joinWithAnd(words: string[]): string {
  if (words.length <= 1) {
    return words.join("");
  }
  return `${words.slice(0, -1).join(", ")} and ${words[words.length - 1]}`;
}

const STEP_PAGES: Partial<Record<Stage, string>> = {
  Template: "template",
  Requirements: "requirements",
  Evidence: "evidence",
  Checklist: "checklist",
};

/**
 * Where a step of this project opens, or null when it has no page yet. Draft, Review
 * and Export all happen in the version editor, which only real versions have.
 */
export function stepHref(project: Project, stage: Stage): string | null {
  return stepPath(project.id, project.version?.id, stage);
}

/** The same, from the ids the version editor has. */
export function stepPath(
  projectId: string,
  versionId: string | undefined,
  stage: Stage,
): string | null {
  const page = STEP_PAGES[stage];
  if (page) {
    return `/projects/${projectId}/${page}`;
  }
  if (stage === "Brief") {
    return null; // A project's brief can't be reopened until it has a backend.
  }
  return versionId ? `/documents/versions/${versionId}` : null;
}
