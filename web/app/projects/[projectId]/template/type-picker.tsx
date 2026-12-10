import { Badge } from "@/components/ui/badge";
import { DOCUMENT_TYPE_OPTIONS } from "@/lib/projects/templates";
import type { DocumentType } from "@/lib/projects/types";

/** The document type as radio cards (mockup p4). */
export function TypePicker({
  value,
  hasRfp,
  onChange,
}: {
  value: DocumentType;
  hasRfp: boolean;
  onChange: (value: DocumentType) => void;
}) {
  return (
    <fieldset>
      <legend className="font-semibold">Document type</legend>
      <div className="mt-3 space-y-3">
        {DOCUMENT_TYPE_OPTIONS.map((option) => {
          const selected = option.id === value;
          return (
            <label
              key={option.id}
              className={`flex cursor-pointer gap-3 rounded-xl border bg-white p-4 has-focus-visible:outline-2 has-focus-visible:outline-brand-500 ${selected ? "border-2 border-brand-700" : "border-gray-200"}`}
            >
              <input
                type="radio"
                name="document-type"
                value={option.id}
                checked={selected}
                onChange={() => onChange(option.id)}
                className="mt-1 size-4 accent-brand-700"
              />
              <span>
                <span className="flex items-center gap-2 font-semibold">
                  {option.label}
                  {option.forRfp && hasRfp && (
                    <Badge tone="brand">Suggested for an RFP</Badge>
                  )}
                </span>
                <span className="mt-0.5 block text-sm text-gray-600">
                  {option.description}
                </span>
              </span>
            </label>
          );
        })}
        <p className="rounded-xl border border-dashed border-gray-300 p-4 text-sm text-gray-700">
          <span className="font-semibold">Need another kind of document?</span>{" "}
          An admin adds a new document type as an outline file. It then appears
          here for everyone.
        </p>
      </div>
    </fieldset>
  );
}
