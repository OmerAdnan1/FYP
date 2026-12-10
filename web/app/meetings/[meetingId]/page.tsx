import { Suspense } from "react";

import { MeetingView } from "./meeting-view";

/** One meeting: its details and transcript. */
export default function MeetingPage({
  params,
}: PageProps<"/meetings/[meetingId]">) {
  return (
    <Suspense fallback={<p className="p-6">Loading…</p>}>
      <MeetingView params={params} />
    </Suspense>
  );
}
