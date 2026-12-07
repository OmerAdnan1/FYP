import { describe, expect, it } from "vitest";

import { tsvToMarkdownTable } from "./markdown-table";

describe("tsvToMarkdownTable", () => {
  it("turns copied spreadsheet cells into a pipe table", () => {
    const copied =
      "Phase\tWeeks\tOwner\r\nSetup\t2\tAlpha\r\nTraining\t4\tAlpha + Beta\r\n";

    expect(tsvToMarkdownTable(copied)).toBe(
      "| Phase | Weeks | Owner |\n" +
        "| --- | --- | --- |\n" +
        "| Setup | 2 | Alpha |\n" +
        "| Training | 4 | Alpha + Beta |\n",
    );
  });

  it("fills short rows and escapes pipes", () => {
    expect(tsvToMarkdownTable("A\tB\tC\nx|y\t1\n")).toBe(
      "| A | B | C |\n| --- | --- | --- |\n| x\\|y | 1 |  |\n",
    );
  });

  it.each([
    ["plain text", "Just a sentence."],
    ["one row", "A\tB"],
    ["lines without tabs", "first line\nsecond line"],
    ["a cell with a line break", 'A\tB\n"two\nlines"\tC'],
  ])("leaves %s alone", (_name, text) => {
    expect(tsvToMarkdownTable(text)).toBeNull();
  });
});
