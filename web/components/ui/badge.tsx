import type { ReactNode } from "react";

import {
  BADGE_TONE_CLASSES,
  claimBadge,
  type BadgeTone,
  type ClaimState,
} from "./badge-tones";

/** A small rounded label: states, counts and tags. The text always says what it is. */
export function Badge({
  tone = "neutral",
  children,
  className = "",
}: {
  tone?: BadgeTone;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ${BADGE_TONE_CLASSES[tone]} ${className}`}
    >
      {children}
    </span>
  );
}

/** A claim state with its exact name (rule 3). */
export function ClaimBadge({ state }: { state: ClaimState }) {
  const { label, tone } = claimBadge(state);
  return <Badge tone={tone}>{label}</Badge>;
}
