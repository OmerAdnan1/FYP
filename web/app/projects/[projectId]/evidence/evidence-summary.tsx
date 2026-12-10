import { Card } from "@/components/ui/card";
import { evidenceSummary } from "@/lib/projects/evidence";
import type { EvidenceRow, EvidenceStatus } from "@/lib/projects/types";

const NUMBER_CLASSES: Record<EvidenceStatus, string> = {
  Supported: "text-green-700",
  Partial: "text-amber-700",
  Conflict: "text-red-700",
  Gap: "text-gray-700",
  "Missing input": "text-brand-700",
};

const BAR_CLASSES: Record<EvidenceStatus, string> = {
  Supported: "bg-green-600",
  Partial: "bg-amber-500",
  Conflict: "bg-red-600",
  // Hatched, like the Gap badge's dashed outline: "nothing here".
  Gap: "bg-[repeating-linear-gradient(45deg,#d1d5db_0_4px,#f3f4f6_4px_8px)]",
  "Missing input": "bg-brand-300",
};

/** The counts and bar at the top of the Evidence step (mockup p6). */
export function EvidenceSummary({ rows }: { rows: EvidenceRow[] }) {
  const summary = evidenceSummary(rows);
  const described = summary
    .filter((s) => s.count > 0)
    .map((s) => `${s.count} ${s.status}`)
    .join(", ");

  return (
    <Card className="p-5" data-testid="evidence-summary">
      <dl className="grid grid-cols-2 gap-4 sm:grid-cols-5">
        {/* dt before dd, as a list needs; flex-col-reverse shows the number first. */}
        {summary.map(({ status, count }) => (
          <div key={status} className="flex flex-col-reverse">
            <dt className="text-sm text-gray-700">{status}</dt>
            <dd className={`text-3xl font-semibold ${NUMBER_CLASSES[status]}`}>
              {count}
            </dd>
          </div>
        ))}
      </dl>
      <div
        role="img"
        aria-label={`${rows.length} requirements: ${described}`}
        className="mt-4 flex h-2 gap-0.5 overflow-hidden rounded-full"
      >
        {summary
          .filter((s) => s.count > 0)
          .map(({ status, share }) => (
            <span
              key={status}
              className={BAR_CLASSES[status]}
              style={{ width: `${share * 100}%` }}
            />
          ))}
      </div>
    </Card>
  );
}
