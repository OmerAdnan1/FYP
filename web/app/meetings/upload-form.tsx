"use client";

import Link from "next/link";
import { useState } from "react";

import { buttonClassName } from "@/components/ui/button";
import { Field, inputClassName } from "@/components/ui/field";
import { api, type Counterpart, type MeetingImported } from "@/lib/api";
import { localInputToIso, type Outcome, uploadMeeting } from "@/lib/meetings";

import { CounterpartSelect } from "./counterpart-select";
import { Message, SectionCard } from "./ui";

/** Upload a transcript file (.vtt or .srt) with its counterpart. Saved at once, no Job. */
export function UploadForm({
  counterparts,
  onUploaded,
}: {
  counterparts: Counterpart[];
  onUploaded: () => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [counterpartId, setCounterpartId] = useState("");
  const [heldAt, setHeldAt] = useState("");
  const [uploading, setUploading] = useState(false);
  const [outcome, setOutcome] = useState<Outcome | null>(null);

  async function upload(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file) {
      return;
    }
    setUploading(true);
    setOutcome(null);
    const form = new FormData();
    form.append("file", file);
    form.append("counterpart_id", counterpartId);
    const heldAtIso = localInputToIso(heldAt);
    if (heldAtIso) {
      form.append("held_at", heldAtIso);
    }
    const result = await uploadMeeting(() =>
      api<MeetingImported>("/meetings/upload", { method: "POST", body: form }),
    );
    setOutcome(result);
    setUploading(false);
    if (result.ok) {
      onUploaded();
    }
  }

  return (
    <SectionCard
      id="upload-heading"
      title="Upload a transcript"
      description="A .vtt or .srt file, as Zoom, Teams and most tools export."
    >
      <form onSubmit={upload} className="grid gap-4 sm:grid-cols-2">
        <Field id="upload-file" label="File">
          <input
            id="upload-file"
            type="file"
            required
            accept=".vtt,.srt"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            className="w-full text-sm text-gray-700 file:mr-3 file:rounded-md file:border-0 file:bg-brand-50 file:px-3 file:py-2 file:text-sm file:font-semibold file:text-brand-800 hover:file:bg-brand-100"
          />
        </Field>
        <CounterpartSelect
          id="upload-counterpart"
          counterparts={counterparts}
          value={counterpartId}
          onChange={setCounterpartId}
        />
        <Field id="upload-held-at" label="Held on (optional)">
          <input
            id="upload-held-at"
            type="datetime-local"
            value={heldAt}
            onChange={(event) => setHeldAt(event.target.value)}
            className={inputClassName(false)}
          />
        </Field>
        <button
          type="submit"
          disabled={uploading || counterparts.length === 0}
          className={`${buttonClassName("primary")} self-end`}
        >
          {uploading ? "Uploading…" : "Upload"}
        </button>
        {outcome && (
          <div className="sm:col-span-2">
            <Message kind={outcome.ok ? "success" : "error"}>
              {outcome.message}{" "}
              {outcome.ok && (
                <Link
                  href={`/meetings/${outcome.meetingId}`}
                  className="font-semibold underline"
                >
                  Open the meeting
                </Link>
              )}
            </Message>
          </div>
        )}
      </form>
    </SectionCard>
  );
}
