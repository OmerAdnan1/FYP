import MarkdownIt from "markdown-it";

/**
 * The instant preview while typing: markdown-it plus Quorum's shortcodes.
 *
 * It is a rough preview. Numbering, cross-references and callouts come from the exact
 * preview Quarto renders later. Raw HTML is shown as text (html: false), and pictures load
 * only from the document's own assets, so typing a web address never fetches anything.
 */
export type PreviewOptions = {
  inputs: Record<string, unknown>; // data/inputs.json
  assetUrl: (name: string) => string;
};

const SHORTCODE =
  /\{\{<\s*(gap|input|pagebreak)(?:\s+(?:"([^"\n]*)"|([a-z][a-z0-9_]*)))?\s*>\}\}/y;
// Pandoc attributes such as {#sec-intro}, {#fig-plan width=80%} or {.callout-note}.
const ATTRIBUTES = /\{(?:[#.][^}\n]*|[a-z-]+=[^}\n]*)\}/y;
const ASSET_SOURCE = /^assets\/(img-[0-9a-f]{16}\.(?:png|jpg|gif))$/;

export function createPreview({
  inputs,
  assetUrl,
}: PreviewOptions): (source: string) => string {
  const md = new MarkdownIt({ html: false, linkify: false });
  const escape = md.utils.escapeHtml;

  md.inline.ruler.before("emphasis", "quorum", (state, silent) => {
    SHORTCODE.lastIndex = state.pos;
    const shortcode = SHORTCODE.exec(state.src);
    if (shortcode) {
      if (!silent) {
        const token = state.push(`quorum_${shortcode[1]}`, "", 0);
        token.content = shortcode[2] ?? shortcode[3] ?? "";
      }
      state.pos += shortcode[0].length;
      return true;
    }
    ATTRIBUTES.lastIndex = state.pos;
    const attributes = ATTRIBUTES.exec(state.src);
    if (attributes) {
      state.pos += attributes[0].length; // shown by the exact preview, not here
      return true;
    }
    return false;
  });

  md.renderer.rules.quorum_gap = (tokens, index) =>
    `<mark class="quorum-gap">MISSING: ${escape(tokens[index].content)}</mark>`;
  md.renderer.rules.quorum_input = (tokens, index) => {
    const key = tokens[index].content;
    const value = inputValue(inputs[key]);
    return value === null
      ? `<mark class="quorum-input-needed">INPUT NEEDED: ${escape(key)}</mark>`
      : `<span class="quorum-input">${escape(value)}</span>`;
  };
  md.renderer.rules.quorum_pagebreak = () =>
    `<span class="quorum-pagebreak">page break</span>`;

  const defaultImage = md.renderer.rules.image!;
  md.renderer.rules.image = (tokens, index, options, env, self) => {
    const token = tokens[index];
    const match = ASSET_SOURCE.exec(String(token.attrGet("src") ?? ""));
    if (!match) {
      return `<mark class="quorum-blocked">Picture not shown: upload it to the document.</mark>`;
    }
    token.attrSet("src", assetUrl(match[1]));
    return defaultImage(tokens, index, options, env, self);
  };

  return (source) => md.render(source);
}

/** The value of an input entry ({value, unit, …}), or null when nobody supplied one. */
function inputValue(entry: unknown): string | null {
  if (typeof entry !== "object" || entry === null || !("value" in entry)) {
    return null;
  }
  const { value, unit } = entry as { value: unknown; unit?: unknown };
  if (value === null || value === undefined || value === "") {
    return null;
  }
  return unit ? `${String(value)} ${String(unit)}` : String(value);
}
