import { Card } from "@/components/ui/card";
import type { Requirement } from "@/lib/projects/types";

/** The first extraction, read-only: corrections never change it. */
export function OriginalList({
  requirements,
}: {
  requirements: Requirement[];
}) {
  return (
    <Card className="p-4" aria-labelledby="original">
      <h2 id="original" className="text-sm font-semibold">
        First extraction ({requirements.length} requirements, never changed)
      </h2>
      <ol className="mt-2 space-y-1 text-sm text-gray-700">
        {requirements.map((r) => (
          <li key={r.id}>
            <span className="font-semibold">{r.clause}</span> {r.text}
          </li>
        ))}
      </ol>
    </Card>
  );
}
