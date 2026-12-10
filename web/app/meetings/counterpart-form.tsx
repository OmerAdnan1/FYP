"use client";

import { useState } from "react";

import { buttonClassName } from "@/components/ui/button";
import { inputClassName } from "@/components/ui/field";
import { api, ApiError, type Counterpart } from "@/lib/api";

import { Message, SectionCard } from "./ui";

/** The companies meetings are with, and "Add counterpart". Names are unique per organization. */
export function CounterpartsCard({
  counterparts,
  onAdded,
}: {
  counterparts: Counterpart[];
  onAdded: (counterpart: Counterpart) => void;
}) {
  const [name, setName] = useState("");
  const [result, setResult] = useState<{ ok: boolean; text: string } | null>(
    null,
  );
  const [saving, setSaving] = useState(false);

  async function add(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setResult(null);
    setSaving(true);
    try {
      const counterpart = await api<Counterpart>("/counterparts", {
        method: "POST",
        body: JSON.stringify({ name }),
      });
      onAdded(counterpart);
      setName("");
      setResult({ ok: true, text: `Added ${counterpart.name}.` });
    } catch (error) {
      setResult({
        ok: false,
        text:
          error instanceof ApiError
            ? error.detail
            : "Could not add the counterpart.",
      });
    } finally {
      setSaving(false);
    }
  }

  return (
    <SectionCard
      id="counterparts-heading"
      title="Counterparts"
      description="The companies your meetings are with."
    >
      {counterparts.length === 0 ? (
        <p className="text-sm text-gray-600">
          None yet. Add one before importing a meeting.
        </p>
      ) : (
        <ul className="flex flex-wrap gap-2">
          {counterparts.map((counterpart) => (
            <li
              key={counterpart.id}
              className="rounded-full bg-gray-100 px-3 py-1 text-sm text-gray-700"
            >
              {counterpart.name}
            </li>
          ))}
        </ul>
      )}
      <form onSubmit={add} className="mt-4">
        <label
          htmlFor="new-counterpart"
          className="block text-sm font-semibold"
        >
          New counterpart
        </label>
        <div className="mt-1.5 flex gap-2">
          <input
            id="new-counterpart"
            required
            maxLength={200}
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="Company name"
            className={inputClassName(false)}
          />
          <button
            type="submit"
            disabled={saving}
            className={buttonClassName("secondary")}
          >
            {saving ? "Adding…" : "Add"}
          </button>
        </div>
      </form>
      {result && (
        <div className="mt-3">
          <Message kind={result.ok ? "success" : "error"}>
            {result.text}
          </Message>
        </div>
      )}
    </SectionCard>
  );
}
