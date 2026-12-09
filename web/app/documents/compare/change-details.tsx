import { assetUrl, type Comparison, type SectionChange } from "@/lib/api";

type Table = SectionChange["tables"][number];

/** Changed numbers, dates and amounts: shown first, because they matter most. */
export function ValueChanges({ values }: { values: SectionChange["values"] }) {
  if (values.length === 0) {
    return null;
  }
  return (
    <div className="mt-2 rounded border border-amber-600 bg-amber-50 p-2 text-sm">
      <p className="font-medium text-amber-900">Values changed</p>
      <ul data-testid="value-changes">
        {values.map((value, index) => (
          <li key={index}>
            <span className="text-xs text-gray-600">{value.kind}: </span>
            <Before text={value.before} /> → <After text={value.after} />
          </li>
        ))}
      </ul>
    </div>
  );
}

/** A changed table: the newer table with changed cells marked, plus added and removed rows. */
export function TableChanges({ tables }: { tables: Table[] }) {
  return tables.map((table, index) => (
    <div key={table.id ?? index} className="mt-2 text-sm">
      <p className="font-medium">
        Table {table.caption ? `“${table.caption}”` : (table.id ?? "")}{" "}
        <span className="text-xs text-gray-600">({table.status})</span>
      </p>
      {table.cells.length > 0 && (
        <table className="mt-1 border text-left" data-testid="cell-changes">
          <thead>
            <tr className="bg-gray-50">
              <th className="border px-2">Row</th>
              <th className="border px-2">Column</th>
              <th className="border px-2">Before</th>
              <th className="border px-2">After</th>
            </tr>
          </thead>
          <tbody>
            {table.cells.map((cell) => (
              <tr key={`${cell.row}:${cell.column}`}>
                <td className="border px-2">
                  {cell.row === 0 ? "header" : cell.row}
                </td>
                <td className="border px-2">{cell.column}</td>
                <td className="border px-2">
                  <Before text={cell.before} />
                </td>
                <td className="border px-2">
                  <After text={cell.after} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <RowList label="Rows added" rows={table.rows_added} kind="added" />
      <RowList label="Rows removed" rows={table.rows_removed} kind="removed" />
    </div>
  ));
}

function RowList({
  label,
  rows,
  kind,
}: {
  label: string;
  rows: string[][];
  kind: "added" | "removed";
}) {
  if (rows.length === 0) {
    return null;
  }
  return (
    <div className="mt-1">
      <p className="text-xs text-gray-600">{label}</p>
      <ul>
        {rows.map((row, index) => (
          <li key={index}>
            {kind === "added" ? (
              <After text={row.join(" | ")} />
            ) : (
              <Before text={row.join(" | ")} />
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Pictures before and after, side by side, each loaded from its own version. */
export function PictureChanges({
  pictures,
  comparison,
}: {
  pictures: SectionChange["pictures"];
  comparison: Comparison;
}) {
  return pictures.map((picture, index) => (
    <div
      key={index}
      className="mt-2 grid grid-cols-2 gap-2 text-sm"
      data-testid="picture-change"
    >
      <Picture
        label="Before"
        url={picture.before && assetUrl(comparison.before.id, picture.before)}
      />
      <Picture
        label="After"
        url={picture.after && assetUrl(comparison.after.id, picture.after)}
      />
    </div>
  ));
}

function Picture({ label, url }: { label: string; url: string | null }) {
  return (
    <figure className="rounded border p-1">
      <figcaption className="text-xs text-gray-600">{label}</figcaption>
      {url ? (
        // eslint-disable-next-line @next/next/no-img-element -- served by the API with the session cookie
        <img src={url} alt={`${label} picture`} className="max-h-48" />
      ) : (
        <p className="text-xs text-gray-500">No picture</p>
      )}
    </figure>
  );
}

export function GapChanges({ section }: { section: SectionChange }) {
  if (section.gaps_closed.length === 0 && section.gaps_opened.length === 0) {
    return null;
  }
  return (
    <ul className="mt-2 text-sm">
      {section.gaps_closed.map((note, index) => (
        <li key={`closed-${index}`}>
          <span className="text-green-800">Gap closed:</span> {note}
        </li>
      ))}
      {section.gaps_opened.map((note, index) => (
        <li key={`opened-${index}`}>
          <span className="text-amber-800">New gap:</span> {note}
        </li>
      ))}
    </ul>
  );
}

/** Inputs (prices, dates) a person supplied or changed between the versions. */
export function InputChanges({ inputs }: { inputs: Comparison["inputs"] }) {
  if (inputs.length === 0) {
    return null;
  }
  return (
    <section className="rounded border p-3 text-sm" aria-label="Inputs changed">
      <h2 className="font-medium">Inputs</h2>
      <ul data-testid="input-changes">
        {inputs.map((input) => (
          <li key={input.key}>
            <span className="font-mono text-xs">{input.key}</span>:{" "}
            <Before text={input.before ?? "not supplied"} /> →{" "}
            <After text={input.after ?? "removed"} />
          </li>
        ))}
      </ul>
    </section>
  );
}

function Before({ text }: { text: string | null }) {
  return text === null ? (
    <span className="text-gray-500">none</span>
  ) : (
    <del className="bg-red-100 text-red-900">{text}</del>
  );
}

function After({ text }: { text: string | null }) {
  return text === null ? (
    <span className="text-gray-500">none</span>
  ) : (
    <ins className="bg-green-100 text-green-900">{text}</ins>
  );
}
