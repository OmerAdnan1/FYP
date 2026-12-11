/*
 * Where the guided-flow screens get their data (plan #42). Real data where the API has
 * it (documents, versions, coverage, comments); demo fixtures where it doesn't yet
 * (projects before a draft, requirements, evidence, checklist). Every result says
 * whether it is demo data, so the screen can label it. When a backend lands, only
 * its function here changes.
 */

import { inputKeysIn, suppliedInput } from "../inputs";
import {
  api as defaultApi,
  ApiError,
  type Comment,
  type DocumentSummary,
  type User,
  type Version,
} from "../api";
import type { components } from "../api-types";

import {
  DEMO_CHECKLIST,
  DEMO_EVIDENCE,
  DEMO_EXTRACTION_NOTES,
  DEMO_GROUPS,
  DEMO_INPUTS,
  DEMO_PROJECTS,
  DEMO_REQUIREMENTS,
  DEMO_RFP_EXCERPTS,
  DEMO_SOURCES,
} from "./demo-data";
import { stageFromVersionState } from "./stages";
import type {
  ChecklistItem,
  DocumentType,
  EvidenceRow,
  EvidenceSource,
  ExtractionNotes,
  InputField,
  OpenItem,
  Project,
  Requirement,
  RequirementGroup,
  RfpExcerpt,
  VersionState,
} from "./types";
import { DOCUMENT_TYPE_LABELS } from "./types";

type Coverage = components["schemas"]["CoverageOut"];

/** The API client's shape, so tests can pass a fake. */
export type Fetcher = <T>(path: string) => Promise<T>;

/** A result and whether it came from demo fixtures. */
export type Sourced<T> = { data: T; demo: boolean };

type Options = { api?: Fetcher; demo?: boolean };

/** True when the demo fixtures should be shown (`NEXT_PUBLIC_DEMO_DATA=true`). */
export function demoDataEnabled(): boolean {
  return process.env.NEXT_PUBLIC_DEMO_DATA === "true";
}

/** The organization's documents as projects, plus the demo projects when on. */
export async function listProjects(
  me: User,
  { api = defaultApi, demo = demoDataEnabled() }: Options = {},
): Promise<{ projects: Project[]; demo: boolean }> {
  const documents = await api<DocumentSummary[]>("/documents");
  const real = await Promise.all(
    documents
      .filter((document) => document.versions.length > 0)
      .map((document) => loadProject(api, me, document)),
  );
  return demo
    ? { projects: [...real, ...DEMO_PROJECTS], demo: true }
    : { projects: real, demo: false };
}

/** One project by id: a real document's id, or a demo project's when demo data is on. */
export async function getProject(
  me: User,
  projectId: string,
  { api = defaultApi, demo = demoDataEnabled() }: Options = {},
): Promise<Sourced<Project> | null> {
  const demoProject = DEMO_PROJECTS.find((project) => project.id === projectId);
  if (demoProject) {
    return demo ? { data: demoProject, demo: true } : null;
  }
  const documents = await api<DocumentSummary[]>("/documents");
  const document = documents.find((d) => d.id === projectId);
  if (!document || document.versions.length === 0) {
    return null;
  }
  return { data: await loadProject(api, me, document), demo: false };
}

// --- Steps with no API yet: demo fixtures only, null when demo data is off ----------

export type RequirementsData = {
  groups: RequirementGroup[];
  requirements: Requirement[];
  excerpts: RfpExcerpt[];
  notes: ExtractionNotes;
  /** The first extraction, before any correction ("Show original"). */
  original: Requirement[];
  /** Goes up with every saved correction; a save naming an older one is refused. */
  revision: number;
};

export async function getRequirements(
  projectId: string,
  { api = defaultApi, demo = demoDataEnabled() }: Options = {},
): Promise<Sourced<RequirementsData> | null> {
  if (!DEMO_PROJECTS.some((project) => project.id === projectId)) {
    type Result = {
      requirements: ApiRequirement[];
      original?: ApiRequirement[];
      groups: RequirementGroup[];
      excerpts: RfpExcerpt[];
      notes: ApiNotes;
      set: { status: string; revision?: number };
    };
    try {
      const result = await api<Result>(
        `/documents/${encodeURIComponent(projectId)}/requirements`,
      );
      if (result.set.status !== "ready") return null;
      const groups = [...result.groups];
      const requirements = result.requirements.map(toRequirement);
      if (requirements.some((item) => item.groupId === "ungrouped")) {
        groups.push({ id: "ungrouped", name: "Ungrouped requirements" });
      }
      return {
        demo: false,
        data: {
          groups,
          requirements,
          excerpts: result.excerpts,
          notes: toNotes(result.notes),
          original: (result.original ?? result.requirements).map(toRequirement),
          revision: result.set.revision ?? 0,
        },
      };
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) return null;
      throw error;
    }
  }
  if (!demo) return null;
  return {
    data: {
      groups: DEMO_GROUPS,
      requirements: DEMO_REQUIREMENTS,
      excerpts: DEMO_RFP_EXCERPTS,
      notes: DEMO_EXTRACTION_NOTES,
      original: DEMO_REQUIREMENTS,
      revision: 0,
    },
    demo: true,
  };
}

export type EvidenceData = {
  rows: EvidenceRow[];
  sources: EvidenceSource[];
  requirements: Requirement[];
};

export async function getEvidence({
  demo = demoDataEnabled(),
}: Options = {}): Promise<Sourced<EvidenceData> | null> {
  if (!demo) return null;
  return {
    data: {
      rows: DEMO_EVIDENCE,
      sources: DEMO_SOURCES,
      requirements: DEMO_REQUIREMENTS,
    },
    demo: true,
  };
}

export type ChecklistData = { items: ChecklistItem[]; inputs: InputField[] };

export async function getChecklist({
  demo = demoDataEnabled(),
}: Options = {}): Promise<Sourced<ChecklistData> | null> {
  if (!demo) return null;
  return { data: { items: DEMO_CHECKLIST, inputs: DEMO_INPUTS }, demo: true };
}

// --- Mapping a real document to a project -------------------------------------------

async function loadProject(
  api: Fetcher,
  me: User,
  document: DocumentSummary,
): Promise<Project> {
  const latest = document.versions.reduce((a, b) =>
    b.number > a.number ? b : a,
  );
  const state = latest.state as VersionState;
  const [version, coverage, comments] = await Promise.all([
    api<Version>(`/versions/${latest.id}`),
    loadCoverage(api, document.id),
    state === "returned"
      ? api<Comment[]>(`/versions/${latest.id}/comments`)
      : Promise.resolve([]),
  ]);
  const openComments = comments.filter((comment) => !comment.resolved);
  // Coverage belongs to the version it was generated for; a later version may already
  // have fixed it, so older coverage is neither open items nor the overview's counts.
  const currentCoverage = coverage?.version_id === latest.id ? coverage : null;
  const documentType = toDocumentType(document.document_type);

  return {
    id: document.id,
    title: document.title,
    subtitle: DOCUMENT_TYPE_LABELS[documentType],
    documentType,
    counterpart: "",
    deadline: null,
    templateRef: document.template_ref,
    stage: stageFromVersionState(state),
    // The API doesn't record exports yet, so a real project is never shown as finished.
    finished: false,
    version: { id: latest.id, number: latest.number, state },
    updatedAt: null,
    ownedByMe: version.author_id === me.id,
    // Real tenders are drafted from the seeded RFP requirements (M7 fakes).
    hasRfp: documentType === "tender_response",
    openItems: [
      ...unsuppliedInputs(version),
      ...(currentCoverage ? coverageItems(currentCoverage) : []),
    ],
    unclearCount: 0,
    commentCount: openComments.length,
    reviewerName: openComments[0]?.author_name ?? null,
    history: [...document.versions]
      .sort((a, b) => b.number - a.number)
      .map((v) => ({
        versionId: v.id,
        number: v.number,
        state: v.state as VersionState,
        at: null,
        summary: "",
      })),
    coverage: currentCoverage?.counts ?? null,
    // The coverage route doesn't say which sources were used yet.
    sourceCount: null,
    demo: false,
  };
}

/** The latest coverage, or null before the document was generated (the API's 404). */
async function loadCoverage(
  api: Fetcher,
  documentId: string,
): Promise<Coverage | null> {
  try {
    return await api<Coverage>(`/documents/${documentId}/coverage`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return null;
    }
    throw error;
  }
}

/** Inputs used in the sections that no person has supplied yet (rule 4). */
function unsuppliedInputs(version: Version): OpenItem[] {
  const keys = inputKeysIn(version.sections.map((section) => section.source));
  return keys
    .filter((key) => !suppliedInput(version.inputs, key))
    .map((key) => {
      const words = key.replaceAll("_", " ");
      return {
        kind: "input",
        title: words.charAt(0).toUpperCase() + words.slice(1),
        shortLabel: words,
      };
    });
}

function coverageItems(coverage: Coverage): OpenItem[] {
  const items: OpenItem[] = [];
  for (const row of coverage.requirements) {
    const section = row.section_key ?? "draft";
    if (row.state === "conflict") {
      items.push({
        kind: "conflict",
        title: `Sources disagree in the ${section} section.`,
        shortLabel: section,
      });
    } else if (row.state === "gap") {
      items.push({
        kind: "gap",
        title: `No evidence for a requirement in the ${section} section. The reviewer will have to acknowledge it.`,
        shortLabel: section,
      });
    }
  }
  return items;
}

function toDocumentType(value: string): DocumentType {
  return value === "business_proposal"
    ? "business_proposal"
    : "tender_response";
}

// --- RFP requirements (M6) --------------------------------------------------------

/** The extraction notes as the API sends them (snake_case, `quorum_contracts`). */
type ApiNotes = {
  ignored_instruction_lines?: number;
  net_added?: number;
  skipped_sections?: {
    section_id: string;
    clause: string;
    heading: string;
    page: number | null;
    reason: string;
  }[];
  coverage?: Partial<{
    processed: number;
    no_requirement: number;
    skipped_boilerplate: number;
    unreadable: number;
    failed: number;
    ocr_pages: number;
  }>;
};

function toNotes(notes: ApiNotes): ExtractionNotes {
  const coverage = notes.coverage ?? {};
  return {
    ignoredInstructionLines: notes.ignored_instruction_lines ?? 0,
    netAdded: notes.net_added ?? 0,
    skippedSections: (notes.skipped_sections ?? []).map((section) => ({
      sectionId: section.section_id,
      clause: section.clause,
      heading: section.heading,
      page: section.page,
      reason: section.reason,
    })),
    coverage: {
      processed: coverage.processed ?? 0,
      noRequirement: coverage.no_requirement ?? 0,
      skippedBoilerplate: coverage.skipped_boilerplate ?? 0,
      unreadable: coverage.unreadable ?? 0,
      failed: coverage.failed ?? 0,
      ocrPages: coverage.ocr_pages ?? 0,
    },
  };
}

/** A requirement as the API sends it (snake_case, `quorum_contracts`). */
type ApiRequirement = Omit<
  Requirement,
  "groupId" | "splitFrom" | "keptAsIs" | "notApplicable" | "unclear"
> & {
  group_id: string | null;
  split_from?: string | null;
  kept_as_is?: boolean;
  not_applicable?: string | null;
  unclear?: string | null;
};

function toRequirement({
  group_id,
  split_from,
  kept_as_is,
  not_applicable,
  unclear,
  ...item
}: ApiRequirement): Requirement {
  return {
    ...item,
    // A content requirement the grouping has not placed yet still gets drafted.
    groupId: group_id ?? (item.kind === "content" ? "ungrouped" : null),
    splitFrom: split_from ?? undefined,
    keptAsIs: kept_as_is || undefined,
    notApplicable: not_applicable ?? undefined,
    unclear: unclear ?? undefined,
  };
}
