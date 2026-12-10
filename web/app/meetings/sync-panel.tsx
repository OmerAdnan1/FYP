"use client";

import { useState } from "react";

import { buttonClassName } from "@/components/ui/button";
import {
  api,
  ApiError,
  type Counterpart,
  type FirefliesMeeting,
} from "@/lib/api";
import type { Job } from "@/lib/jobs";
import { formatHeldAt, importMeeting } from "@/lib/meetings";

import { CounterpartSelect } from "./counterpart-select";
import { EmptyState, Message, SectionCard } from "./ui";

/**
 * "Sync now": the finished Fireflies meetings this organization hasn't imported yet. Each one
 * needs a counterpart before it can be imported. Import runs as a background Job, so the
 * worker (`python -m app.jobs.worker`) must be running.
 */
export function SyncPanel({
  counterparts,
  onImported,
}: {
  counterparts: Counterpart[];
  onImported: () => void;
}) {
  const [meetings, setMeetings] = useState<FirefliesMeeting[] | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [message, setMessage] = useState("");
  const [notice, setNotice] = useState("");

  async function sync() {
    setSyncing(true);
    setMessage("");
    setNotice("");
    try {
      setMeetings(await api<FirefliesMeeting[]>("/meetings/fireflies"));
    } catch (error) {
      setMeetings(null);
      setMessage(
        error instanceof ApiError
          ? error.detail
          : "Could not reach Fireflies. Check that the API is running.",
      );
    } finally {
      setSyncing(false);
    }
  }

  function imported(meeting: FirefliesMeeting, outcomeMessage: string) {
    // The row leaves the list, so its result is shown here instead.
    setNotice(`${meeting.title}: ${outcomeMessage}`);
    setMeetings((current) =>
      (current ?? []).filter(
        (other) => other.fireflies_id !== meeting.fireflies_id,
      ),
    );
    onImported();
  }

  return (
    <SectionCard
      id="sync-heading"
      title="Fireflies"
      description="Finished calls not yet in Quorum."
      action={
        <button
          type="button"
          onClick={sync}
          disabled={syncing}
          className={buttonClassName("primary", "sm")}
        >
          {syncing ? "Syncing…" : "Sync now"}
        </button>
      }
    >
      <div className="space-y-3">
        {message && <Message kind="error">{message}</Message>}
        {notice && <Message kind="success">{notice}</Message>}
        {meetings === null && !message && (
          <p className="text-sm text-gray-500">
            Press Sync now to see your recent Fireflies meetings.
          </p>
        )}
        {meetings !== null && meetings.length === 0 && (
          <EmptyState>No new Fireflies meetings to import.</EmptyState>
        )}
        {meetings !== null && meetings.length > 0 && (
          <ul
            className="-mx-5 max-h-96 divide-y divide-gray-100 overflow-y-auto border-y border-gray-100"
            data-testid="fireflies-list"
          >
            {meetings.map((meeting) => (
              <SyncRow
                key={meeting.fireflies_id}
                meeting={meeting}
                counterparts={counterparts}
                onImported={(outcomeMessage) =>
                  imported(meeting, outcomeMessage)
                }
              />
            ))}
          </ul>
        )}
      </div>
    </SectionCard>
  );
}

function SyncRow({
  meeting,
  counterparts,
  onImported,
}: {
  meeting: FirefliesMeeting;
  counterparts: Counterpart[];
  onImported: (message: string) => void;
}) {
  const [counterpartId, setCounterpartId] = useState("");
  const [importing, setImporting] = useState(false);
  const [message, setMessage] = useState("");

  async function start(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setImporting(true);
    setMessage("");
    const outcome = await importMeeting(
      () =>
        api<Job>("/meetings/import", {
          method: "POST",
          body: JSON.stringify({
            fireflies_id: meeting.fireflies_id,
            counterpart_id: counterpartId,
          }),
        }),
      (jobId) => api<Job>(`/jobs/${jobId}`),
    );
    setImporting(false);
    if (outcome.ok) {
      onImported(outcome.message);
    } else {
      setMessage(outcome.message);
    }
  }

  return (
    <li className="px-5 py-3">
      <div className="flex flex-wrap items-center gap-3">
        <div className="min-w-0 flex-1 basis-40">
          <p className="truncate font-medium text-gray-900">{meeting.title}</p>
          <p className="mt-0.5 text-xs text-gray-500">
            {formatHeldAt(meeting.held_at)}
            {meeting.participants.length > 0 &&
              ` · ${meeting.participants.length} participant${meeting.participants.length === 1 ? "" : "s"}`}
          </p>
        </div>
        <form onSubmit={start} className="flex items-center gap-2">
          <CounterpartSelect
            id={`counterpart-${meeting.fireflies_id}`}
            counterparts={counterparts}
            value={counterpartId}
            onChange={setCounterpartId}
            label={`Counterpart for "${meeting.title}"`}
            hideLabel
          />
          <button
            type="submit"
            disabled={importing || counterparts.length === 0}
            className={buttonClassName("secondary", "sm")}
          >
            {importing ? "Importing…" : "Import"}
          </button>
          <span role="status" aria-live="polite" className="sr-only">
            {importing ? `Importing ${meeting.title}` : ""}
          </span>
        </form>
      </div>
      {message && (
        <div className="mt-2">
          <Message kind="error">{message}</Message>
        </div>
      )}
    </li>
  );
}
