import { Suspense } from "react";

import { VersionEditor } from "./version-editor";

/** One version of a document: edit it if it is your draft, otherwise read it. */
export default function VersionPage({
  params,
}: PageProps<"/documents/versions/[versionId]">) {
  return (
    <Suspense fallback={<p className="p-6">Loading…</p>}>
      <VersionEditor params={params} />
    </Suspense>
  );
}
