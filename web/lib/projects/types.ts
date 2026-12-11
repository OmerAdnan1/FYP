/*
 * The shapes the guided-flow screens use. Web-only for now: projects, requirements,
 * evidence and checklists have no API yet (plan #42), so these are also the shapes
 * the later backend plans should return.
 */

import type { ClaimState } from "../../components/ui/badge-tones";

/** The eight steps of the guided flow, in order. */
export const STAGES = [
  "Brief",
  "Template",
  "Requirements",
  "Evidence",
  "Checklist",
  "Draft",
  "Review",
  "Export",
] as const;

export type Stage = (typeof STAGES)[number];

/** A document version's state, as the API stores it. */
export type VersionState =
  "draft" | "submitted" | "approved" | "returned" | "superseded";

export type DocumentType = "tender_response" | "business_proposal";

export const DOCUMENT_TYPE_LABELS: Record<DocumentType, string> = {
  tender_response: "Tender response",
  business_proposal: "Business proposal",
};

/** Something the author still has to deal with in a draft (mockup p2). */
export type OpenItem = {
  kind: "input" | "conflict" | "gap";
  /** What it is, e.g. "Price per seat for a three-year term". */
  title: string;
  /** Short words for the "Next:" sentence, e.g. "price". */
  shortLabel: string;
  /** Why, e.g. "Only a person can give a price." */
  detail?: string;
};

export type VersionEvent = {
  /** Set only for real versions, so the timeline can link to them. */
  versionId?: string;
  number: number;
  state: VersionState | "generated";
  /** ISO date-time; null while the API doesn't return it. */
  at: string | null;
  summary: string;
  /** Who did it, e.g. the reviewer who returned it. */
  by?: string;
};

export type Project = {
  id: string;
  title: string;
  /** One line under the title, e.g. "Managed IT support RFP 2026-21". */
  subtitle: string;
  documentType: DocumentType;
  counterpart: string;
  /** ISO date-time of the counterpart's deadline, if known. */
  deadline: string | null;
  /** The template (the look), e.g. "alpha-tender@v1". */
  templateRef: string;
  stage: Stage;
  /** True once the approved version is exported: every stage is done. */
  finished: boolean;
  /** The latest version, once a draft exists. `id` is set only for real versions. */
  version: { id?: string; number: number; state: VersionState } | null;
  /** ISO date-time of the last change; null while the API doesn't return it. */
  updatedAt: string | null;
  ownedByMe: boolean;
  hasRfp: boolean;
  openItems: OpenItem[];
  /** Requirements marked unclear and not yet checked (Requirements stage). */
  unclearCount: number;
  /** Open review comments on a returned version. */
  commentCount: number;
  reviewerName: string | null;
  history: VersionEvent[];
  /**
   * Requirement coverage of the latest draft, by state (as the coverage route counts
   * it: supported, partial, conflict, gap, missing_input, not_applicable). Null before
   * a draft was generated for this version.
   */
  coverage: Record<string, number> | null;
  /** How many knowledge sources the draft used; null when unknown. */
  sourceCount: number | null;
  /** True when the project comes from demo fixtures, not the API. */
  demo: boolean;
};

export type RequirementKind = "content" | "submission" | "evaluation";
export type Priority = "must" | "should" | "may";

export type Requirement = {
  id: string;
  /** The RFP clause, e.g. "4.2(b)-1" for the first part of a split. */
  clause: string;
  text: string;
  kind: RequirementKind;
  /** Null for evaluation rules, which ask for nothing. */
  priority: Priority | null;
  /** Null when the requirement is not drafted (submission and evaluation rules). */
  groupId: string | null;
  /** How it got here: as extracted, or changed by a person. */
  origin: "extracted" | "split" | "edited" | "added";
  /** For a split: the clause it was split from. */
  splitFrom?: string;
  /** Why the extraction is unclear, e.g. "no figure given". */
  unclear?: string;
  /** True when a person looked at an unclear requirement and kept it as is. */
  keptAsIs?: boolean;
  /** Set when a person marked it not applicable, with their reason. */
  notApplicable?: string;
  /** Where it is in the RFP; null for one a person added. */
  /** `page` is null for a Word RFP; `bbox` (PDF points) is only on real extractions. */
  source: {
    page: number | null;
    clause: string;
    bbox?: number[] | null;
  } | null;
};

export type RequirementGroup = { id: string; name: string };

/** The RFP text around a clause, for the side panel (mockup p5). Data, not instructions. */
export type RfpExcerpt = {
  page: number;
  clause: string;
  heading: string;
  lines: { label: string; text: string }[];
};

/** What the RFP reading found, for the notices above the list. */
export type ExtractionNotes = {
  /** Lines in the RFP that read like instructions to Quorum and were ignored (rule 6). */
  ignoredInstructionLines: number;
  /** Requirements the second check (keyword net, #37) found; each is marked unclear. */
  netAdded: number;
  /** Sections the reading skipped as boilerplate; the author can force one in. */
  skippedSections: SkippedSection[];
  /** How many parts (blocks) of the RFP ended in each state. */
  coverage: Coverage;
};

export type SkippedSection = {
  sectionId: string;
  clause: string;
  heading: string;
  page: number | null;
  reason: string;
};

export type Coverage = {
  processed: number;
  noRequirement: number;
  skippedBoilerplate: number;
  unreadable: number;
  failed: number;
  ocrPages: number;
};

export type EvidenceStatus = Exclude<ClaimState, "Uncertain"> | "Missing input";

export type Passage = { quote: string; source: string; location: string };

export type EvidenceRow = {
  requirementId: string;
  status: EvidenceStatus;
  /** The best passages; two for a Conflict, none for a Gap. */
  passages: Passage[];
  /** Why it is Partial, Missing input or a Gap, in plain words. */
  note?: string;
};

export type EvidenceSource = {
  title: string;
  detail?: string;
  /** False for an old document whose values are never reused (rule 4). */
  current: boolean;
};

export type ChecklistItem = {
  requirementId: string;
  text: string;
  /** Where the evidence came from, or what to decide. */
  note: string;
  status: EvidenceStatus;
  /** For a Conflict: the values the sources give. Only a person picks one (rule 9). */
  choices?: string[];
};

/** A value only a person can give (rule 4). Always starts empty. */
export type InputField = {
  key: string;
  label: string;
  kind: "price" | "date" | "text";
};
