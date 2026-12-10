import {
  type MeetingImported,
  type MeetingSource,
  type MeetingState,
} from "./api";
import { type Job, jobErrorMessage, waitForJob } from "./jobs";

/** What the screen says after an Import or an Upload. */
export type Outcome =
  | { ok: true; meetingId: string; message: string }
  | { ok: false; message: string };

type WaitOptions = Parameters<typeof waitForJob>[1];

/**
 * Starts a Fireflies import Job and waits for it. `startImport` is POST /meetings/import and
 * `fetchJob` is GET /jobs/{id}; both are passed in so tests can fake them.
 */
export async function importMeeting(
  startImport: () => Promise<Job>,
  fetchJob: (jobId: string) => Promise<Job>,
  waitOptions?: WaitOptions,
): Promise<Outcome> {
  try {
    const queued = await startImport();
    const job = await waitForJob(() => fetchJob(queued.id), waitOptions);
    const meetingId = job.result?.meeting_id;
    if (job.state !== "succeeded" || typeof meetingId !== "string") {
      return { ok: false, message: jobErrorMessage(job.error_code) };
    }
    return saved(meetingId, job.result?.already_imported === true, "Imported.");
  } catch (error) {
    return { ok: false, message: errorMessage(error, "The import failed.") };
  }
}

/** Sends an uploaded transcript (POST /meetings/upload) and says what happened. */
export async function uploadMeeting(
  send: () => Promise<MeetingImported>,
): Promise<Outcome> {
  try {
    const result = await send();
    return saved(result.meeting_id, result.already_imported, "Uploaded.");
  } catch (error) {
    return { ok: false, message: errorMessage(error, "The upload failed.") };
  }
}

function saved(
  meetingId: string,
  alreadyImported: boolean,
  newMessage: string,
): Outcome {
  const message = alreadyImported ? "Already in Quorum." : newMessage;
  return { ok: true, meetingId, message };
}

/** The API's own message (ApiError is an Error), or a plain fallback: never a raw error object. */
function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof Error) {
    return error.message;
  }
  return fallback;
}

export const SOURCE_LABELS: Record<MeetingSource, string> = {
  fireflies: "Fireflies",
  upload: "Upload",
};

export const STATE_LABELS: Record<MeetingState, string> = {
  imported: "Imported",
  transcript_checked: "Transcript checked",
  extracted: "Outcomes extracted",
  draft: "Draft",
  in_review: "In review",
  approved: "Approved",
  rejected: "Rejected",
};

/** "1 Dec 2026, 10:00" in the viewer's time zone (or the one given, for tests). */
export function formatHeldAt(iso: string, timeZone?: string): string {
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZone,
  }).format(new Date(iso));
}

/** A time within the call: "01:02", or "1:02:03" once past an hour. */
export function formatOffset(ms: number): string {
  const totalSeconds = Math.floor(ms / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  const mmss = `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
  return hours > 0 ? `${hours}:${mmss}` : mmss;
}

/**
 * A date picker gives local time without a zone ("2026-12-01T10:00"); the API needs a full
 * timestamp. Empty means "not given".
 */
export function localInputToIso(value: string): string | null {
  return value ? new Date(value).toISOString() : null;
}
