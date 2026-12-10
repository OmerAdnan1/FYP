import Link from "next/link";

import { Card } from "@/components/ui/card";
import { formatUpdated } from "@/lib/projects/format";
import type { VersionEvent } from "@/lib/projects/types";

const STATE_LABELS: Record<VersionEvent["state"], string> = {
  draft: "Draft",
  submitted: "Submitted",
  approved: "Approved",
  returned: "Returned",
  superseded: "Superseded",
  generated: "Generated",
};

/** The versions card (mockup p2), newest first. */
export function VersionsTimeline({ history }: { history: VersionEvent[] }) {
  return (
    <Card className="p-5" aria-labelledby="versions" data-testid="versions">
      <h2 id="versions" className="font-semibold">
        Versions
      </h2>
      {history.length === 0 ? (
        <p className="mt-3 text-sm text-gray-600">No versions yet.</p>
      ) : (
        <ol className="mt-4">
          {history.map((event, index) => (
            <TimelineEntry
              key={index}
              event={event}
              latest={index === 0}
              last={index === history.length - 1}
              earlier={history
                .slice(index + 1)
                .find((e) => e.versionId && e.number < event.number)}
            />
          ))}
        </ol>
      )}
    </Card>
  );
}

function TimelineEntry({
  event,
  latest,
  last,
  earlier,
}: {
  event: VersionEvent;
  latest: boolean;
  last: boolean;
  /** The version before this one, for "Compare with". */
  earlier?: VersionEvent;
}) {
  const when = formatUpdated(event.at);
  return (
    <li className="relative flex gap-3 pb-5">
      {!last && (
        <span
          aria-hidden="true"
          className="absolute top-4 left-[7px] h-full w-px bg-gray-200"
        />
      )}
      <span
        aria-hidden="true"
        className={`relative mt-1 size-4 shrink-0 rounded-full border-2 ${latest ? "border-brand-700 bg-brand-700" : "border-gray-400 bg-white"}`}
      />
      <div className="text-sm">
        <p>
          <span className="font-semibold">
            v{event.number} · {STATE_LABELS[event.state]}
          </span>
          {when && <span className="text-gray-500"> · {when}</span>}
        </p>
        {(event.summary || event.by) && (
          <p className="text-gray-700">
            {event.by ? `${event.by}: ` : ""}
            {event.summary}
          </p>
        )}
        {event.versionId && (
          <p className="mt-0.5 space-x-1 font-semibold text-brand-700">
            <Link
              href={`/documents/versions/${event.versionId}`}
              className="underline"
            >
              Open
            </Link>
            {earlier?.versionId && (
              <>
                <span aria-hidden="true">·</span>
                <Link
                  href={`/documents/compare?before=${earlier.versionId}&after=${event.versionId}`}
                  className="underline"
                >
                  Compare with v{earlier.number}
                </Link>
              </>
            )}
          </p>
        )}
      </div>
    </li>
  );
}
