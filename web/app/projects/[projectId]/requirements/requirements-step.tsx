"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";

import { Button, buttonClassName } from "@/components/ui/button";
import { DemoNotice } from "@/components/ui/demo-notice";
import { ApiError } from "@/lib/api";
import {
  groupRequirements,
  keepAsIs,
  renameGroup,
  RequirementEditError,
  requirementSummary,
  restoreApplicable,
  unclearHint,
} from "@/lib/projects/requirements";
import { type Correction, saveCorrection } from "@/lib/projects/rfp";
import { getRequirements, type RequirementsData } from "@/lib/projects/source";
import type { Coverage, Project, Requirement } from "@/lib/projects/types";

import { LoadMessage } from "../../load-message";
import { StepFrame } from "../../step-frame";
import { useProject } from "../../use-project";
import { AddRequirementForm } from "./add-requirement-form";
import { OriginalList } from "./original-list";
import { RequirementNotices } from "./requirement-notices";
import type { Action } from "./requirement-actions";
import { RequirementGroup } from "./requirement-group";
import { RfpClausePanel } from "./rfp-clause-panel";
import { RfpUpload } from "./rfp-upload";
import { SkippedSections } from "./skipped-sections";

/** Step 3, "Check what … is asking for" (mockup p5). Corrections are saved by the API (#41). */
export function RequirementsStep({
  params,
}: {
  params: Promise<{ projectId: string }>;
}) {
  const { projectId } = use(params);
  const { state, me, project } = useProject(projectId);
  // Bumped after an upload or an Include, so the list loads again.
  const [reloads, setReloads] = useState(0);
  const reload = () => setReloads((count) => count + 1);
  const [data, setData] = useState<RequirementsData | null | undefined>();

  const [demo, setDemo] = useState(false);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    getRequirements(projectId)
      .then((result) => {
        if (active) {
          setDemo(result?.demo ?? false);
          setData(result?.data ?? null);
          setFailed(false);
        }
      })
      .catch(() => {
        if (active) {
          setFailed(true);
          setData(null);
        }
      });
    return () => {
      active = false;
    };
  }, [projectId, reloads]);

  if (state !== "ready" || !project || data === undefined) {
    return (
      <StepFrame
        title="Project"
        project={null}
        stage="Requirements"
        backHref="/projects"
      >
        <LoadMessage state={state === "ready" ? "loading" : state} />
      </StepFrame>
    );
  }
  if (data === null) {
    return (
      <StepFrame
        title={project.title}
        project={project}
        stage="Requirements"
        backHref={`/projects/${project.id}`}
      >
        <p>
          {failed
            ? "Could not load the requirements."
            : "No extracted requirements are ready for this project."}
        </p>
        {!failed && me?.role === "author" && (
          <RfpUpload projectId={project.id} onDone={reload} />
        )}
      </StepFrame>
    );
  }
  // Keyed by project and reload, so the corrections start again from the new extraction.
  return (
    <RequirementsCheck
      key={`${project.id}-${reloads}`}
      project={project}
      data={data}
      demo={demo}
      canInclude={!demo && me?.role === "author"}
      onReload={reload}
    />
  );
}

function RequirementsCheck({
  demo,
  project,
  data,
  canInclude,
  onReload,
}: {
  project: Project;
  data: RequirementsData;
  demo: boolean;
  canInclude: boolean;
  onReload: () => void;
}) {
  const [list, setList] = useState<Requirement[]>(data.requirements);
  const [groups, setGroups] = useState(data.groups);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [action, setAction] = useState<Action | null>(null);
  const [adding, setAdding] = useState(false);
  const [showOriginal, setShowOriginal] = useState(false);
  const [revision, setRevision] = useState(data.revision);
  const [saveError, setSaveError] = useState<string | null>(null);

  const summary = requirementSummary(list, groups);
  const { drafted, notDrafted } = groupRequirements(list, groups);
  const selected = list.find((r) => r.id === selectedId) ?? null;

  function show(next: Requirement[]) {
    setList(next);
    setAction(null);
    setAdding(false);
    // A split or merge removes the selected id; pick nothing rather than a stranger.
    if (!next.some((r) => r.id === selectedId)) setSelectedId(null);
  }

  /**
   * The local rules have already checked the change (`next`). On demo data that is all;
   * on a real document the API saves it and the screen shows the saved list (#41).
   */
  async function apply(next: Requirement[], correction: Correction) {
    if (demo) {
      show(next);
      return;
    }
    setSaveError(null);
    try {
      await saveCorrection(project.id, revision, correction);
      const fresh = await getRequirements(project.id);
      if (!fresh) throw new Error("The requirements could not be reloaded.");
      setRevision(fresh.data.revision);
      show(fresh.data.requirements);
    } catch (problem) {
      setSaveError(
        problem instanceof ApiError && problem.status === 409
          ? "Someone changed these requirements meanwhile. Reload the page to see their changes."
          : problem instanceof ApiError
            ? problem.detail
            : "The change was not saved.",
      );
    }
  }

  function rename(groupId: string, name: string): string | null {
    try {
      setGroups(renameGroup(groups, groupId, name));
      return null;
    } catch (problem) {
      if (!(problem instanceof RequirementEditError)) throw problem;
      return problem.message;
    }
  }

  const rowHandlers = {
    selectedId,
    onSelect: (id: string) => {
      setSelectedId(id);
      setAction(null);
    },
    onKeepAsIs: (id: string) =>
      apply(keepAsIs(list, id), { action: "keep", id }),
    onEdit: (id: string) => {
      setSelectedId(id);
      setAction("edit");
    },
  };

  return (
    <StepFrame
      title={project.title}
      project={project}
      stage="Requirements"
      backHref={`/projects/${project.id}/template`}
      hint={unclearHint(summary)}
      action={
        <Link
          href={`/projects/${project.id}/evidence`}
          className={buttonClassName("primary")}
        >
          Find our evidence
        </Link>
      }
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-2xl">
          <h1 className="text-3xl font-semibold">
            Check what {project.counterpart || "the buyer"} is asking for
          </h1>
          <p className="mt-2 text-gray-600">
            Quorum found {data.requirements.length} requirements and grouped
            them into {summary.groups} sections of the draft. Fix anything
            wrong. The first extraction is always kept.
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            variant="secondary"
            aria-pressed={showOriginal}
            onClick={() => setShowOriginal(!showOriginal)}
          >
            {showOriginal ? "Hide original" : "Show original"}
          </Button>
          <Button variant="secondary" onClick={() => setAdding(true)}>
            Add a requirement
          </Button>
        </div>
      </div>

      <div className="mt-4 space-y-3">
        {demo && (
          <DemoNotice>
            The requirements come from the demo Beta RFP. Your corrections
            aren&apos;t saved yet.
          </DemoNotice>
        )}
        <RequirementNotices
          unclearToCheck={summary.unclearToCheck}
          notDrafted={summary.notDrafted}
          ignoredLines={data.notes.ignoredInstructionLines}
        />
        {saveError && (
          <p role="alert" className="text-sm text-red-700">
            {saveError}
          </p>
        )}
        <CoverageLine
          coverage={data.notes.coverage}
          netAdded={data.notes.netAdded}
        />
        <SkippedSections
          projectId={project.id}
          sections={data.notes.skippedSections}
          canInclude={canInclude}
          onIncluded={onReload}
        />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_20rem]">
        <div className="space-y-4">
          {adding && (
            <AddRequirementForm
              list={list}
              groups={groups}
              onApply={apply}
              onCancel={() => setAdding(false)}
            />
          )}
          {showOriginal && <OriginalList requirements={data.original} />}
          {drafted.map(({ group, requirements }) => (
            <RequirementGroup
              key={group.id}
              title={group.name}
              requirements={requirements}
              onRename={(name) => rename(group.id, name)}
              {...rowHandlers}
            />
          ))}
          {notDrafted.length > 0 && (
            <RequirementGroup
              title="Not drafted"
              note="Listed in the compliance matrix"
              requirements={notDrafted}
              {...rowHandlers}
            />
          )}
        </div>
        <div className="lg:sticky lg:top-4 lg:self-start">
          <RfpClausePanel
            documentId={demo ? null : project.id}
            requirement={selected}
            excerpts={data.excerpts}
            list={list}
            groups={groups}
            action={action}
            onAction={setAction}
            onApply={apply}
            onRestore={(id) =>
              apply(restoreApplicable(list, id), { action: "restore", id })
            }
          />
        </div>
      </div>
    </StepFrame>
  );
}

/** What happened to every part of the RFP (M6 coverage ledger, #36). */
function CoverageLine({
  coverage,
  netAdded,
}: {
  coverage: Coverage;
  netAdded: number;
}) {
  const parts = [
    `${coverage.processed} parts read for requirements`,
    `${coverage.noRequirement} with none`,
    coverage.skippedBoilerplate > 0 &&
      `${coverage.skippedBoilerplate} skipped as boilerplate`,
    coverage.ocrPages > 0 &&
      `${coverage.ocrPages} scanned pages read by the AI`,
    netAdded > 0 &&
      `${netAdded} found by a second check (marked unclear: please look)`,
  ].filter(Boolean);
  const problems = coverage.unreadable + coverage.failed;
  return (
    <p className="text-sm text-gray-600" data-testid="coverage">
      {parts.join(" · ")}.
      {problems > 0 && (
        <span className="font-semibold text-red-700">
          {" "}
          {problems} parts could not be read: check those pages yourself.
        </span>
      )}
    </p>
  );
}
