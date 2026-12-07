/**
 * Turns cells copied from Excel (or Google Sheets) into a Markdown pipe table.
 *
 * A spreadsheet copy arrives as plain text: rows on separate lines, cells split by tabs.
 * Returns null when the text doesn't look like a table, so a normal paste happens instead.
 */
export function tsvToMarkdownTable(text: string): string | null {
  const lines = text.replace(/\r\n?/g, "\n").replace(/\n+$/, "").split("\n");
  if (lines.length < 2 || !lines.every((line) => line.includes("\t"))) {
    return null;
  }
  // Spreadsheets wrap a cell that has a line break in quotes. Those can't be a pipe-table
  // cell, so leave the paste as plain text rather than build a broken table.
  if (
    lines.some((line) => line.split("\t").some((cell) => cell.startsWith('"')))
  ) {
    return null;
  }

  const rows = lines.map((line) => line.split("\t").map(cleanCell));
  const width = Math.max(...rows.map((row) => row.length));
  const padded = rows.map((row) => [
    ...row,
    ...Array(width - row.length).fill(""),
  ]);
  const [header, ...body] = padded;
  const separator = header.map(() => "---");
  return (
    [header, separator, ...body]
      .map((row) => `| ${row.join(" | ")} |`)
      .join("\n") + "\n"
  );
}

function cleanCell(cell: string): string {
  // A pipe would end the cell early in Markdown.
  return cell.trim().replace(/\|/g, "\\|");
}
