import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import type { BadgeTone } from "@/components/ui/badge-tones";
import { buttonClassName } from "@/components/ui/button";
import { nextStepTitle, stepHref } from "@/lib/projects/stages";
import type { OpenItem, Project } from "@/lib/projects/types";

const ITEM_BADGES: Record<
  OpenItem["kind"],
  { label: string; tone: BadgeTone }
> = {
  input: { label: "Input", tone: "brand" },
  conflict: { label: "Conflict", tone: "danger" },
  gap: { label: "Gap", tone: "gap" },
};

/** "Your next step" (mockup p2): what to do now, the open items, and the way in. */
export function NextStepCard({ project }: { project: Project }) {
  return (
    <section
      aria-labelledby="next-step"
      data-testid="next-step"
      className="rounded-xl border border-brand-700 bg-white p-6"
    >
      <p className="text-sm font-semibold text-brand-700">Your next step</p>
      <h2 id="next-step" className="mt-1 text-xl font-semibold">
        {nextStepTitle(project)}
      </h2>

      {project.openItems.length > 0 && (
        <ul className="mt-4 divide-y divide-gray-100 border-t border-gray-100">
          {project.openItems.map((item, index) => (
            <li key={index} className="flex items-start gap-4 py-3">
              <Badge
                tone={ITEM_BADGES[item.kind].tone}
                className="w-20 shrink-0 justify-center"
              >
                {ITEM_BADGES[item.kind].label}
              </Badge>
              <div className="text-sm">
                <p className="text-gray-900">{item.title}</p>
                {item.detail && (
                  <p className="mt-0.5 text-xs text-gray-600">{item.detail}</p>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}

      <div className="mt-5">
        <NextAction project={project} />
      </div>
    </section>
  );
}

function NextAction({ project }: { project: Project }) {
  const { version } = project;
  const href = stepHref(project, project.stage);

  if (href && version) {
    // The editor is where a draft is edited, submitted, reviewed and exported.
    const label =
      version.state === "draft"
        ? "Open the draft"
        : version.state === "returned"
          ? "Read the comments"
          : `Open v${version.number}`;
    return (
      <Link href={href} className={buttonClassName("primary")}>
        {label}
      </Link>
    );
  }
  if (href) {
    return (
      <Link href={href} className={buttonClassName("primary")}>
        Continue to {project.stage.toLowerCase()}
      </Link>
    );
  }
  return (
    <p className="text-sm text-gray-600">
      {version
        ? "This is a demo project: the editor opens only for real documents."
        : "This step has no screen yet."}
    </p>
  );
}
