import type { ReactNode } from "react";

/**
 * The editor's right column (mockup p8: Versions · Inputs · Comments). The mockup
 * shows tabs; here every panel stays visible, stacked, with links that jump to each,
 * so nothing a reviewer or the e2e flows look for is hidden behind a tab.
 */
export function SidePanels({
  versions,
  inputs,
  comments,
}: {
  versions: ReactNode;
  inputs: ReactNode;
  comments: ReactNode;
}) {
  const panels = [
    { id: "panel-versions", label: "Versions", content: versions },
    { id: "panel-inputs", label: "Inputs", content: inputs },
    { id: "panel-comments", label: "Comments", content: comments },
  ].filter((panel) => panel.content);

  return (
    <aside
      aria-label="Versions, inputs and comments"
      className="flex flex-col gap-4"
    >
      <nav
        aria-label="Jump to"
        className="flex gap-4 border-b border-gray-200 text-sm font-semibold"
      >
        {panels.map((panel) => (
          <a
            key={panel.id}
            href={`#${panel.id}`}
            className="-mb-px border-b-2 border-transparent pb-2 text-gray-700 hover:border-brand-700 hover:text-gray-900"
          >
            {panel.label}
          </a>
        ))}
      </nav>
      {panels.map((panel) => (
        <section
          key={panel.id}
          id={panel.id}
          aria-label={panel.label}
          className="scroll-mt-4 rounded-xl border border-gray-200 bg-white p-4"
        >
          {panel.content}
        </section>
      ))}
    </aside>
  );
}
