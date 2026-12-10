"use client";

import Link from "next/link";
import { useState } from "react";

import { api, type Counterpart, type MeetingImported } from "@/lib/api";
import { localInputToIso, type Outcome, uploadMeeting } from "@/lib/meetings";

import { CounterpartSelect } from "./counterpart-select";
import { buttonPrimary, Card, fieldInput, fieldLabel, Message } from "./ui";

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
    <Card
      id="upload-heading"
      title="Upload a transcript"
      description="A .vtt or .srt file, as Zoom, Teams and most tools export."
    >
      <form onSubmit={upload} className="grid gap-3 sm:grid-cols-2">
        <label className={fieldLabel}>
          File
          <input
            type="file"
            required
            accept=".vtt,.srt"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            className="text-sm font-normal text-slate-700 file:mr-3 file:rounded-lg file:border-0 file:bg-indigo-50 file:px-3 file:py-2 file:text-sm file:font-medium file:text-indigo-700 hover:file:bg-indigo-100"
          />
        </label>
        <CounterpartSelect
          counterparts={counterparts}
          value={counterpartId}
          onChange={setCounterpartId}
        />
        <label className={fieldLabel}>
          <span>
            Held on{" "}
            <span className="font-normal text-slate-500">(optional)</span>
          </span>
          <input
            type="datetime-local"
            value={heldAt}
            onChange={(event) => setHeldAt(event.target.value)}
            className={fieldInput}
          />
        </label>
        <button
          type="submit"
          disabled={uploading || counterparts.length === 0}
          className={`${buttonPrimary} self-end`}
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
                  className="font-medium underline"
                >
                  Open the meeting
                </Link>
              )}
            </Message>
          </div>
        )}
      </form>
    </Card>
  );
}
