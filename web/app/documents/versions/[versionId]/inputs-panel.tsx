"use client";

import { useState } from "react";

import type { Version } from "@/lib/api";
import { inputKeysIn, suppliedInput } from "@/lib/inputs";

export type InputValue = { value: string; unit: string; source_note: string };

type Props = {
  version: Version;
  editable: boolean;
  busy: boolean;
  onSupply: (key: string, value: InputValue) => Promise<boolean>;
};

/**
 * Prices, dates and quantities the document needs a person to supply (rule 4). Each one
 * shows its value and source, or "Needed"; the draft's author can supply or change it.
 */
export function InputsPanel({ version, editable, busy, onSupply }: Props) {
  const keys = inputKeysIn(version.sections.map((section) => section.source));
  if (keys.length === 0) {
    return null;
  }
  return (
    <section aria-label="Inputs" className="text-sm">
      <h2 className="font-medium">Inputs</h2>
      <ul className="mt-1 flex flex-col gap-2" data-testid="inputs">
        {keys.map((key) => (
          <InputRow
            key={`${key}:${version.head_sha}`}
            inputKey={key}
            version={version}
            editable={editable}
            busy={busy}
            onSupply={onSupply}
          />
        ))}
      </ul>
    </section>
  );
}

function InputRow({
  inputKey,
  version,
  editable,
  busy,
  onSupply,
}: Omit<Props, "version"> & { inputKey: string; version: Version }) {
  const entry = suppliedInput(version.inputs, inputKey);
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<InputValue>({
    value: entry?.value ?? "",
    unit: entry?.unit ?? "",
    source_note: entry?.source_note ?? "",
  });

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (await onSupply(inputKey, form)) {
      setEditing(false);
    }
  }

  return (
    <li className="rounded border p-2">
      <p className="font-mono text-xs">{inputKey}</p>
      {entry ? (
        <p>
          {entry.value} {entry.unit}
          <span className="block text-xs text-gray-600">
            {entry.source_note}
            {entry.supplied_at && ` · ${entry.supplied_at.slice(0, 10)}`}
          </span>
        </p>
      ) : (
        <p className="font-medium text-amber-800">Needed</p>
      )}
      {editable && !editing && (
        <button
          type="button"
          onClick={() => setEditing(true)}
          className="mt-1 text-xs underline"
        >
          {entry ? "Change" : "Supply value"}
        </button>
      )}
      {editing && (
        <form onSubmit={submit} className="mt-2 flex flex-col gap-1">
          {(
            [
              ["value", "Value", true],
              ["unit", "Unit (optional)", false],
              ["source_note", "Where it comes from", true],
            ] as const
          ).map(([field, label, required]) => (
            <label key={field} className="flex flex-col text-xs">
              {label}
              <input
                value={form[field]}
                required={required}
                maxLength={field === "source_note" ? 300 : 200}
                onChange={(event) =>
                  setForm({ ...form, [field]: event.target.value })
                }
                className="rounded border px-1 py-0.5 text-sm"
              />
            </label>
          ))}
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={busy}
              className="rounded bg-gray-900 px-2 py-0.5 text-xs text-white disabled:opacity-50"
            >
              Save value
            </button>
            <button
              type="button"
              onClick={() => setEditing(false)}
              className="text-xs underline"
            >
              Cancel
            </button>
          </div>
        </form>
      )}
    </li>
  );
}
