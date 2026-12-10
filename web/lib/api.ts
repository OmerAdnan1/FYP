import type { components } from "./api-types";

type Schemas = components["schemas"];
export type User = Schemas["UserOut"];
export type Version = Schemas["VersionOut"];
export type Section = Schemas["SectionOut"];
export type DocumentSummary = Schemas["DocumentOut"];
export type Commit = Schemas["CommitOut"];
export type Asset = Schemas["AssetOut"];
export type Comparison = Schemas["CompareOut"];
export type SectionChange = Schemas["SectionChangeOut"];
export type Comment = Schemas["CommentOut"];
export type LastReviewed = Schemas["LastReviewedOut"];
export type Counterpart = Schemas["Counterpart"];
export type MeetingSummary = Schemas["MeetingSummary"];
export type MeetingDetail = Schemas["MeetingDetail"];
export type MeetingImported = Schemas["MeetingImported"];
export type MeetingSource = Schemas["MeetingSource"];
export type MeetingState = Schemas["MeetingState"];
export type FirefliesMeeting = Schemas["FirefliesMeeting"];

/** One reason the format check refused a save (shown next to the section). */
export type FormatProblem = { section: string | null; message: string };

export const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
    public problems: FormatProblem[] = [],
  ) {
    super(detail);
  }
}

/**
 * Calls the Quorum API with the session cookie. Throws ApiError on a non-2xx response,
 * carrying the API's message and, for a format problem, the list of problems.
 */
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  // FormData sets its own multipart Content-Type; everything else here is JSON.
  const headers =
    typeof init.body === "string"
      ? { "Content-Type": "application/json", ...init.headers }
      : init.headers;
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    credentials: "include",
    headers,
  });
  if (!response.ok) {
    throw await toApiError(response);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

/** The current user, or null when nobody is logged in. */
export async function currentUser(): Promise<User | null> {
  try {
    return await api<User>("/auth/me");
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      return null;
    }
    throw error;
  }
}

export function assetUrl(versionId: string, name: string): string {
  return `${API_URL}/versions/${versionId}/assets/${encodeURIComponent(name)}`;
}

async function toApiError(response: Response): Promise<ApiError> {
  try {
    const body = (await response.json()) as {
      detail?: unknown;
      problems?: FormatProblem[];
    };
    // A validation error from FastAPI has a list as its detail; keep the message plain.
    const detail =
      typeof body.detail === "string"
        ? body.detail
        : "The request was not valid.";
    return new ApiError(response.status, detail, body.problems ?? []);
  } catch {
    return new ApiError(
      response.status,
      `Request failed (${response.status}).`,
    );
  }
}
