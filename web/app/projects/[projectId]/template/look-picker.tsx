import type { Look } from "@/lib/projects/templates";

/** The look as radio cards with a small sketch of the first page (mockup p4). */
export function LookPicker({
  looks,
  value,
  onChange,
}: {
  looks: Look[];
  value: string;
  onChange: (ref: string) => void;
}) {
  return (
    <fieldset>
      <legend className="font-semibold">Look</legend>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        {looks.map((look) => {
          const selected = look.ref === value;
          return (
            <label
              key={look.ref}
              className={`cursor-pointer rounded-xl border bg-white p-3 has-focus-visible:outline-2 has-focus-visible:outline-brand-500 ${selected ? "border-2 border-brand-700" : "border-gray-200"}`}
            >
              <LookSketch branded={look.documentTypes.length > 0} />
              <span className="mt-3 flex items-center gap-2 text-sm">
                <input
                  type="radio"
                  name="look"
                  value={look.ref}
                  checked={selected}
                  onChange={() => onChange(look.ref)}
                  className="size-4 accent-brand-700"
                />
                <span className="font-semibold">{look.name}</span>
                <span className="text-gray-600">{look.note}</span>
              </span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

/** A decorative first-page sketch: a brand mark and title, or plain lines. */
function LookSketch({ branded }: { branded: boolean }) {
  return (
    <span
      aria-hidden="true"
      className="block h-24 rounded-md border border-gray-200 bg-gray-50 p-3"
    >
      {branded ? (
        <>
          <span className="block size-5 rounded bg-brand-700" />
          <span className="mt-4 block h-1.5 w-2/3 rounded bg-gray-800" />
          <span className="mt-1.5 block h-1 w-1/3 rounded bg-gray-300" />
        </>
      ) : (
        <>
          <span className="block h-1.5 w-1/2 rounded bg-gray-800" />
          <span className="mt-3 block h-1 w-5/6 rounded bg-gray-300" />
          <span className="mt-1.5 block h-1 w-4/6 rounded bg-gray-300" />
          <span className="mt-1.5 block h-1 w-5/6 rounded bg-gray-300" />
        </>
      )}
    </span>
  );
}
