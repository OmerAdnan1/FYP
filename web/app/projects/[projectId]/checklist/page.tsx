import { Suspense } from "react";

import { ChecklistStep } from "./checklist-step";

/** Step 5, the checklist. The client part reads the id, so it waits in Suspense. */
export default function ChecklistPage({
  params,
}: PageProps<"/projects/[projectId]/checklist">) {
  return (
    <Suspense fallback={<p className="p-6">Loading…</p>}>
      <ChecklistStep params={params} />
    </Suspense>
  );
}
