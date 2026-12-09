import { diffWordsWithSpace } from "diff";

/** A run of text that is the same in both versions, or only in one of them. */
export type Piece = { kind: "same" | "added" | "removed"; text: string };

/**
 * Word-level differences between two texts, in reading order. Whitespace and line breaks
 * count as their own pieces, so a changed blank line in the Markdown shows too.
 */
export function wordDiff(before: string, after: string): Piece[] {
  return diffWordsWithSpace(before, after).map((change) => ({
    kind: change.added ? "added" : change.removed ? "removed" : "same",
    text: change.value,
  }));
}
