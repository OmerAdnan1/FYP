"use client";

import Link from "next/link";
import { use, useState } from "react";

import { buttonClassName } from "@/components/ui/button";
import { DemoNotice } from "@/components/ui/demo-notice";
import {
  afterTemplateHref,
  DOCUMENT_TYPE_OPTIONS,
  looksFor,
} from "@/lib/projects/templates";
import type { DocumentType, Project } from "@/lib/projects/types";

import { LoadMessage } from "../../load-message";
import { StepFrame } from "../../step-frame";
import { useProject } from "../../use-project";
import { LookPicker } from "./look-picker";
import { OutlinePanel } from "./outline-panel";
import { TypePicker } from "./type-picker";

/** Step 2, "Choose the template" (mockup p4). The choice isn't saved yet. */
export function TemplateStep({
  params,
}: {
  params: Promise<{ projectId: string }>;
}) {
  const { projectId } = use(params);
  const { state, project } = useProject(projectId);

  if (state !== "ready" || !project) {
    return (
      <StepFrame
        title="Project"
        project={null}
        stage="Template"
        backHref="/projects"
      >
        <LoadMessage state={state} />
      </StepFrame>
    );
  }
  // Keyed by project, so the choices start again from the project's own.
  return <TemplateChoice key={project.id} project={project} />;
}

function TemplateChoice({ project }: { project: Project }) {
  const [documentType, setDocumentType] = useState<DocumentType>(
    project.documentType,
  );
  const [lookRef, setLookRef] = useState(project.templateRef);
  const allowedLooks = looksFor(documentType);
  // A look that doesn't fit the type (Alpha's tender look for a proposal) falls back.
  const look = allowedLooks.find((l) => l.ref === lookRef) ?? allowedLooks[0];
  const option = DOCUMENT_TYPE_OPTIONS.find((o) => o.id === documentType);
  const isTender = documentType === "tender_response";

  return (
    <StepFrame
      title={project.title}
      project={project}
      stage="Template"
      backHref={`/projects/${project.id}`}
      hint={isTender ? "Reading the RFP takes about a minute." : undefined}
      action={
        <Link
          href={afterTemplateHref(project.id, documentType)}
          className={buttonClassName("primary")}
        >
          {isTender
            ? "Read the RFP and list requirements"
            : "Find our evidence"}
        </Link>
      }
    >
      <h1 className="text-3xl font-semibold">Choose the template</h1>
      <p className="mt-2 max-w-3xl text-gray-600">
        The document type decides which sections the draft has. The look decides
        fonts, logo and cover page. You can change the look later without
        touching the content.
      </p>
      <div className="mt-6">
        <DemoNotice>
          These are the outlines and looks in Quorum&apos;s templates folder.
          Your choice here isn&apos;t saved yet: projects have no backend.
        </DemoNotice>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_20rem]">
        <div className="space-y-8">
          <TypePicker
            value={documentType}
            hasRfp={project.hasRfp}
            onChange={setDocumentType}
          />
          <LookPicker
            looks={allowedLooks}
            value={look.ref}
            onChange={setLookRef}
          />
        </div>
        {option && <OutlinePanel option={option} />}
      </div>
    </StepFrame>
  );
}
