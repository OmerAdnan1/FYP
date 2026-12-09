"use client";

import { useMemo } from "react";

import { assetUrl, type Section } from "@/lib/api";
import { createPreview } from "@/lib/preview";

type Props = {
  versionId: string;
  sections: Section[];
  inputs: Record<string, unknown>;
  selectedKey: string | null;
  selectedText: string; // the selected section as typed, saved or not
};

/** The whole document, rendered roughly while typing (markdown-it, html off). */
export function PreviewPane({
  versionId,
  sections,
  inputs,
  selectedKey,
  selectedText,
}: Props) {
  const render = useMemo(
    () =>
      createPreview({ inputs, assetUrl: (name) => assetUrl(versionId, name) }),
    [inputs, versionId],
  );
  const html = useMemo(
    () =>
      sections
        .map((section) =>
          render(section.key === selectedKey ? selectedText : section.source),
        )
        .join("\n"),
    [render, sections, selectedKey, selectedText],
  );

  return (
    <article
      aria-label="Preview"
      className="preview"
      data-testid="preview"
      // Safe: markdown-it escapes raw HTML (html: false) and our shortcode output is escaped.
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}
