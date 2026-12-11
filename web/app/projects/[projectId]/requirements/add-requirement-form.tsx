"use client";

import type { Correction } from "@/lib/projects/rfp";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { inputClassName } from "@/components/ui/field";
import {
  addRequirement,
  RequirementEditError,
} from "@/lib/projects/requirements";
import type {
  Priority,
  Requirement,
  RequirementGroup,
} from "@/lib/projects/types";

/** "Add a requirement": one the RFP doesn't state but the response must cover. */
export function AddRequirementForm({
  list,
  groups,
  onApply,
  onCancel,
}: {
  list: Requirement[];
  groups: RequirementGroup[];
  /** The new list, and the same change for the API to save (#41). */
  onApply: (list: Requirement[], correction: Correction) => void;
  onCancel: () => void;
}) {
  const [text, setText] = useState("");
  const [groupId, setGroupId] = useState(groups[0]?.id ?? "");
  const [priority, setPriority] = useState<Priority>("must");
  const [error, setError] = useState("");

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      onApply(addRequirement(list, groups, { text, groupId, priority }), {
        action: "add",
        text,
        group_id: groupId,
        priority,
      });
    } catch (problem) {
      if (!(problem instanceof RequirementEditError)) throw problem;
      setError(problem.message);
    }
  }

  return (
    <Card className="p-4">
      <form onSubmit={submit} className="space-y-3">
        <h2 className="font-semibold">Add a requirement</h2>
        <label className="block text-sm font-semibold">
          Requirement
          <textarea
            value={text}
            onChange={(event) => setText(event.target.value)}
            rows={2}
            className={`${inputClassName(false)} mt-1 font-normal`}
          />
        </label>
        <div className="flex flex-wrap gap-3">
          <label className="block text-sm font-semibold">
            Group
            <select
              value={groupId}
              onChange={(event) => setGroupId(event.target.value)}
              className={`${inputClassName(false)} mt-1 font-normal`}
            >
              {groups.map((group) => (
                <option key={group.id} value={group.id}>
                  {group.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm font-semibold">
            Priority
            <select
              value={priority}
              onChange={(event) => setPriority(event.target.value as Priority)}
              className={`${inputClassName(false)} mt-1 font-normal`}
            >
              <option value="must">Must</option>
              <option value="should">Should</option>
              <option value="may">May</option>
            </select>
          </label>
        </div>
        {error && (
          <p role="alert" className="text-sm text-red-700">
            {error}
          </p>
        )}
        <div className="flex gap-2">
          <Button type="submit" size="sm">
            Add
          </Button>
          <Button variant="secondary" size="sm" onClick={onCancel}>
            Cancel
          </Button>
        </div>
      </form>
    </Card>
  );
}
