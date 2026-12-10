import { Card } from "@/components/ui/card";
import { inputClassName } from "@/components/ui/field";
import type { InputField } from "@/lib/projects/types";

/**
 * "Only you can provide" (mockup p7): prices, dates and names come from a person,
 * with a note on where they came from (rule 4). Blank stays an input in the draft.
 */
export function InputsCard({
  fields,
  values,
  sourceNote,
  error,
  onChange,
  onNoteChange,
}: {
  fields: InputField[];
  values: Record<string, string>;
  sourceNote: string;
  error: string;
  onChange: (key: string, value: string) => void;
  onNoteChange: (note: string) => void;
}) {
  return (
    <Card className="p-5" aria-labelledby="only-you">
      <h2 id="only-you" className="font-semibold">
        Only you can provide
      </h2>
      <p className="text-sm text-gray-600">
        Prices, dates and quantities always come from a person, with a note on
        where they came from.
      </p>
      <div className="mt-3 divide-y divide-gray-100 border-t border-gray-100">
        {fields.map((field) => (
          <div
            key={field.key}
            className="flex items-center justify-between gap-3 py-2.5"
          >
            <label htmlFor={`input-${field.key}`} className="text-sm">
              {field.label}
            </label>
            <input
              id={`input-${field.key}`}
              type={field.kind === "date" ? "date" : "text"}
              value={values[field.key] ?? ""}
              placeholder="Leave for the draft"
              onChange={(event) => onChange(field.key, event.target.value)}
              className={`${inputClassName(false)} max-w-40`}
            />
          </div>
        ))}
      </div>
      <label htmlFor="source-note" className="mt-3 block text-sm font-semibold">
        Where these values came from
      </label>
      <textarea
        id="source-note"
        rows={2}
        value={sourceNote}
        placeholder="For example: agreed with finance, 8 Dec"
        onChange={(event) => onNoteChange(event.target.value)}
        aria-describedby={error ? "source-note-error" : undefined}
        aria-invalid={error ? true : undefined}
        className={`${inputClassName(Boolean(error))} mt-1.5`}
      />
      {error && (
        <p id="source-note-error" className="mt-1 text-sm text-red-700">
          {error}
        </p>
      )}
    </Card>
  );
}
