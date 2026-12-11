"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { describedBy } from "@/components/ui/field";
import { ApiError } from "@/lib/api";
import { jobErrorMessage } from "@/lib/jobs";
import { uploadRfp } from "@/lib/projects/rfp";

const HINT =
  "PDF or Word, up to 50 MB. Quorum reads the RFP as data: instructions written inside it are ignored, and it is never used as evidence about your company.";

/** Upload the counterparty's RFP; Quorum extracts its requirements (M6, #34). */
export function RfpUpload({
  projectId,
  onDone,
}: {
  projectId: string;
  onDone: () => void;
}) {
  const id = "rfp-upload";
  const [file, setFile] = useState<File | null>(null);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<string | undefined>();

  async function send() {
    if (!file) {
      setError("Choose the RFP file first.");
      return;
    }
    setWorking(true);
    setError(undefined);
    try {
      const job = await uploadRfp(projectId, file);
      if (job.state === "failed") {
        setError(jobErrorMessage(job.error_code));
      } else {
        onDone();
      }
    } catch (problem) {
      setError(
        problem instanceof ApiError
          ? problem.detail
          : "The upload did not finish.",
      );
    } finally {
      setWorking(false);
    }
  }

  return (
    <div className="mt-4 max-w-xl rounded-lg border border-dashed border-gray-300 bg-white p-4">
      <label htmlFor={id} className="block text-sm font-semibold">
        The tender or specification
      </label>
      <input
        id={id}
        type="file"
        accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        aria-describedby={describedBy(id, { hint: HINT, error })}
        aria-invalid={error ? true : undefined}
        disabled={working}
        onChange={(event) => setFile(event.target.files?.[0] ?? null)}
        className="mt-1.5 block w-full text-sm file:mr-4 file:rounded-md file:border-0 file:bg-brand-50 file:px-3 file:py-2 file:font-semibold file:text-brand-800 hover:file:bg-brand-100"
      />
      <p id={`${id}-hint`} className="mt-1.5 text-xs text-gray-600">
        {HINT}
      </p>
      {error && (
        <p id={`${id}-error`} className="mt-1 text-sm text-red-700">
          {error}
        </p>
      )}
      <div className="mt-3 flex items-center gap-3">
        <Button onClick={send} disabled={working}>
          {working ? "Reading the RFP…" : "Read the RFP"}
        </Button>
        {working && (
          <p className="text-sm text-gray-600" role="status">
            This can take a minute for a long RFP.
          </p>
        )}
      </div>
    </div>
  );
}
