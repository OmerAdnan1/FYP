"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";

import { AppHeader } from "@/components/ui/app-header";
import {
  api,
  ApiError,
  currentUser,
  type MeetingDetail,
  type User,
} from "@/lib/api";
import { formatHeldAt, formatOffset, SOURCE_LABELS } from "@/lib/meetings";

import {
  Message,
  PAGE_CLASS,
  SectionCard,
  SourceBadge,
  StateBadge,
} from "../ui";
import { FirefliesNotes } from "./fireflies-notes";
import { Initials } from "./initials";

type LoadState = "loading" | "ready" | "logged-out" | "not-found" | "error";

/** A meeting's header, transcript, details, participants and (for Fireflies) its own notes. */
export function MeetingView({
  params,
}: {
  params: Promise<{ meetingId: string }>;
}) {
  const { meetingId } = use(params);
  const [me, setMe] = useState<User | null>(null);
  const [meeting, setMeeting] = useState<MeetingDetail | null>(null);
  const [state, setState] = useState<LoadState>("loading");

  useEffect(() => {
    async function load() {
      try {
        const user = await currentUser();
        if (!user) {
          setState("logged-out");
          return;
        }
        setMe(user);
        setMeeting(await api<MeetingDetail>(`/meetings/${meetingId}`));
        setState("ready");
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          setState("logged-out");
        } else if (error instanceof ApiError && error.status === 404) {
          setState("not-found");
        } else {
          setState("error");
        }
      }
    }
    load();
  }, [meetingId]);

  return (
    <>
      <AppHeader
        breadcrumbs={[
          { label: "Meetings", href: "/meetings" },
          { label: meeting?.title ?? "Meeting" },
        ]}
        orgName={me?.org_name}
        userName={me?.name}
      />
      <main className={PAGE_CLASS}>
        <div>
          {state === "loading" && (
            <p className="text-sm text-gray-500">Loading the meeting…</p>
          )}
          {state === "not-found" && (
            <Message kind="error">
              This meeting doesn&apos;t exist, or belongs to another
              organization.
            </Message>
          )}
          {state === "error" && (
            <Message kind="error">
              Could not load the meeting. Check that the API is running.
            </Message>
          )}
          {state === "logged-out" && (
            <Message kind="info">
              You are not logged in.{" "}
              <Link href="/login" className="font-medium underline">
                Log in
              </Link>{" "}
              first.
            </Message>
          )}
        </div>

        {state === "ready" && meeting && <MeetingDetails meeting={meeting} />}
      </main>
    </>
  );
}

function MeetingDetails({ meeting }: { meeting: MeetingDetail }) {
  const hasNotes =
    meeting.reference_overview !== null ||
    meeting.reference_action_items.length > 0;
  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold">{meeting.title}</h1>
          <p className="mt-1 text-sm text-gray-500">
            {formatHeldAt(meeting.held_at)} · {meeting.counterpart.name}
          </p>
        </div>
        <div className="flex gap-2">
          <SourceBadge source={meeting.source} />
          <StateBadge state={meeting.state} />
        </div>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <SectionCard
            id="transcript-heading"
            title="Transcript"
            description={`Version ${meeting.transcript_version_no} · ${meeting.segments.length} lines`}
          >
            <ol className="space-y-4" data-testid="transcript">
              {meeting.segments.map((segment, position) => (
                <li key={position} className="flex gap-3">
                  <Initials name={segment.speaker_label} />
                  <div className="min-w-0 flex-1">
                    <p className="text-sm">
                      <span className="font-medium text-gray-900">
                        {segment.speaker_label}
                      </span>{" "}
                      <span className="font-mono text-xs text-gray-500">
                        {formatOffset(segment.start_ms)}
                      </span>
                    </p>
                    {/* Transcript text is data: shown as plain text, never as HTML (rule 6). */}
                    <p className="mt-0.5 text-sm leading-6 text-gray-700">
                      {segment.text}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
          </SectionCard>
        </div>

        <div className="space-y-6">
          <SectionCard id="details-heading" title="Details">
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
              <dt className="text-gray-500">Held</dt>
              <dd className="text-gray-900">{formatHeldAt(meeting.held_at)}</dd>
              <dt className="text-gray-500">Counterpart</dt>
              <dd className="text-gray-900">{meeting.counterpart.name}</dd>
              <dt className="text-gray-500">Source</dt>
              <dd className="text-gray-900">{SOURCE_LABELS[meeting.source]}</dd>
              <dt className="text-gray-500">Added</dt>
              <dd className="text-gray-900">
                {formatHeldAt(meeting.created_at)}
              </dd>
            </dl>
          </SectionCard>

          <SectionCard id="participants-heading" title="Participants">
            {meeting.participants.length === 0 ? (
              <p className="text-sm text-gray-500">
                No names in the transcript.
              </p>
            ) : (
              <ul className="space-y-3">
                {meeting.participants.map((person) => (
                  <li
                    key={`${person.name}-${person.email ?? ""}`}
                    className="flex items-center gap-3"
                  >
                    <Initials name={person.name} />
                    <div className="min-w-0 text-sm">
                      <p className="font-medium text-gray-900">{person.name}</p>
                      {person.email && (
                        <p className="truncate text-gray-500">{person.email}</p>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </SectionCard>

          {hasNotes && <FirefliesNotes meeting={meeting} />}
        </div>
      </div>
    </>
  );
}
