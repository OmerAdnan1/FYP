"use client";

import { useState } from "react";

import { API_URL, api } from "@/lib/api";
import { type Job, jobErrorMessage, waitForJob } from "@/lib/jobs";

type Format = "docx" | "pdf";
const LABELS: Record<Format, string> = { docx: "Word", pdf: "PDF" };

type Ready = { format: Format; url: string };

/**
 * Export the version to Word or PDF. The API queues a render Job (or answers from its
 * cache at once); this waits for it and then offers the file. The background worker
 * (`python -m app.jobs.worker`) must be running for a new render.
 */
export function ExportButtons({ versionId }: { versionId: string }) {
  const [running, setRunning] = useState<Format | null>(null);
  const [status, setStatus] = useState("");
  const [ready, setReady] = useState<Ready | null>(null);

  async function exportAs(format: Format) {
    setRunning(format);
    setReady(null);
    setStatus(`Preparing the ${LABELS[format]} file…`);
    try {
      const queued = await api<Job>(
        `/versions/${versionId}/render?format=${format}`,
        { method: "POST" },
      );
      const job = await waitForJob(() => api<Job>(`/jobs/${queued.id}`), {
        onProgress: (current) => {
          if (current.state === "queued" && current.error_code) {
            setStatus("The render failed; trying again…");
          }
        },
      });
      const outputId = job.result?.render_output_id;
      if (job.state !== "succeeded" || typeof outputId !== "string") {
        setStatus(jobErrorMessage(job.error_code));
        return;
      }
      setReady({
        format,
        url: `${API_URL}/render-outputs/${outputId}/file`,
      });
      setStatus("");
    } catch (error) {
      // ApiError carries the API's message; any other Error is a network or timeout one.
      setStatus(error instanceof Error ? error.message : "The export failed.");
    } finally {
      setRunning(null);
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      <span className="text-gray-600">Export:</span>
      {(Object.keys(LABELS) as Format[]).map((format) => (
        <button
          key={format}
          type="button"
          onClick={() => exportAs(format)}
          disabled={running !== null}
          className="rounded border px-3 py-1 hover:bg-gray-50 focus-visible:outline-2 disabled:opacity-50"
        >
          {LABELS[format]}
        </button>
      ))}
      {ready && (
        <a
          href={ready.url}
          className="text-blue-700 underline"
          data-testid="export-download"
        >
          Download the {LABELS[ready.format]} file
        </a>
      )}
      <span role="status" aria-live="polite" className="text-gray-600">
        {status}
      </span>
    </div>
  );
}
