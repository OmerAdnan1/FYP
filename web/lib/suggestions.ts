/** Helpers for Suggestions (M10): what to ask about, and how proposals are described. */

import type { components } from "./api-types";
import { jobErrorMessage } from "./jobs";

export type Suggestion = components["schemas"]["SuggestionOut"];
export type SuggestScope = "selection" | "section" | "document";
export type Target = {
  section_key: string;
  passage?: { text: string };
};

/**
 * The targets for one request, or null when there is nothing to ask about yet. A passage
 * is sent as its text, cut from the section's saved `source` (the editor must have no
 * unsaved changes); the API finds it there, so positions never have to agree.
 */
export function targetsFor(
  scope: SuggestScope,
  selectedKey: string | null,
  selection: { start: number; end: number } | null,
  ticked: string[],
  source = "",
): Target[] | null {
  if (scope === "document") {
    return ticked.length > 0
      ? ticked.map((key) => ({ section_key: key }))
      : null;
  }
  if (!selectedKey) {
    return null;
  }
  if (scope === "section") {
    return [{ section_key: selectedKey }];
  }
  const text = selection ? source.slice(selection.start, selection.end) : "";
  if (!text.trim()) {
    return null;
  }
  return [{ section_key: selectedKey, passage: { text } }];
}

const WORST_FIRST = ["conflict", "gap", "partial", "supported"];

/** Claim states in words (never colour alone), worst first: "Claims: 1 conflict, 2 supported". */
export function claimSummary(claims: Record<string, unknown>[]): string {
  if (claims.length === 0) {
    return "No claims";
  }
  const parts = WORST_FIRST.map((state) => {
    const count = claims.filter((claim) => claim.state === state).length;
    return count > 0 ? `${count} ${state}` : "";
  }).filter(Boolean);
  return `Claims: ${parts.join(", ")}`;
}

/** Why a proposal can't be accepted, or "" when it can. */
export function problemMessage(state: string, code: string | null): string {
  if (state === "stale") {
    return "The text changed after you asked. Ask again.";
  }
  if (state !== "failed") {
    return "";
  }
  switch (code) {
    case "model_timeout":
      return "The model took too long. Try again.";
    case "model_refused":
      return "The model gave no usable answer. Try different wording.";
    case "model_unavailable":
      return "The model service could not be reached. Try again later.";
    case "no_valid_text":
      return "No proposal passed the checks (format, numbers, claims). Try a narrower request.";
    default:
      return jobErrorMessage(code);
  }
}
