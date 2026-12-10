"use client";

import { useRouter } from "next/navigation";
import { use, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { DemoNotice } from "@/components/ui/demo-notice";
import {
  checklistCounts,
  emptyInputValues,
  initialDecisions,
  openItemsHint,
  validateInputs,
  type Decisions,
} from "@/lib/projects/checklist";
import { getChecklist, type ChecklistData } from "@/lib/projects/source";
import type { Project } from "@/lib/projects/types";

import { LoadMessage } from "../../load-message";
import { StepFrame } from "../../step-frame";
import { useProject } from "../../use-project";
import { InputsCard } from "./inputs-card";
import { MustIncludeList } from "./must-include-list";

const FORM_ID = "checklist-form";

/** Step 5, "Before Quorum writes" (mockup p7). Nothing is saved or built yet. */
export function ChecklistStep({
  params,
}: {
  params: Promise<{ projectId: string }>;
}) {
  const { projectId } = use(params);
  const { state, project } = useProject(projectId);
  const [data, setData] = useState<ChecklistData | null | undefined>();

  useEffect(() => {
    getChecklist().then((result) => setData(result?.data ?? null));
  }, []);

  if (state !== "ready" || !project || data === undefined) {
    return (
      <StepFrame
        title="Project"
        project={null}
        stage="Checklist"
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
        stage="Checklist"
        backHref={`/projects/${project.id}/evidence`}
      >
        <p>
          The checklist needs the projects backend, which isn&apos;t built yet.
        </p>
      </StepFrame>
    );
  }
  // Keyed by project, so the ticks and values start again for another project.
  return <Checklist key={project.id} project={project} data={data} />;
}

function Checklist({
  project,
  data,
}: {
  project: Project;
  data: ChecklistData;
}) {
  const router = useRouter();
  const [decisions, setDecisions] = useState<Decisions>(() =>
    initialDecisions(data.items),
  );
  const [values, setValues] = useState(() => emptyInputValues(data.inputs));
  const [sourceNote, setSourceNote] = useState("");
  const [error, setError] = useState("");
  const counts = checklistCounts(data.items, decisions, values);

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const problem = validateInputs(values, sourceNote);
    setError(problem ?? "");
    if (!problem) {
      // Nothing is generated on demo data: go on to the project's existing draft.
      router.push(`/projects/${project.id}`);
    }
  }

  return (
    <StepFrame
      title={project.title}
      project={project}
      stage="Checklist"
      backHref={`/projects/${project.id}/evidence`}
      hint={openItemsHint(counts.openItems)}
      action={
        <Button type="submit" form={FORM_ID}>
          Build the draft
        </Button>
      }
    >
      <h1 className="text-3xl font-semibold">Before Quorum writes</h1>
      <p className="mt-2 max-w-2xl text-gray-600">
        Confirm what the response must contain and give the values only you
        know. Anything you leave blank becomes a marked input in the draft;
        nothing is guessed.
      </p>
      <div className="mt-6">
        <DemoNotice>
          Your ticks and values aren&apos;t saved, and Build the draft opens the
          demo project&apos;s existing draft instead of writing one.
        </DemoNotice>
      </div>

      <form
        id={FORM_ID}
        onSubmit={submit}
        noValidate
        className="mt-6 grid gap-6 lg:grid-cols-[1fr_22rem]"
      >
        <MustIncludeList
          items={data.items}
          decisions={decisions}
          confirmed={counts.confirmed}
          onDecide={(id, decision) =>
            setDecisions((current) => ({ ...current, [id]: decision }))
          }
        />
        <div className="space-y-4">
          <InputsCard
            fields={data.inputs}
            values={values}
            sourceNote={sourceNote}
            error={error}
            onChange={(key, value) =>
              setValues((current) => ({ ...current, [key]: value }))
            }
            onNoteChange={setSourceNote}
          />
          <p className="rounded-xl bg-brand-50 p-4 text-sm text-brand-900">
            <span className="font-semibold">What happens next.</span> Quorum
            writes each section from the evidence you saw, checks every claim,
            and opens the draft. About 2 minutes.
          </p>
        </div>
      </form>
    </StepFrame>
  );
}
