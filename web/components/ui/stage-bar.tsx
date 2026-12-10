import { stepStatuses, type StepStatus } from "./steps";

const SEGMENT_CLASSES: Record<StepStatus, string> = {
  done: "bg-brand-700",
  current: "bg-brand-300",
  upcoming: "bg-gray-200",
};

/**
 * The small segmented bar under a project's stage in the projects list.
 * `label` is read out instead of the segments, e.g. "Stage 6 of 8: Draft".
 */
export function StageBar({
  count,
  currentIndex,
  label,
}: {
  count: number;
  currentIndex: number;
  label: string;
}) {
  const statuses = stepStatuses(count, currentIndex);
  return (
    <div role="img" aria-label={label} className="flex gap-1">
      {statuses.map((status, index) => (
        <span
          key={index}
          className={`h-1 w-4 rounded-full ${SEGMENT_CLASSES[status]}`}
        />
      ))}
    </div>
  );
}
