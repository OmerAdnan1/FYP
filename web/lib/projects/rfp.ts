/*
 * Sending an RFP to Quorum and forcing a skipped section back in (M6, tickets #34, #36).
 * Both start a background Job on the API and wait for it to finish; the screen then
 * reloads the requirements.
 */

import { api, API_URL } from "../api";
import { type Job, waitForJob } from "../jobs";

/** The API client's shape with a request body, so tests can pass a fake. */
export type Call = <T>(path: string, init?: RequestInit) => Promise<T>;

type Options = {
  call?: Call;
  onProgress?: (job: Job) => void;
  sleep?: (ms: number) => Promise<void>;
};

/** Uploads a PDF or Word RFP and waits until its requirements are extracted. */
export async function uploadRfp(
  documentId: string,
  file: File,
  { call = api, ...wait }: Options = {},
): Promise<Job> {
  const body = new FormData();
  body.append("file", file);
  const queued = await call<Job>(
    `/documents/${encodeURIComponent(documentId)}/rfp`,
    { method: "POST", body },
  );
  return waitForJob(() => call<Job>(`/jobs/${queued.id}`), wait);
}

/** Extracts a section the reading skipped, and waits until it is done. */
export async function includeSection(
  documentId: string,
  sectionId: string,
  { call = api, ...wait }: Options = {},
): Promise<Job> {
  const queued = await call<Job>(
    `/documents/${encodeURIComponent(documentId)}/rfp/sections/${encodeURIComponent(sectionId)}/include`,
    { method: "POST" },
  );
  return waitForJob(() => call<Job>(`/jobs/${queued.id}`), wait);
}

/**
 * The picture of a requirement's RFP page with its clause boxed (#43), or null when there
 * is no page: a Word RFP, or a requirement a person added by hand.
 */
export function rfpPageUrl(
  documentId: string,
  source: { page: number | null; bbox?: number[] | null } | null,
): string | null {
  if (!source || source.page === null) return null;
  const box = source.bbox?.length === 4 ? `?box=${source.bbox.join(",")}` : "";
  return `${API_URL}/documents/${encodeURIComponent(documentId)}/rfp/pages/${source.page}${box}`;
}

/** One correction, as the API takes it (#41). Field names match the API's. */
export type Correction =
  | { action: "edit"; id: string; text: string }
  | { action: "split"; id: string; parts: string[] }
  | { action: "merge"; id: string; other_id: string }
  | { action: "not_applicable"; id: string; reason: string }
  | { action: "restore"; id: string }
  | { action: "keep"; id: string }
  | { action: "move"; id: string; group_id: string }
  | {
      action: "add";
      text: string;
      group_id: string;
      priority: "must" | "should" | "may";
    };

/**
 * Saves one correction. `revision` is the one the screen loaded; if someone changed the
 * list since, the API answers 409 and nothing is saved.
 */
export async function saveCorrection(
  documentId: string,
  revision: number,
  correction: Correction,
  { call = api }: Pick<Options, "call"> = {},
): Promise<void> {
  await call(
    `/documents/${encodeURIComponent(documentId)}/requirements/corrections`,
    {
      method: "POST",
      body: JSON.stringify({ expected_revision: revision, ...correction }),
    },
  );
}
