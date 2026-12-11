"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";
import { jobErrorMessage } from "@/lib/jobs";
import { includeSection } from "@/lib/projects/rfp";
import type { SkippedSection } from "@/lib/projects/types";

/**
 * "Sections we skipped" (M6 plan step 4, #36): the reading only skips sections it is sure
 * are boilerplate, and lists them so the author can disagree and bring one back.
 */
export function SkippedSections({
  projectId,
  sections,
  canInclude,
  onIncluded,
}: {
  projectId: string;
  sections: SkippedSection[];
  /** False on demo data and for reviewers: the list is shown, the buttons are not. */
  canInclude: boolean;
  onIncluded: () => void;
}) {
  const [workingOn, setWorkingOn] = useState<string | null>(null);
  const [error, setError] = useState<string | undefined>();

  if (sections.length === 0) return null;

  async function include(sectionId: string) {
    setWorkingOn(sectionId);
    setError(undefined);
    try {
      const job = await includeSection(projectId, sectionId);
      if (job.state === "failed") setError(jobErrorMessage(job.error_code));
      else onIncluded();
    } catch (problem) {
      setError(
        problem instanceof ApiError
          ? problem.detail
          : "That section could not be read.",
      );
    } finally {
      setWorkingOn(null);
    }
  }

  return (
    <section
      aria-labelledby="skipped-heading"
      className="rounded-lg border border-gray-200 bg-white p-4"
      data-testid="skipped-sections"
    >
      <h2 id="skipped-heading" className="font-semibold">
        Sections we skipped
      </h2>
      <p className="mt-1 text-sm text-gray-600">
        These looked like boilerplate, so no requirements were taken from them.
        Include one if it asks for something.
      </p>
      <ul className="mt-3 divide-y divide-gray-100">
        {sections.map((section) => (
          <li
            key={section.sectionId}
            className="flex items-center justify-between gap-4 py-2"
          >
            <div className="min-w-0">
              <p className="truncate text-sm font-medium">
                {[section.clause, section.heading].filter(Boolean).join(" ")}
              </p>
              <p className="text-xs text-gray-600">
                {section.page !== null ? `p. ${section.page} · ` : ""}
                {section.reason}
              </p>
            </div>
            {canInclude && (
              <Button
                variant="secondary"
                disabled={workingOn !== null}
                onClick={() => include(section.sectionId)}
              >
                {workingOn === section.sectionId ? "Reading…" : "Include"}
                <span className="sr-only"> {section.heading}</span>
              </Button>
            )}
          </li>
        ))}
      </ul>
      {error && (
        <p className="mt-2 text-sm text-red-700" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
