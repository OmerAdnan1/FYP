"use client";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { Requirement } from "@/lib/projects/types";

const KIND_LABELS: Record<Requirement["kind"], string> = {
  content: "Content",
  submission: "Submission",
  evaluation: "Evaluation",
};

const PRIORITY_LABELS = { must: "Must", should: "Should", may: "May" };

/** One requirement: clause, text (select it to see it in the RFP), kind, priority. */
export function RequirementRow({
  requirement: r,
  selected,
  onSelect,
  onKeepAsIs,
  onEdit,
}: {
  requirement: Requirement;
  selected: boolean;
  onSelect: () => void;
  onKeepAsIs: () => void;
  onEdit: () => void;
}) {
  const needsCheck = Boolean(r.unclear) && !r.keptAsIs && !r.notApplicable;
  const background = selected ? "bg-brand-50" : needsCheck ? "bg-amber-50" : "";

  return (
    <li
      data-testid="requirement-row"
      className={`grid grid-cols-[5.5rem_1fr_6rem_4rem] gap-3 px-4 py-3 text-sm ${background}`}
    >
      <span className="font-semibold text-gray-700">{r.clause}</span>
      <div>
        <button
          type="button"
          aria-pressed={selected}
          onClick={onSelect}
          className="text-left hover:underline focus-visible:outline-2 focus-visible:outline-brand-500"
        >
          {r.text}
        </button>
        <RowNotes requirement={r} onKeepAsIs={onKeepAsIs} onEdit={onEdit} />
      </div>
      <span className="text-gray-600">{KIND_LABELS[r.kind]}</span>
      <span>
        <Badge>{r.priority ? PRIORITY_LABELS[r.priority] : "n/a"}</Badge>
      </span>
    </li>
  );
}

function RowNotes({
  requirement: r,
  onKeepAsIs,
  onEdit,
}: {
  requirement: Requirement;
  onKeepAsIs: () => void;
  onEdit: () => void;
}) {
  const origin =
    r.origin === "split"
      ? `Split from ${r.splitFrom} by you`
      : r.origin === "edited"
        ? "Edited by you"
        : r.origin === "added"
          ? "Added by you, not from the RFP"
          : null;
  return (
    <>
      {origin && <p className="text-xs text-gray-600">{origin}</p>}
      {r.notApplicable && (
        <p className="mt-1 text-xs text-gray-600">
          <Badge tone="gap">Not applicable</Badge> {r.notApplicable}
        </p>
      )}
      {r.unclear && !r.notApplicable && (
        <p className="mt-1 flex flex-wrap items-center gap-2 text-xs">
          <Badge tone="warning">Unclear: {r.unclear}</Badge>
          {r.keptAsIs ? (
            <span className="text-gray-600">Kept as is by you</span>
          ) : (
            <>
              <Button variant="link" className="text-xs" onClick={onKeepAsIs}>
                Keep as is
              </Button>
              <span aria-hidden="true">·</span>
              <Button variant="link" className="text-xs" onClick={onEdit}>
                Edit
              </Button>
            </>
          )}
        </p>
      )}
    </>
  );
}
