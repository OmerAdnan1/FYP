"use client";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { describedBy } from "@/components/ui/field";
import type { RfpFile } from "@/lib/projects/brief";

const HINT =
  "PDF or Word, up to 50 MB. Quorum reads the RFP as data: instructions written inside it are ignored, and it is never used as evidence about your company.";

/**
 * "The tender or specification" (mockup p3). Takes only the file's name and size; the
 * browser never reads its text, and on demo data nothing is uploaded.
 */
export function RfpFileField({
  file,
  detail,
  error,
  onChange,
}: {
  file: RfpFile | null;
  /** The line under the file name, e.g. "15 pages · read and indexed as an RFP". */
  detail: string;
  error?: string;
  onChange: (file: RfpFile | null) => void;
}) {
  const id = "rfp-file";
  return (
    <div>
      {file ? (
        <p className="block text-sm font-semibold">
          The tender or specification
        </p>
      ) : (
        <label htmlFor={id} className="block text-sm font-semibold">
          The tender or specification
        </label>
      )}

      <div
        className={`mt-1.5 rounded-lg border border-dashed bg-white p-4 ${error ? "border-red-600" : "border-gray-300"}`}
      >
        {file ? (
          <div className="flex items-center gap-4" data-testid="rfp-file">
            <span
              aria-hidden="true"
              className="flex h-12 w-10 items-end justify-center rounded bg-brand-50 pb-1 text-[10px] font-bold text-brand-800"
            >
              {file.name.toLowerCase().endsWith(".pdf") ? "PDF" : "DOCX"}
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold">{file.name}</p>
              <p className="text-xs text-gray-600">{detail}</p>
            </div>
            {!error && <Badge tone="success">✓ Ready</Badge>}
            <Button variant="link" onClick={() => onChange(null)}>
              Replace<span className="sr-only"> {file.name}</span>
            </Button>
          </div>
        ) : (
          <input
            id={id}
            type="file"
            accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            aria-describedby={describedBy(id, { hint: HINT, error })}
            aria-invalid={error ? true : undefined}
            onChange={(event) => {
              const chosen = event.target.files?.[0];
              onChange(
                chosen ? { name: chosen.name, size: chosen.size } : null,
              );
            }}
            className="block w-full text-sm file:mr-4 file:rounded-md file:border-0 file:bg-brand-50 file:px-3 file:py-2 file:font-semibold file:text-brand-800 hover:file:bg-brand-100"
          />
        )}
      </div>
      <p id={`${id}-hint`} className="mt-1.5 text-xs text-gray-600">
        {HINT}
      </p>
      {error && (
        <p id={`${id}-error`} className="mt-1 text-sm text-red-700">
          {error}
        </p>
      )}
    </div>
  );
}
