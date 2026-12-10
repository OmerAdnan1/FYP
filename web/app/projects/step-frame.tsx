import Link from "next/link";
import type { ReactNode } from "react";

import { AppHeader } from "@/components/ui/app-header";
import { buttonClassName } from "@/components/ui/button";
import { Stepper, type Step } from "@/components/ui/stepper";
import { stepHref } from "@/lib/projects/stages";
import { STAGES, type Project, type Stage } from "@/lib/projects/types";

/** The stepper's steps for a project: finished steps link back where they have a page. */
export function projectSteps(project: Project | null): Step[] {
  return STAGES.map((label) => ({
    label,
    href: (project && stepHref(project, label)) ?? undefined,
  }));
}

/**
 * The frame of every guided step (mockups p3–p7): header with "Save and exit", the
 * stepper, the page, and a footer with Back, a hint and the step's main action.
 */
export function StepFrame({
  title,
  project,
  stage,
  backHref,
  backLabel = "Back",
  hint,
  action,
  children,
}: {
  title: string;
  project: Project | null;
  stage: Stage;
  backHref: string;
  /** "Back" by default; the first step says "Cancel". */
  backLabel?: string;
  /** Short text next to the main action, e.g. "Reading the RFP takes about a minute." */
  hint?: string;
  /** The step's main button or link. */
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="flex min-h-screen flex-col">
      <AppHeader
        breadcrumbs={[{ label: title }]}
        actions={
          <Link
            href="/projects"
            className="text-sm text-gray-700 hover:underline"
          >
            Save and exit
          </Link>
        }
      />
      <div className="border-b border-gray-200 bg-white px-6 py-3">
        <div className="mx-auto max-w-5xl">
          <Stepper
            steps={projectSteps(project)}
            currentIndex={STAGES.indexOf(stage)}
          />
        </div>
      </div>

      <main className="mx-auto w-full max-w-5xl flex-1 px-6 py-10">
        {children}
      </main>

      <footer className="sticky bottom-0 border-t border-gray-200 bg-white px-6 py-4">
        <div className="mx-auto flex max-w-5xl items-center gap-4">
          <Link href={backHref} className={buttonClassName("secondary")}>
            {backLabel}
          </Link>
          <div className="ml-auto flex items-center gap-4">
            {hint && <p className="text-sm text-gray-600">{hint}</p>}
            {action}
          </div>
        </div>
      </footer>
    </div>
  );
}
