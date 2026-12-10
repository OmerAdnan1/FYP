import Link from "next/link";

import { buttonClassName } from "@/components/ui/button";
import { openItemCountLabels } from "@/lib/projects/format";
import { nextStepSentence } from "@/lib/projects/stages";
import type { OpenItem, Project } from "@/lib/projects/types";

const COUNT_CLASSES: Record<OpenItem["kind"], string> = {
  input: "text-gray-900",
  conflict: "text-red-800",
  gap: "text-gray-900 border border-dashed border-gray-500",
};

/** "Pick up where you left off" (mockup p1): the project waiting on me. */
export function ResumeCard({ project }: { project: Project }) {
  const inDraft =
    project.version?.state === "draft" && project.version.id !== undefined;
  // A real draft opens straight in the editor; anything else opens the overview.
  const href = inDraft
    ? `/documents/versions/${project.version?.id}`
    : `/projects/${project.id}`;

  return (
    <section
      aria-labelledby="resume-title"
      data-testid="resume-card"
      className="flex flex-wrap items-center gap-6 rounded-xl bg-brand-700 px-6 py-5 text-white"
    >
      <div className="min-w-0 flex-1">
        <p className="text-xs text-brand-100">Pick up where you left off</p>
        <h2 id="resume-title" className="mt-1 text-xl font-semibold">
          {project.title}
        </h2>
        <p className="mt-1 text-sm text-brand-50">
          {nextStepSentence(project)}
        </p>
      </div>
      <div className="flex flex-col items-end gap-3">
        <ul aria-label="Open items" className="flex gap-1.5">
          {openItemCountLabels(project.openItems).map(({ kind, label }) => (
            <li
              key={kind}
              className={`rounded-full bg-white px-2.5 py-0.5 text-xs font-semibold ${COUNT_CLASSES[kind]}`}
            >
              {label}
            </li>
          ))}
        </ul>
        <Link
          href={href}
          className={`${buttonClassName("secondary")} border-transparent text-brand-800`}
        >
          {inDraft ? "Continue the draft" : "Continue"}
        </Link>
      </div>
    </section>
  );
}
