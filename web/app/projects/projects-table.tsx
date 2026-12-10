"use client";

import Link from "next/link";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { StageBar } from "@/components/ui/stage-bar";
import { formatUpdated } from "@/lib/projects/format";
import {
  filterCounts,
  filterProjects,
  openItemsBadge,
  progressIndex,
  PROJECT_FILTERS,
  stageLabel,
  type ProjectFilter,
} from "@/lib/projects/stages";
import {
  DOCUMENT_TYPE_LABELS,
  STAGES,
  type Project,
} from "@/lib/projects/types";

/** "All projects" with its filters and table (mockup p1). */
export function ProjectsTable({ projects }: { projects: Project[] }) {
  const [filter, setFilter] = useState<ProjectFilter>("all");
  const counts = filterCounts(projects);
  const shown = filterProjects(projects, filter);

  return (
    <section aria-labelledby="all-projects">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="all-projects" className="text-lg font-semibold">
          All projects
        </h2>
        <div role="group" aria-label="Filter projects" className="flex gap-1.5">
          {PROJECT_FILTERS.map(({ id, label }) => (
            <button
              key={id}
              type="button"
              aria-pressed={filter === id}
              onClick={() => setFilter(id)}
              className={`rounded-full px-2.5 py-1 text-xs font-semibold focus-visible:outline-2 focus-visible:outline-brand-500 ${filter === id ? "bg-brand-50 text-brand-800" : "bg-gray-100 text-gray-700 hover:bg-gray-200"}`}
            >
              {label} {counts[id]}
            </button>
          ))}
        </div>
      </div>

      <Card className="mt-3 overflow-hidden">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-gray-200 bg-gray-50 text-xs text-gray-600">
            <tr>
              <th scope="col" className="px-4 py-3 font-medium">
                Project
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Document type
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Stage
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Updated
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Open items
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {shown.map((project) => (
              <ProjectRow key={project.id} project={project} />
            ))}
          </tbody>
        </table>
        {shown.length === 0 && (
          <p className="px-4 py-8 text-center text-sm text-gray-600">
            No projects here yet.
          </p>
        )}
      </Card>
      <p className="mt-2 text-xs text-gray-500">Stages: {STAGES.join(", ")}.</p>
    </section>
  );
}

function ProjectRow({ project }: { project: Project }) {
  const label = stageLabel(project);
  const index = progressIndex(project);
  const badge = openItemsBadge(project);
  const updated = formatUpdated(project.updatedAt);
  const stageNumber = Math.min(index + 1, STAGES.length);

  return (
    <tr data-testid="project-row">
      <td className="px-4 py-3">
        <Link
          href={`/projects/${project.id}`}
          className="font-semibold text-gray-900 hover:underline focus-visible:outline-2 focus-visible:outline-brand-500"
        >
          {project.title}
        </Link>
        {project.demo && (
          <Badge tone="warning" className="ml-2 align-middle">
            Demo
          </Badge>
        )}
        <p className="text-xs text-gray-600">{project.subtitle}</p>
      </td>
      <td className="px-4 py-3 text-gray-700">
        {DOCUMENT_TYPE_LABELS[project.documentType]}
      </td>
      <td className="px-4 py-3">
        <p className="mb-1 text-gray-800">{label}</p>
        <StageBar
          count={STAGES.length}
          currentIndex={index}
          label={
            project.finished
              ? "All stages done"
              : `Stage ${stageNumber} of ${STAGES.length}: ${project.stage}`
          }
        />
      </td>
      <td className="px-4 py-3 text-gray-700">
        {updated ?? (
          <span className="text-gray-400">
            <span aria-hidden="true">—</span>
            <span className="sr-only">Not recorded</span>
          </span>
        )}
      </td>
      <td className="px-4 py-3">
        <Badge tone={badge.tone}>{badge.label}</Badge>
      </td>
    </tr>
  );
}
