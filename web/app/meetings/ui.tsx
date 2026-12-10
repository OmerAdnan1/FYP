import type { ReactNode } from "react";

import { Badge } from "@/components/ui/badge";
import type { BadgeTone } from "@/components/ui/badge-tones";
import { Card } from "@/components/ui/card";
import type { MeetingSource, MeetingState } from "@/lib/api";
import { SOURCE_LABELS, STATE_LABELS } from "@/lib/meetings";

/*
 * Meeting-specific pieces built on the shared design system (`components/ui`). Anything
 * general (header, card, buttons, fields, badges) comes from there.
 */

/** A shared Card with a heading, an optional line under it and an optional button. */
export function SectionCard({
  id,
  title,
  description,
  action,
  children,
}: {
  id: string;
  title: string;
  description?: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <Card aria-labelledby={id}>
      <div className="flex items-start justify-between gap-4 border-b border-gray-200 px-5 py-4">
        <div>
          <h2 id={id} className="text-base font-semibold text-gray-900">
            {title}
          </h2>
          {description && (
            <p className="mt-0.5 text-sm text-gray-600">{description}</p>
          )}
        </div>
        {action}
      </div>
      <div className="px-5 py-4">{children}</div>
    </Card>
  );
}

const STATE_TONES: Record<MeetingState, BadgeTone> = {
  imported: "neutral",
  transcript_checked: "brand",
  extracted: "brand",
  draft: "warning",
  in_review: "brand",
  approved: "success",
  rejected: "danger",
};

/** A meeting's state, always named in text (colour only helps). */
export function StateBadge({ state }: { state: MeetingState }) {
  return <Badge tone={STATE_TONES[state]}>{STATE_LABELS[state]}</Badge>;
}

export function SourceBadge({ source }: { source: MeetingSource }) {
  return (
    <Badge tone={source === "fireflies" ? "brand" : "neutral"}>
      {SOURCE_LABELS[source]}
    </Badge>
  );
}

/** A result line: errors are announced at once, other messages politely. */
export function Message({
  kind,
  children,
}: {
  kind: "error" | "success" | "info";
  children: ReactNode;
}) {
  const tone = {
    error: "border-red-200 bg-red-50 text-red-800",
    success: "border-green-200 bg-green-50 text-green-800",
    info: "border-gray-200 bg-white text-gray-700",
  }[kind];
  return (
    <p
      role={kind === "error" ? "alert" : "status"}
      className={`rounded-md border px-3 py-2 text-sm ${tone}`}
    >
      {children}
    </p>
  );
}

/** A dashed box for "nothing here yet". */
export function EmptyState({ children }: { children: ReactNode }) {
  return (
    <div className="rounded-md border border-dashed border-gray-300 px-4 py-8 text-center text-sm text-gray-600">
      {children}
    </div>
  );
}

/** The content column under the header, the same width as the Projects screen. */
export const PAGE_CLASS = "mx-auto max-w-5xl px-6 py-10";
