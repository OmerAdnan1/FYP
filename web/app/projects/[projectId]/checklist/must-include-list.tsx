import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import type { Decision, Decisions } from "@/lib/projects/checklist";
import { evidenceBadge } from "@/lib/projects/evidence";
import type { ChecklistItem } from "@/lib/projects/types";

/**
 * "Must be in the response" (mockup p7). Ticks are a person's confirmation; a Conflict
 * needs them to pick a value; a Gap can't be ticked and stays missing (rule 3).
 */
export function MustIncludeList({
  items,
  decisions,
  confirmed,
  onDecide,
}: {
  items: ChecklistItem[];
  decisions: Decisions;
  confirmed: number;
  onDecide: (requirementId: string, decision: Decision) => void;
}) {
  return (
    <Card className="p-5" aria-labelledby="must-include">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 id="must-include" className="font-semibold">
            Must be in the response
          </h2>
          <p className="text-sm text-gray-600">
            Mandatory requirements. Ticked ones are backed by evidence.
          </p>
        </div>
        <Badge tone="brand">
          {confirmed} of {items.length} confirmed
        </Badge>
      </div>
      <ul className="mt-3 divide-y divide-gray-100 border-t border-gray-100">
        {items.map((item) => (
          <li
            key={item.requirementId}
            data-testid="checklist-item"
            className="py-3"
          >
            <ChecklistRow
              item={item}
              decision={decisions[item.requirementId]}
              onDecide={(decision) => onDecide(item.requirementId, decision)}
            />
          </li>
        ))}
      </ul>
    </Card>
  );
}

function ChecklistRow({
  item,
  decision,
  onDecide,
}: {
  item: ChecklistItem;
  decision: Decision | undefined;
  onDecide: (decision: Decision) => void;
}) {
  const id = `check-${item.requirementId}`;
  const badge = evidenceBadge(item.status);
  const canTick = item.status === "Supported" || item.status === "Partial";

  return (
    <div className="flex items-start gap-3 text-sm">
      {canTick ? (
        <input
          id={id}
          type="checkbox"
          checked={decision?.confirmed === true}
          onChange={(event) => onDecide({ confirmed: event.target.checked })}
          aria-describedby={`${id}-note`}
          className="mt-0.5 size-4 accent-brand-700"
        />
      ) : (
        <span aria-hidden="true" className="size-4 shrink-0" />
      )}
      <div className="flex-1">
        {canTick ? <label htmlFor={id}>{item.text}</label> : <p>{item.text}</p>}
        <p id={`${id}-note`} className="text-xs text-gray-600">
          {item.note}
        </p>
        {item.status === "Conflict" && item.choices && (
          <fieldset className="mt-2 space-y-1">
            <legend className="sr-only">Which value for {item.text}?</legend>
            {[...item.choices, ""].map((choice) => (
              <label key={choice} className="flex items-center gap-2">
                <input
                  type="radio"
                  name={id}
                  checked={(decision?.choice ?? "") === choice}
                  onChange={() => onDecide({ choice })}
                  className="size-4 accent-brand-700"
                />
                {choice || "Leave it for the draft"}
              </label>
            ))}
          </fieldset>
        )}
      </div>
      {item.status !== "Supported" && (
        <Badge tone={badge.tone}>{badge.label}</Badge>
      )}
    </div>
  );
}
