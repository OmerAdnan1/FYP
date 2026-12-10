"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";

import { buttonClassName } from "@/components/ui/button";
import { DemoNotice } from "@/components/ui/demo-notice";
import { countSourceUses, pairWithRequirements } from "@/lib/projects/evidence";
import { getEvidence, type EvidenceData } from "@/lib/projects/source";

import { LoadMessage } from "../../load-message";
import { StepFrame } from "../../step-frame";
import { useProject } from "../../use-project";
import { EvidenceSummary } from "./evidence-summary";
import { EvidenceTable } from "./evidence-table";
import { SourcesCard } from "./sources-card";

/** Step 4, "What your knowledge says" (mockup p6). Nothing is written yet. */
export function EvidenceStep({
  params,
}: {
  params: Promise<{ projectId: string }>;
}) {
  const { projectId } = use(params);
  const { state, project } = useProject(projectId);
  const [data, setData] = useState<EvidenceData | null | undefined>();

  useEffect(() => {
    getEvidence().then((result) => setData(result?.data ?? null));
  }, []);

  if (state !== "ready" || !project || data === undefined) {
    return (
      <StepFrame
        title="Project"
        project={null}
        stage="Evidence"
        backHref="/projects"
      >
        <LoadMessage state={state === "ready" ? "loading" : state} />
      </StepFrame>
    );
  }

  const back =
    project.documentType === "tender_response" ? "requirements" : "template";
  return (
    <StepFrame
      title={project.title}
      project={project}
      stage="Evidence"
      backHref={`/projects/${project.id}/${back}`}
      action={
        data && (
          <Link
            href={`/projects/${project.id}/checklist`}
            className={buttonClassName("primary")}
          >
            Continue to checklist
          </Link>
        )
      }
    >
      <h1 className="text-3xl font-semibold">What your knowledge says</h1>
      <p className="mt-2 max-w-2xl text-gray-600">
        For each requirement, the best passage in your company&apos;s own
        documents. Nothing is written yet. This is what the draft will be built
        from, so check it now.
      </p>

      {data === null ? (
        <p className="mt-6">
          Finding evidence per requirement needs the Memory module, which
          isn&apos;t connected to this screen yet.
        </p>
      ) : (
        <>
          <div className="mt-6 space-y-4">
            <DemoNotice>
              The passages come from the demo Alpha documents. Only approved
              company documents are ever used as evidence; drafts and the RFP
              never are.
            </DemoNotice>
            <EvidenceSummary rows={data.rows} />
          </div>
          <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_18rem]">
            <EvidenceTable
              pairs={pairWithRequirements(data.rows, data.requirements)}
            />
            <SourcesCard
              sources={data.sources}
              uses={countSourceUses(data.rows)}
            />
          </div>
        </>
      )}
    </StepFrame>
  );
}
