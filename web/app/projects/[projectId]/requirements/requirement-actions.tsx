"use client";

import type { Correction } from "@/lib/projects/rfp";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { inputClassName } from "@/components/ui/field";
import {
  editRequirement,
  markNotApplicable,
  mergeRequirements,
  moveToGroup,
  RequirementEditError,
  splitRequirement,
} from "@/lib/projects/requirements";
import type { Requirement, RequirementGroup } from "@/lib/projects/types";

export type Action = "edit" | "split" | "merge" | "not-applicable" | "move";

export const ACTION_LABELS: Record<Action, string> = {
  edit: "Edit",
  split: "Split",
  merge: "Merge",
  "not-applicable": "Not applicable",
  move: "Move to group",
};

/**
 * The form for one action on the selected requirement. On success it hands the new
 * list to `onApply`; a refused change shows its reason instead.
 */
export function ActionForm({
  action,
  requirement,
  list,
  groups,
  onApply,
  onCancel,
}: {
  action: Action;
  requirement: Requirement;
  list: Requirement[];
  groups: RequirementGroup[];
  /** The new list, and the same change for the API to save (#41). */
  onApply: (list: Requirement[], correction: Correction) => void;
  onCancel: () => void;
}) {
  const [text, setText] = useState(requirement.text);
  const [reason, setReason] = useState("");
  const [parts, setParts] = useState([requirement.text, ""]);
  const [choice, setChoice] = useState("");
  const [error, setError] = useState("");
  const others = list.filter(
    (r) => r.id !== requirement.id && r.groupId === requirement.groupId,
  );

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      onApply(apply(), correction());
    } catch (problem) {
      if (!(problem instanceof RequirementEditError)) throw problem;
      setError(problem.message);
    }
  }

  /** The same change in the API's words. */
  function correction(): Correction {
    const id = requirement.id;
    switch (action) {
      case "edit":
        return { action: "edit", id, text };
      case "split":
        return { action: "split", id, parts };
      case "merge":
        return { action: "merge", id, other_id: choice };
      case "not-applicable":
        return { action: "not_applicable", id, reason };
      case "move":
        return { action: "move", id, group_id: choice };
    }
  }

  function apply(): Requirement[] {
    switch (action) {
      case "edit":
        return editRequirement(list, requirement.id, text);
      case "split":
        return splitRequirement(list, requirement.id, parts);
      case "merge":
        return mergeRequirements(list, requirement.id, choice);
      case "not-applicable":
        return markNotApplicable(list, requirement.id, reason);
      case "move":
        return moveToGroup(list, groups, requirement.id, choice);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3 border-t border-gray-100 pt-3">
      {action === "edit" && (
        <TextArea label="Requirement text" value={text} onChange={setText} />
      )}
      {action === "not-applicable" && (
        <TextArea
          label="Why doesn't it apply?"
          value={reason}
          onChange={setReason}
          rows={2}
        />
      )}
      {action === "split" && (
        <>
          {parts.map((part, index) => (
            <TextArea
              key={index}
              label={`Part ${index + 1}`}
              value={part}
              onChange={(value) =>
                setParts((current) =>
                  current.map((p, i) => (i === index ? value : p)),
                )
              }
              rows={2}
            />
          ))}
          <Button
            variant="link"
            className="text-sm"
            onClick={() => setParts((current) => [...current, ""])}
          >
            Add a part
          </Button>
        </>
      )}
      {action === "merge" && (
        <Choice
          label="Merge with"
          value={choice}
          onChange={setChoice}
          options={others.map((r) => ({
            value: r.id,
            label: `${r.clause} ${r.text}`,
          }))}
        />
      )}
      {action === "move" && (
        <Choice
          label="Move to"
          value={choice}
          onChange={setChoice}
          options={groups
            .filter((g) => g.id !== requirement.groupId)
            .map((g) => ({ value: g.id, label: g.name }))}
        />
      )}

      {error && (
        <p role="alert" className="text-sm text-red-700">
          {error}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="submit" size="sm">
          {ACTION_LABELS[action]}
        </Button>
        <Button variant="secondary" size="sm" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

function TextArea({
  label,
  value,
  onChange,
  rows = 3,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  rows?: number;
}) {
  return (
    <label className="block text-sm font-semibold">
      {label}
      <textarea
        defaultValue={value}
        onChange={(event) => onChange(event.target.value)}
        rows={rows}
        className={`${inputClassName(false)} mt-1 font-normal`}
      />
    </label>
  );
}

function Choice({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: { value: string; label: string }[];
}) {
  return (
    <label className="block text-sm font-semibold">
      {label}
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={`${inputClassName(false)} mt-1 font-normal`}
      >
        <option value="">Choose…</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}
