"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { inputClassName } from "@/components/ui/field";
import type { Requirement } from "@/lib/projects/types";

import { RequirementRow } from "./requirement-row";

/**
 * One group of requirements as a small table (mockup p5). `onRename` is left out for
 * the "Not drafted" list, which can't be renamed.
 */
export function RequirementGroup({
  title,
  note,
  requirements,
  selectedId,
  onSelect,
  onKeepAsIs,
  onEdit,
  onRename,
}: {
  title: string;
  /** Text on the right of the heading, e.g. "Listed in the compliance matrix". */
  note?: string;
  requirements: Requirement[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  onKeepAsIs: (id: string) => void;
  onEdit: (id: string) => void;
  /** Returns an error message, or null when the name was changed. */
  onRename?: (name: string) => string | null;
}) {
  return (
    <Card className="overflow-hidden">
      <GroupHeading
        title={title}
        count={requirements.length}
        note={note}
        onRename={onRename}
      />
      <ul className="divide-y divide-gray-100">
        {requirements.map((requirement) => (
          <RequirementRow
            key={requirement.id}
            requirement={requirement}
            selected={requirement.id === selectedId}
            onSelect={() => onSelect(requirement.id)}
            onKeepAsIs={() => onKeepAsIs(requirement.id)}
            onEdit={() => onEdit(requirement.id)}
          />
        ))}
      </ul>
    </Card>
  );
}

function GroupHeading({
  title,
  count,
  note,
  onRename,
}: {
  title: string;
  count: number;
  note?: string;
  onRename?: (name: string) => string | null;
}) {
  const [renaming, setRenaming] = useState(false);
  const [name, setName] = useState(title);
  const [error, setError] = useState("");

  function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const problem = onRename?.(name) ?? null;
    setError(problem ?? "");
    if (!problem) setRenaming(false);
  }

  if (renaming) {
    return (
      <form
        onSubmit={save}
        className="flex flex-wrap items-center gap-2 border-b border-gray-200 bg-gray-50 px-4 py-2"
      >
        <label htmlFor={`rename-${title}`} className="sr-only">
          New name for {title}
        </label>
        <input
          id={`rename-${title}`}
          value={name}
          onChange={(event) => setName(event.target.value)}
          className={`${inputClassName(Boolean(error))} max-w-xs`}
        />
        <Button type="submit" size="sm">
          Save
        </Button>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => setRenaming(false)}
        >
          Cancel
        </Button>
        {error && (
          <p role="alert" className="w-full text-sm text-red-700">
            {error}
          </p>
        )}
      </form>
    );
  }
  return (
    <div className="flex items-center justify-between border-b border-gray-200 bg-gray-50 px-4 py-3">
      <h2 className="text-sm font-semibold">
        {title} · {count} requirement{count === 1 ? "" : "s"}
      </h2>
      {onRename ? (
        <Button
          variant="link"
          className="text-xs"
          onClick={() => {
            setName(title);
            setRenaming(true);
          }}
        >
          Rename group<span className="sr-only"> {title}</span>
        </Button>
      ) : (
        note && <p className="text-xs text-gray-600">{note}</p>
      )}
    </div>
  );
}
