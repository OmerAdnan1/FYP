import { Suspense } from "react";

import { ProjectOverview } from "./project-overview";

/** One project's overview. The client part reads the id, so it waits in Suspense. */
export default function ProjectPage({
  params,
}: PageProps<"/projects/[projectId]">) {
  return (
    <Suspense fallback={<p className="p-6">Loading…</p>}>
      <ProjectOverview params={params} />
    </Suspense>
  );
}
