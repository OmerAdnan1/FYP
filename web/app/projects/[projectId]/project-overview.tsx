"use client";

import { use } from "react";

import { AppHeader } from "@/components/ui/app-header";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { DemoNotice } from "@/components/ui/demo-notice";
import { Stepper } from "@/components/ui/stepper";
import { formatDeadline, overviewStats } from "@/lib/projects/format";
import { progressIndex, stageLabel } from "@/lib/projects/stages";
import { lookLabel } from "@/lib/projects/templates";
import { DOCUMENT_TYPE_LABELS, type Project } from "@/lib/projects/types";

import { LoadMessage } from "../load-message";
import { projectSteps } from "../step-frame";
import { useProject } from "../use-project";
import { NextStepCard } from "./next-step-card";
import { VersionsTimeline } from "./versions-timeline";

/** One project's overview (mockup p2): where it stands and what to do next. */
export function ProjectOverview({
  params,
}: {
  params: Promise<{ projectId: string }>;
}) {
  const { projectId } = use(params);
  const { state, me, project, demo } = useProject(projectId);

  return (
    <>
      <AppHeader
        breadcrumbs={[
          { label: "Projects", href: "/projects" },
          { label: project?.title ?? "Project" },
        ]}
        userName={me?.name}
      />
      <main className="mx-auto max-w-6xl px-6 py-10">
        {state !== "ready" || !project ? (
          <LoadMessage state={state} />
        ) : (
          <Overview project={project} demo={demo} />
        )}
      </main>
    </>
  );
}

function Overview({ project, demo }: { project: Project; demo: boolean }) {
  const details = [
    DOCUMENT_TYPE_LABELS[project.documentType],
    `${lookLabel(project.templateRef)} look`,
    project.deadline &&
      `${project.counterpart}'s deadline ${formatDeadline(project.deadline)}`,
  ].filter(Boolean);
  const stats = overviewStats(project.coverage, project.sourceCount);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">{project.title}</h1>
          <p className="mt-1 text-gray-600">{details.join(" · ")}</p>
        </div>
        <p className="flex gap-2" data-testid="version-badges">
          <Badge>{stageLabel(project)}</Badge>
        </p>
      </div>

      {demo && (
        <DemoNotice>
          This is an example project. Its draft, versions and counts are made
          up.
        </DemoNotice>
      )}

      <Card className="px-6 py-4">
        <Stepper
          steps={projectSteps(project)}
          currentIndex={progressIndex(project)}
        />
      </Card>

      <div className="grid gap-6 lg:grid-cols-[1fr_20rem]">
        <div className="space-y-6">
          <NextStepCard project={project} />
          {stats.length > 0 ? (
            <ul className="grid gap-4 sm:grid-cols-3">
              {stats.map((stat) => (
                <li key={stat.label}>
                  <Card className="h-full p-4">
                    <p className="text-sm text-gray-600">{stat.label}</p>
                    <p className="mt-1 text-3xl font-semibold">{stat.value}</p>
                    <p className="mt-1 text-sm text-gray-600">{stat.note}</p>
                  </Card>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-gray-600">
              Counts appear once a draft of this version has been generated.
            </p>
          )}
        </div>
        <VersionsTimeline history={project.history} />
      </div>
    </div>
  );
}
