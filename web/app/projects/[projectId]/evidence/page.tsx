import { Suspense } from "react";

import { EvidenceStep } from "./evidence-step";

/** Step 4, the evidence. The client part reads the id, so it waits in Suspense. */
export default function EvidencePage({
  params,
}: PageProps<"/projects/[projectId]/evidence">) {
  return (
    <Suspense fallback={<p className="p-6">Loading…</p>}>
      <EvidenceStep params={params} />
    </Suspense>
  );
}
