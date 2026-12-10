import { Suspense } from "react";

import { TemplateStep } from "./template-step";

/** Step 2, the template. The client part reads the id, so it waits in Suspense. */
export default function TemplatePage({
  params,
}: PageProps<"/projects/[projectId]/template">) {
  return (
    <Suspense fallback={<p className="p-6">Loading…</p>}>
      <TemplateStep params={params} />
    </Suspense>
  );
}
