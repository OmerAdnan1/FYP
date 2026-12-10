import type { Counterpart } from "@/lib/api";

import { fieldInput, fieldLabel } from "./ui";

/** The required "Counterpart" dropdown used by Import and Upload (FR-11). */
export function CounterpartSelect({
  counterparts,
  value,
  onChange,
  label = "Counterpart",
  hideLabel = false,
}: {
  counterparts: Counterpart[];
  value: string;
  onChange: (counterpartId: string) => void;
  label?: string;
  hideLabel?: boolean;
}) {
  return (
    <label className={fieldLabel}>
      <span className={hideLabel ? "sr-only" : undefined}>{label}</span>
      <select
        required
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={fieldInput}
      >
        <option value="" disabled>
          Choose a counterpart
        </option>
        {counterparts.map((counterpart) => (
          <option key={counterpart.id} value={counterpart.id}>
            {counterpart.name}
          </option>
        ))}
      </select>
    </label>
  );
}
