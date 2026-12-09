import { Suspense } from "react";

import { CompareView } from "./compare-view";

/** What changed between two versions of a document: `?before=<id>&after=<id>`. */
export default function ComparePage() {
  return (
    <Suspense fallback={<p className="p-6">Loading…</p>}>
      <CompareView />
    </Suspense>
  );
}
