import Link from "next/link";

import type { MeetingSummary } from "@/lib/api";
import { formatHeldAt } from "@/lib/meetings";

import { EmptyState, SectionCard, SourceBadge, StateBadge } from "./ui";

/** The organization's meetings, newest first (the API sorts them). */
export function MeetingList({ meetings }: { meetings: MeetingSummary[] }) {
  return (
    <SectionCard
      id="meetings-heading"
      title="All meetings"
      description={`${meetings.length} meeting${meetings.length === 1 ? "" : "s"}, the most recent first.`}
    >
      {meetings.length === 0 ? (
        <EmptyState>
          No meetings yet. Sync from Fireflies or upload a transcript.
        </EmptyState>
      ) : (
        <ul
          className="-mx-5 -my-4 divide-y divide-gray-100"
          data-testid="meeting-list"
        >
          {meetings.map((meeting) => (
            <li key={meeting.id}>
              <Link
                href={`/meetings/${meeting.id}`}
                className="flex items-center gap-4 px-5 py-4 hover:bg-gray-50 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand-500"
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium text-gray-900">
                    {meeting.title}
                  </p>
                  <p className="mt-0.5 text-sm text-gray-500">
                    {formatHeldAt(meeting.held_at)} · {meeting.counterpart.name}
                  </p>
                </div>
                <div className="flex shrink-0 flex-wrap items-center justify-end gap-2">
                  <SourceBadge source={meeting.source} />
                  <StateBadge state={meeting.state} />
                </div>
                <span aria-hidden className="text-gray-400">
                  ›
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </SectionCard>
  );
}
