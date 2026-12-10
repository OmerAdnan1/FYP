import { Card } from "@/components/ui/card";
import type { EvidenceSource } from "@/lib/projects/types";

/** "Sources used" (mockup p6): each source and how many requirements quote it. */
export function SourcesCard({
  sources,
  uses,
}: {
  sources: EvidenceSource[];
  uses: Map<string, number>;
}) {
  return (
    <div className="space-y-4">
      <Card className="p-5" aria-labelledby="sources-used">
        <h2 id="sources-used" className="font-semibold">
          Sources used
        </h2>
        <ul className="mt-3 divide-y divide-gray-100 border-t border-gray-100">
          {sources.map((source) => (
            <li
              key={source.title}
              className="flex items-start justify-between gap-3 py-2.5 text-sm"
            >
              <span>
                {source.title}
                {source.detail && (
                  <span
                    className={`block text-xs ${source.current ? "text-gray-600" : "text-amber-800"}`}
                  >
                    {source.detail}
                  </span>
                )}
              </span>
              <span className="font-semibold">
                {uses.get(source.title) ?? 0}
                <span className="sr-only"> requirements</span>
              </span>
            </li>
          ))}
        </ul>
      </Card>
      <p className="rounded-xl border border-gray-200 bg-white p-4 text-sm text-gray-700">
        <span className="font-semibold">Missing a source?</span> Add it to your
        knowledge base and run this step again. The RFP is never used as
        evidence about your company.
      </p>
    </div>
  );
}
