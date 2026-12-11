"use client";

import type { Correction } from "@/lib/projects/rfp";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { rfpPageUrl } from "@/lib/projects/rfp";
import type {
  Requirement,
  RequirementGroup,
  RfpExcerpt,
} from "@/lib/projects/types";

import { Action, ACTION_LABELS, ActionForm } from "./requirement-actions";

/**
 * "In the RFP" (mockup p5): the selected requirement's clause in the RFP, shown as
 * text only (the RFP is data, never instructions: rule 6), and what a person can do.
 */
export function RfpClausePanel({
  documentId,
  requirement,
  excerpts,
  list,
  groups,
  action,
  onAction,
  onApply,
  onRestore,
}: {
  /** The project's document, for the RFP page picture; null on demo data (no file). */
  documentId: string | null;
  requirement: Requirement | null;
  excerpts: RfpExcerpt[];
  list: Requirement[];
  groups: RequirementGroup[];
  action: Action | null;
  onAction: (action: Action | null) => void;
  /** The new list, and the same change for the API to save (#41). */
  onApply: (list: Requirement[], correction: Correction) => void;
  onRestore: (id: string) => void;
}) {
  if (!requirement) {
    return (
      <Card className="p-5 text-sm text-gray-600">
        Pick a requirement to see it in the RFP and correct it.
      </Card>
    );
  }
  const source = requirement.source;
  const pageUrl = documentId ? rfpPageUrl(documentId, source) : null;
  // An excerpt holds the clauses around this one; find the one that contains it.
  const excerpt =
    source &&
    excerpts.find(
      (e) =>
        e.page === source.page &&
        e.lines.some((line) => line.label === source.clause),
    );

  return (
    <Card className="space-y-4 p-5" aria-labelledby="in-the-rfp">
      <div className="flex items-baseline justify-between gap-2">
        <h2 id="in-the-rfp" className="font-semibold">
          In the RFP
        </h2>
        {source && (
          <p className="text-xs text-gray-600">
            {source.page !== null ? `Page ${source.page} · ` : ""}clause{" "}
            {source.clause}
          </p>
        )}
      </div>

      {!source && (
        <p className="text-sm text-gray-600">
          You added this requirement. It isn&apos;t in the RFP.
        </p>
      )}
      {pageUrl && (
        // eslint-disable-next-line @next/next/no-img-element -- an API image behind the session cookie, not a static asset
        <img
          src={pageUrl}
          alt={`RFP page ${source?.page} with clause ${source?.clause} boxed in red`}
          className="w-full rounded border border-gray-200"
          loading="lazy"
        />
      )}
      {source && !excerpt && !pageUrl && (
        <p className="text-sm text-gray-600">
          The demo data has no RFP text for clause {source.clause}.
        </p>
      )}
      {excerpt && (
        <div className="rounded-lg bg-gray-50 p-3 text-sm">
          <p className="font-semibold">{excerpt.heading}</p>
          {excerpt.lines.map((line) => (
            <p key={line.label} className="mt-2 text-gray-700">
              {line.label === source?.clause ? (
                <mark className="bg-amber-200">
                  ({line.label}) {line.text}
                </mark>
              ) : (
                `(${line.label}) ${line.text}`
              )}
            </p>
          ))}
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        {(Object.keys(ACTION_LABELS) as Action[])
          .filter((a) => a !== "not-applicable" || !requirement.notApplicable)
          .map((a) => (
            <Button
              key={a}
              variant="secondary"
              size="sm"
              aria-pressed={action === a}
              onClick={() => onAction(action === a ? null : a)}
            >
              {ACTION_LABELS[a]}
            </Button>
          ))}
        {requirement.notApplicable && (
          <Button
            variant="secondary"
            size="sm"
            onClick={() => onRestore(requirement.id)}
          >
            It applies after all
          </Button>
        )}
      </div>

      {action && (
        <ActionForm
          // A new form for each requirement and action, so it starts from their values.
          key={`${requirement.id}-${action}`}
          action={action}
          requirement={requirement}
          list={list}
          groups={groups}
          onApply={onApply}
          onCancel={() => onAction(null)}
        />
      )}
    </Card>
  );
}
