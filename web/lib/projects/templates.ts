/*
 * Document types (outlines) and looks (templates) for the Template step (mockup p4).
 * Copied from the repo's templates/ folder: the outlines in templates/_outlines and the
 * looks in templates/<name>/v<N>/template.json. There is no templates route yet; when
 * one exists, it replaces these lists.
 */

import type { DocumentType } from "./types";

export type OutlineSection = {
  title: string;
  note?: string;
  /** Filled with one section per requirement group, from the RFP. */
  fromRequirements?: boolean;
};

export type DocumentTypeOption = {
  id: DocumentType;
  label: string;
  description: string;
  /** Shown as "Suggested for an RFP" when the brief has one. */
  forRfp: boolean;
  /** The outline's name, e.g. "Alpha tender response". */
  outlineName: string;
  sections: OutlineSection[];
};

export const DOCUMENT_TYPE_OPTIONS: DocumentTypeOption[] = [
  {
    id: "tender_response",
    label: "Tender response",
    description:
      "One section per group of RFP requirements, plus the sections Alpha always includes.",
    forRfp: true,
    outlineName: "Alpha tender response", // templates/_outlines/alpha-tender/v1
    sections: [
      { title: "Cover letter", note: "No prices, dates or quantities" },
      { title: "Company profile" },
      {
        title: "Response to requirements",
        note: "One section per requirement group",
        fromRequirements: true,
      },
      { title: "Team", note: "Head-counts are always left for a person" },
      { title: "Compliance summary" },
    ],
  },
  {
    id: "business_proposal",
    label: "Business proposal",
    description:
      "Fixed sections from the proposal outline. Use when there is no RFP.",
    forRfp: false,
    outlineName: "Starter business proposal", // templates/_outlines/starter-proposal/v1
    sections: [
      { title: "Introduction" },
      { title: "Understanding of your needs" },
      { title: "Proposed approach" },
      { title: "Team and experience" },
      {
        title: "Next steps",
        note: "Prices and dates are always left for a person",
      },
    ],
  },
];

export type Look = {
  ref: string;
  name: string;
  note: string;
  /** Document types it may be used for; empty means any. */
  documentTypes: DocumentType[];
};

export const LOOKS: Look[] = [
  {
    ref: "alpha-tender@v1", // templates/alpha-tender/v1
    name: "Alpha tender response v1",
    note: "Alpha's brand",
    documentTypes: ["tender_response"],
  },
  {
    ref: "starter@v1", // templates/starter/v1
    name: "Starter v1",
    note: "Plain look",
    documentTypes: [],
  },
];

/** The looks allowed for a document type. */
export function looksFor(documentType: DocumentType): Look[] {
  return LOOKS.filter(
    (look) =>
      look.documentTypes.length === 0 ||
      look.documentTypes.includes(documentType),
  );
}

/** A look's name for a template ref, e.g. "Starter v1"; the ref itself if unknown. */
export function lookLabel(ref: string): string {
  return LOOKS.find((look) => look.ref === ref)?.name ?? ref.replace("@", " ");
}

/** After the template: a tender reads its RFP; a proposal has none, so goes to evidence. */
export function afterTemplateHref(
  projectId: string,
  documentType: DocumentType,
): string {
  return documentType === "tender_response"
    ? `/projects/${projectId}/requirements`
    : `/projects/${projectId}/evidence`;
}
