/** The same key rule as the API: `{{< input price_per_seat >}}`. */
const INPUT_SHORTCODE = /\{\{<\s*input\s+([a-z][a-z0-9_]{0,63})\s*>\}\}/g;

/** The input keys used in these section sources, in order of first use. */
export function inputKeysIn(sources: string[]): string[] {
  const keys = new Set<string>();
  for (const source of sources) {
    for (const match of source.matchAll(INPUT_SHORTCODE)) {
      keys.add(match[1]);
    }
  }
  return [...keys];
}

export type InputEntry = {
  value: string | null;
  unit?: string | null;
  source_note?: string;
  supplied_by?: string;
  supplied_at?: string;
};

/** The supplied entry for a key, or null while a person still has to supply it. */
export function suppliedInput(inputs: object, key: string): InputEntry | null {
  const entry = (inputs as Record<string, InputEntry | undefined>)[key];
  return entry && entry.value ? entry : null;
}
