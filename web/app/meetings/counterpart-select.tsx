import { Field, inputClassName } from "@/components/ui/field";
import type { Counterpart } from "@/lib/api";

/** The required "Counterpart" dropdown used by Import and Upload (FR-11). */
export function CounterpartSelect({
  id,
  counterparts,
  value,
  onChange,
  label = "Counterpart",
  hideLabel = false,
}: {
  id: string;
  counterparts: Counterpart[];
  value: string;
  onChange: (counterpartId: string) => void;
  label?: string;
  /** Hide the label on screen (screen readers still read it), for compact rows. */
  hideLabel?: boolean;
}) {
  const select = (
    <select
      id={id}
      required
      value={value}
      onChange={(event) => onChange(event.target.value)}
      className={inputClassName(false)}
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
  );
  if (hideLabel) {
    return (
      <div>
        <label htmlFor={id} className="sr-only">
          {label}
        </label>
        {select}
      </div>
    );
  }
  return (
    <Field id={id} label={label}>
      {select}
    </Field>
  );
}
