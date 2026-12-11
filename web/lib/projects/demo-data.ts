/*
 * Synthetic demo data for the guided-flow screens that have no API yet (plan #42).
 * Alpha is the author's organization; Beta to Eta are made-up counterparts. The Beta
 * tender follows seed/requirements/beta-rfp-2026-21.json and the fake evidence sources
 * in api/app/generation/sources.py. Only shown when NEXT_PUBLIC_DEMO_DATA is "true".
 */

import type {
  ChecklistItem,
  EvidenceRow,
  EvidenceSource,
  ExtractionNotes,
  InputField,
  Project,
  Requirement,
  RequirementGroup,
  RfpExcerpt,
} from "./types";

export const DEMO_BETA_TENDER_ID = "demo-beta-tender";

const REVIEWER = "Alpha Reviewer";

export const DEMO_PROJECTS: Project[] = [
  {
    id: DEMO_BETA_TENDER_ID,
    title: "Tender response for Beta",
    subtitle: "Managed IT support RFP 2026-21",
    documentType: "tender_response",
    counterpart: "Beta",
    deadline: "2027-01-15T12:00:00Z",
    templateRef: "alpha-tender@v1",
    stage: "Draft",
    finished: false,
    version: { number: 2, state: "draft" },
    updatedAt: "2026-12-10T09:48:00Z",
    ownedByMe: true,
    hasRfp: true,
    openItems: [
      {
        kind: "input",
        title: "Monthly service fee per user",
        shortLabel: "monthly fee",
        detail:
          "Only a person can give a price. The 2024 price list is not copied.",
      },
      {
        kind: "input",
        title: "Service start date",
        shortLabel: "start date",
      },
      {
        kind: "conflict",
        title:
          "Section 4 says 99.9% uptime. The support SLA, page 2, says 99.5%.",
        shortLabel: "uptime",
      },
      {
        kind: "gap",
        title:
          "No evidence of an ISO 27001 certificate. The reviewer will have to acknowledge it.",
        shortLabel: "ISO 27001",
      },
    ],
    unclearCount: 0,
    commentCount: 0,
    reviewerName: REVIEWER,
    history: [
      {
        number: 2,
        state: "draft",
        at: "2026-12-10T09:48:00Z",
        summary: "Your edits after the reviewer's comments",
      },
      {
        number: 1,
        state: "returned",
        at: "2026-12-05T15:10:00Z",
        summary: "Returned with 3 comments",
        by: REVIEWER,
      },
      {
        number: 1,
        state: "generated",
        at: "2026-12-04T11:20:00Z",
        summary:
          "First draft from 15 requirements. Model and prompt version are recorded.",
      },
    ],
    // Matches the 15 drafted requirements below and the evidence rows.
    coverage: {
      supported: 10,
      partial: 1,
      conflict: 1,
      gap: 1,
      missing_input: 2,
      not_applicable: 2,
    },
    sourceCount: 6,
    demo: true,
  },
  {
    id: "demo-gamma-renewal",
    title: "Gamma Logistics renewal",
    subtitle: "Business proposal",
    documentType: "business_proposal",
    counterpart: "Gamma Logistics",
    deadline: null,
    templateRef: "starter@v1",
    stage: "Review",
    finished: false,
    version: { number: 3, state: "submitted" },
    updatedAt: "2026-12-09T16:30:00Z",
    ownedByMe: false,
    hasRfp: false,
    openItems: [],
    unclearCount: 0,
    commentCount: 0,
    reviewerName: REVIEWER,
    history: [],
    coverage: null,
    sourceCount: null,
    demo: true,
  },
  {
    id: "demo-delta-field",
    title: "Delta Telecom field services",
    subtitle: "RFP read, requirements to check",
    documentType: "tender_response",
    counterpart: "Delta Telecom",
    deadline: "2027-02-01T12:00:00Z",
    templateRef: "alpha-tender@v1",
    stage: "Requirements",
    finished: false,
    version: null,
    updatedAt: "2026-12-08T11:00:00Z",
    ownedByMe: true,
    hasRfp: true,
    openItems: [],
    unclearCount: 3,
    commentCount: 0,
    reviewerName: null,
    history: [],
    coverage: null,
    sourceCount: null,
    demo: true,
  },
  {
    id: "demo-epsilon-helpdesk",
    title: "Epsilon Bank helpdesk tender",
    subtitle: "Returned by the reviewer with 3 comments",
    documentType: "tender_response",
    counterpart: "Epsilon Bank",
    deadline: "2027-01-20T12:00:00Z",
    templateRef: "starter@v1",
    stage: "Draft",
    finished: false,
    version: { number: 1, state: "returned" },
    updatedAt: "2026-12-06T10:15:00Z",
    ownedByMe: true,
    hasRfp: true,
    openItems: [],
    unclearCount: 0,
    commentCount: 3,
    reviewerName: REVIEWER,
    history: [],
    coverage: null,
    sourceCount: null,
    demo: true,
  },
  {
    id: "demo-zeta-pilot",
    title: "Zeta Health pilot proposal",
    subtitle: "Approved v2, exported to PDF and Word",
    documentType: "business_proposal",
    counterpart: "Zeta Health",
    deadline: null,
    templateRef: "starter@v1",
    stage: "Export",
    finished: true,
    version: { number: 2, state: "approved" },
    updatedAt: "2026-12-01T14:00:00Z",
    ownedByMe: false,
    hasRfp: false,
    openItems: [],
    unclearCount: 0,
    commentCount: 0,
    reviewerName: REVIEWER,
    history: [],
    coverage: null,
    sourceCount: null,
    demo: true,
  },
  {
    id: "demo-eta-callcentre",
    title: "Eta Retail call-centre RFP",
    subtitle: "Brief started, no RFP uploaded",
    documentType: "tender_response",
    counterpart: "Eta Retail",
    deadline: null,
    templateRef: "alpha-tender@v1",
    stage: "Brief",
    finished: false,
    version: null,
    updatedAt: "2026-11-28T09:00:00Z",
    ownedByMe: true,
    hasRfp: false,
    openItems: [],
    unclearCount: 0,
    commentCount: 0,
    reviewerName: null,
    history: [],
    coverage: null,
    sourceCount: null,
    demo: true,
  },
];

// --- The Beta tender's guided-flow steps --------------------------------------------

export const DEMO_RFP_FILE = {
  name: "Beta-RFP-2026-21-managed-it-support.pdf",
  pages: 15,
};

export const DEMO_BRIEF =
  "A tender response to Beta for managed IT support. Focus on the service desk and on-site support. Keep pricing for finance to fill in.";

export const DEMO_EXTRACTION_NOTES: ExtractionNotes = {
  ignoredInstructionLines: 1,
  netAdded: 0,
  skippedSections: [],
  coverage: {
    processed: 30,
    noRequirement: 12,
    skippedBoilerplate: 0,
    unreadable: 0,
    failed: 0,
    ocrPages: 0,
  },
};

export const DEMO_GROUPS: RequirementGroup[] = [
  { id: "service-desk", name: "Service desk" },
  { id: "field-support", name: "Field support" },
  { id: "monitoring-security", name: "Monitoring and security" },
  { id: "onboarding", name: "Onboarding" },
  { id: "commercials", name: "Commercials" },
];

export const DEMO_REQUIREMENTS: Requirement[] = [
  {
    id: "r-00000001",
    clause: "2.1",
    text: "Provide a service desk that staff can reach by phone, email and chat during working hours.",
    kind: "content",
    priority: "must",
    groupId: "service-desk",
    origin: "extracted",
    source: { page: 4, clause: "2.1" },
  },
  {
    id: "r-00000002",
    clause: "2.2",
    text: "Log every contact as a ticket with a reference number.",
    kind: "content",
    priority: "must",
    groupId: "service-desk",
    origin: "extracted",
    source: { page: 4, clause: "2.2" },
  },
  {
    id: "r-00000003",
    clause: "2.3",
    text: "Describe how priority 1 incidents are handled outside working hours.",
    kind: "content",
    priority: "must",
    groupId: "service-desk",
    origin: "extracted",
    source: { page: 4, clause: "2.3" },
  },
  {
    id: "r-00000004",
    clause: "3.1",
    text: "Visit each Beta office on a fixed day every week for on-site support.",
    kind: "content",
    priority: "must",
    groupId: "field-support",
    origin: "extracted",
    source: { page: 6, clause: "3.1" },
  },
  {
    id: "r-00000005-1",
    clause: "3.2-1",
    text: "Keep spare laptops and network parts on site.",
    kind: "content",
    priority: "must",
    groupId: "field-support",
    origin: "split",
    splitFrom: "3.2",
    source: { page: 6, clause: "3.2" },
  },
  {
    id: "r-00000005-2",
    clause: "3.2-2",
    text: "Swap a faulty laptop or network part the same day.",
    kind: "content",
    priority: "must",
    groupId: "field-support",
    origin: "split",
    splitFrom: "3.2",
    source: { page: 6, clause: "3.2" },
  },
  {
    id: "r-00000006",
    clause: "4.1",
    text: "Monitor servers, network links and cloud services around the clock.",
    kind: "content",
    priority: "must",
    groupId: "monitoring-security",
    origin: "extracted",
    source: { page: 7, clause: "4.1" },
  },
  {
    id: "r-00000007",
    clause: "4.2",
    text: "Describe the information security controls that protect Beta's data.",
    kind: "content",
    priority: "must",
    groupId: "monitoring-security",
    origin: "extracted",
    source: { page: 7, clause: "4.2" },
  },
  {
    id: "r-demo-iso",
    clause: "4.3",
    text: "Hold a current ISO 27001 certificate.",
    kind: "content",
    priority: "must",
    groupId: "monitoring-security",
    origin: "extracted",
    source: { page: 7, clause: "4.3" },
  },
  {
    id: "r-demo-uptime",
    clause: "4.4",
    text: "The service should offer reasonable uptime.",
    kind: "content",
    priority: "should",
    groupId: "monitoring-security",
    origin: "extracted",
    unclear: "no figure given",
    source: { page: 8, clause: "4.4" },
  },
  {
    id: "r-00000008",
    clause: "5.1",
    text: "Describe how new staff are onboarded with a laptop and accounts.",
    kind: "content",
    priority: "must",
    groupId: "onboarding",
    origin: "extracted",
    source: { page: 9, clause: "5.1" },
  },
  {
    id: "r-demo-manager",
    clause: "5.2",
    text: "Name a service manager before the service starts.",
    kind: "content",
    priority: "must",
    groupId: "onboarding",
    origin: "extracted",
    source: { page: 9, clause: "5.2" },
  },
  {
    id: "r-demo-training",
    clause: "5.3",
    text: "Offer optional training for up to 20 Beta staff.",
    kind: "content",
    priority: "may",
    groupId: "onboarding",
    origin: "extracted",
    source: { page: 9, clause: "5.3" },
  },
  {
    id: "r-00000009",
    clause: "6.1",
    text: "State the monthly service fee and any one-off transition fee.",
    kind: "content",
    priority: "must",
    groupId: "commercials",
    origin: "extracted",
    source: { page: 11, clause: "6.1" },
  },
  {
    id: "r-demo-start",
    clause: "6.2",
    text: "Give the date the service can start.",
    kind: "content",
    priority: "must",
    groupId: "commercials",
    origin: "extracted",
    source: { page: 11, clause: "6.2" },
  },
  {
    id: "r-0000000a",
    clause: "7.1",
    text: "Support Beta's legacy fax server.",
    kind: "content",
    priority: "should",
    groupId: null,
    origin: "extracted",
    notApplicable: "Beta retires the fax server before the contract starts",
    source: { page: 12, clause: "7.1" },
  },
  {
    id: "r-demo-submit",
    clause: "8.1",
    text: "Submit as PDF by 15 Jan 2027, 12:00.",
    kind: "submission",
    priority: "must",
    groupId: null,
    origin: "extracted",
    notApplicable: "The tenders office handles it",
    source: { page: 13, clause: "8.1" },
  },
  {
    id: "r-demo-score",
    clause: "9.2",
    text: "Price carries 40% of the score.",
    kind: "evaluation",
    priority: null,
    groupId: null,
    origin: "extracted",
    source: { page: 14, clause: "9.2" },
  },
];

/** RFP text for the side panel. Synthetic, and data only (rule 6). */
export const DEMO_RFP_EXCERPTS: RfpExcerpt[] = [
  {
    page: 6,
    clause: "3.2",
    heading: "3 Field support",
    lines: [
      {
        label: "3.1",
        text: "The supplier shall visit each Beta office on a fixed day every week.",
      },
      {
        label: "3.2",
        text: "The supplier shall keep spare laptops and network parts on site and swap faulty items the same day.",
      },
      {
        label: "3.3",
        text: "Visits outside the fixed day may be agreed with Beta's IT lead.",
      },
    ],
  },
  {
    page: 8,
    clause: "4.4",
    heading: "4 Monitoring and security",
    lines: [
      {
        label: "4.4",
        text: "The service should offer reasonable uptime.",
      },
    ],
  },
];

export const DEMO_EVIDENCE: EvidenceRow[] = [
  {
    requirementId: "r-00000001",
    status: "Supported",
    passages: [
      {
        quote:
          "The desk answers phone, email and chat; every contact becomes a ticket.",
        source: "Alpha support SLA",
        location: "page 1",
      },
    ],
  },
  {
    requirementId: "r-00000004",
    status: "Supported",
    passages: [
      {
        quote:
          "Engineers visit client offices on a fixed weekly day, with spares on site.",
        source: "Alpha delivery policy v4",
        location: "page 2",
      },
    ],
  },
  {
    requirementId: "r-demo-manager",
    status: "Partial",
    passages: [
      {
        quote:
          "Each new client is assigned a service manager during contracting.",
        source: "Alpha delivery policy v4",
        location: "page 3",
      },
    ],
    note: "Says a manager is assigned, not that one is named in the bid.",
  },
  {
    requirementId: "r-demo-uptime",
    status: "Conflict",
    passages: [
      {
        quote: "99.9% monthly availability.",
        source: "Case study: Gamma Logistics",
        location: "page 2",
      },
      {
        quote: "Target availability of 99.5% per month.",
        source: "Alpha support SLA",
        location: "page 2",
      },
    ],
  },
  {
    requirementId: "r-00000009",
    status: "Missing input",
    passages: [
      {
        quote: "Managed support: USD 34 per user per month.",
        source: "Alpha price list 2024",
        location: "page 2",
      },
    ],
    note: "Old prices are never copied into a bid. You enter the current fee.",
  },
  {
    requirementId: "r-demo-iso",
    status: "Gap",
    passages: [],
    note: "Nothing in Alpha's documents mentions ISO 27001. The draft will mark this as missing.",
  },
  {
    requirementId: "r-00000007",
    status: "Supported",
    passages: [
      {
        quote:
          "Client systems are monitored around the clock; data is encrypted.",
        source: "Alpha security policy",
        location: "page 3",
      },
    ],
  },
  {
    requirementId: "r-00000002",
    status: "Supported",
    passages: [
      {
        quote:
          "The desk answers phone, email and chat; every contact becomes a ticket.",
        source: "Alpha support SLA",
        location: "page 1",
      },
    ],
  },
  {
    requirementId: "r-00000003",
    status: "Supported",
    passages: [
      {
        quote:
          "Priority 1 incidents are answered within 60 minutes, at any hour.",
        source: "Alpha support SLA",
        location: "page 2",
      },
    ],
  },
  {
    requirementId: "r-00000005-1",
    status: "Supported",
    passages: [
      {
        quote:
          "Engineers visit client offices on a fixed weekly day, with spares on site.",
        source: "Alpha delivery policy v4",
        location: "page 2",
      },
    ],
  },
  {
    requirementId: "r-00000005-2",
    status: "Supported",
    passages: [
      {
        quote:
          "A faulty laptop or switch is swapped from site spares the same day.",
        source: "Alpha delivery policy v4",
        location: "page 2",
      },
    ],
  },
  {
    requirementId: "r-00000006",
    status: "Supported",
    passages: [
      {
        quote:
          "Client systems are monitored around the clock; data is encrypted.",
        source: "Alpha security policy",
        location: "page 3",
      },
    ],
  },
  {
    requirementId: "r-00000008",
    status: "Supported",
    passages: [
      {
        quote:
          "Alpha prepares laptops and accounts before a new starter's first day.",
        source: "Alpha company profile",
        location: "page 1",
      },
    ],
  },
  {
    requirementId: "r-demo-training",
    status: "Supported",
    passages: [
      {
        quote:
          "Gamma's 18 team leads were trained in two half-day sessions after go-live.",
        source: "Case study: Gamma Logistics",
        location: "page 3",
      },
    ],
  },
  {
    requirementId: "r-demo-start",
    status: "Missing input",
    passages: [],
    note: "A start date is a commitment only a person can make. You enter it.",
  },
];

export const DEMO_SOURCES: EvidenceSource[] = [
  {
    title: "Alpha delivery policy v4",
    detail: "Mar 2026 · current version",
    current: true,
  },
  { title: "Alpha support SLA", current: true },
  { title: "Alpha security policy", current: true },
  { title: "Case study: Gamma Logistics", current: true },
  { title: "Alpha company profile", current: true },
  {
    title: "Alpha price list 2024",
    detail: "Mar 2024 · old, prices not reused",
    current: false,
  },
];

export const DEMO_CHECKLIST: ChecklistItem[] = [
  {
    requirementId: "r-00000001",
    text: "Service desk by phone, email and chat in working hours",
    note: "Alpha support SLA",
    status: "Supported",
  },
  {
    requirementId: "r-00000004",
    text: "A fixed weekly on-site day at each Beta office",
    note: "Alpha delivery policy v4",
    status: "Supported",
  },
  {
    requirementId: "r-00000007",
    text: "Security controls that protect Beta's data",
    note: "Alpha security policy",
    status: "Supported",
  },
  {
    requirementId: "r-demo-manager",
    text: "A named service manager",
    note: "Evidence is partial: confirm Alpha will name one in the bid",
    status: "Partial",
  },
  {
    requirementId: "r-demo-uptime",
    text: "Monthly uptime figure",
    note: "Two sources disagree (99.9% and 99.5%). Pick one or leave it for the draft",
    status: "Conflict",
    choices: [
      "99.9% (Case study: Gamma Logistics, page 2)",
      "99.5% (Alpha support SLA, page 2)",
    ],
  },
  {
    requirementId: "r-demo-iso",
    text: "Current ISO 27001 certificate",
    note: "No evidence. If you leave it, the draft marks it as missing",
    status: "Gap",
  },
];

/** Values only a person gives (rule 4). Keys match the drafts' {{< input >}} shortcodes. */
export const DEMO_INPUTS: InputField[] = [
  { key: "monthly_fee", label: "Monthly fee per user", kind: "price" },
  { key: "transition_fee", label: "One-off transition fee", kind: "price" },
  { key: "start_date", label: "Service start date", kind: "date" },
  { key: "service_manager", label: "Service manager's name", kind: "text" },
];
