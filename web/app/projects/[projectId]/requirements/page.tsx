import { Suspense } from "react";

import { RequirementsStep } from "./requirements-step";

/** Step 3, the requirements. The client part reads the id, so it waits in Suspense. */
export default function RequirementsPage({
  params,
}: PageProps<"/projects/[projectId]/requirements">) {
  return (
    <Suspense fallback={<p className="p-6">Loading…</p>}>
      <RequirementsStep params={params} />
    </Suspense>
  );
}
