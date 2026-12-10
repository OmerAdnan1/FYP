"use client";

import { useEffect, useState } from "react";

import { api, ApiError, type Version } from "@/lib/api";
import type { components } from "@/lib/api-types";
import { coverageLines, isEmptyDraft } from "@/lib/generation";
import { type Job, jobErrorMessage, waitForJob } from "@/lib/jobs";

type Coverage = components["schemas"]["CoverageOut"];

/**
 * Generate (M7): on an empty draft its author can fill every section from the RFP's
 * requirements and company evidence. Every claim is checked; what has no evidence is left
 * as a Gap and every price, date and quantity as an input for a person to supply.
 * Afterwards, and on later visits, it shows how the draft covers the requirements.
 * The background worker (`python -m app.jobs.worker`) must be running.
 */
export function GeneratePanel({
  version,
  editable,
  onGenerated,
}: {
  version: Version;
  editable: boolean;
  onGenerated: (updated: Version) => void;
}) {
  const [running, setRunning] = useState(false);
  const [status, setStatus] = useState("");
  const [coverage, setCoverage] = useState<Coverage | null>(null);
  const empty = isEmptyDraft(version.sections);

  useEffect(() => {
    let current = true;
    api<Coverage>(`/documents/${version.document_id}/coverage`)
      .then((loaded) => current && setCoverage(loaded))
      .catch(() => current && setCoverage(null)); // 404: never generated; nothing to show
    return () => {
      current = false;
    };
  }, [version.document_id, version.head_sha]);

  async function generate() {
    setRunning(true);
    setStatus("Writing the first draft… this can take a few minutes.");
    try {
      const queued = await api<Job>(
        `/documents/${version.document_id}/generate`,
        { method: "POST" },
      );
      const job = await waitForJob(() => api<Job>(`/jobs/${queued.id}`), {
        timeoutMs: 15 * 60_000,
        onProgress: (current) => {
          if (current.state === "queued" && current.error_code) {
            setStatus(
              `${jobErrorMessage(current.error_code)} Trying again shortly…`,
            );
          }
        },
      });
      if (job.state !== "succeeded") {
        setStatus(jobErrorMessage(job.error_code));
        return;
      }
      onGenerated(await api<Version>(`/versions/${version.id}`));
      setStatus("The first draft is ready. Check every Gap and input.");
    } catch (error) {
      setStatus(
        error instanceof ApiError || error instanceof Error
          ? error.message
          : "Generate failed.",
      );
    } finally {
      setRunning(false);
    }
  }

  const lines = coverage ? coverageLines(coverage.counts) : [];
  if (!(editable && empty) && lines.length === 0 && !status) {
    return null;
  }

  return (
    <section aria-labelledby="generate-heading" className="flex flex-col gap-2">
      <h2 id="generate-heading" className="font-semibold">
        AI first draft
      </h2>
      {editable && empty && (
        <button
          type="button"
          onClick={generate}
          disabled={running}
          className="rounded bg-gray-900 px-3 py-1.5 text-sm text-white focus-visible:outline-2 disabled:opacity-50"
        >
          {running ? "Generating…" : "Generate first draft"}
        </button>
      )}
      <p role="status" aria-live="polite" className="text-sm text-gray-600">
        {status}
      </p>
      {lines.length > 0 && (
        <div data-testid="coverage-summary" className="text-sm">
          <p className="text-gray-600">Requirements covered:</p>
          <ul className="list-disc pl-5">
            {lines.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
