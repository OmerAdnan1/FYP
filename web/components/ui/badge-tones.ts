export type BadgeTone =
  "neutral" | "brand" | "success" | "warning" | "danger" | "gap";

/** Tailwind classes for each tone. Gap is a dashed outline, as in the mockups. */
export const BADGE_TONE_CLASSES: Record<BadgeTone, string> = {
  neutral: "bg-gray-100 text-gray-700",
  brand: "bg-brand-50 text-brand-800",
  success: "bg-green-50 text-green-800",
  warning: "bg-amber-50 text-amber-800",
  danger: "bg-red-50 text-red-800",
  gap: "border border-dashed border-gray-500 bg-white text-gray-800",
};

/** The claim states from the report (rule 3). Uncertain is used by Meeting only. */
export const CLAIM_STATES = [
  "Supported",
  "Partial",
  "Conflict",
  "Gap",
  "Uncertain",
] as const;

export type ClaimState = (typeof CLAIM_STATES)[number];

const CLAIM_TONES: Record<ClaimState, BadgeTone> = {
  Supported: "success",
  Partial: "warning",
  Conflict: "danger",
  Gap: "gap",
  Uncertain: "warning",
};

/** A claim state's badge: always its exact name, never colour alone. */
export function claimBadge(state: ClaimState): {
  label: ClaimState;
  tone: BadgeTone;
} {
  return { label: state, tone: CLAIM_TONES[state] };
}
