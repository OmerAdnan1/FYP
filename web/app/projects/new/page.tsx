import Link from "next/link";

import { Button } from "@/components/ui/button";
import { DemoNotice } from "@/components/ui/demo-notice";
import { demoDataEnabled } from "@/lib/projects/source";

import { StepFrame } from "../step-frame";
import { BRIEF_FORM_ID, BriefForm } from "./brief-form";

/** Step 1, the brief (mockup p3). Works on demo data only until projects have a backend. */
export default function NewProjectPage() {
  const demo = demoDataEnabled();
  return (
    <StepFrame
      title="New project"
      project={null}
      stage="Brief"
      backHref="/projects"
      backLabel="Cancel"
      action={
        demo && (
          <Button type="submit" form={BRIEF_FORM_ID}>
            Continue to template
          </Button>
        )
      }
    >
      <div className="mx-auto max-w-2xl">
        <h1 className="text-3xl font-semibold">What are we writing?</h1>
        <p className="mt-2 text-gray-600">
          Give Quorum the tender and say what you need. The next steps use this
          to pick a template and list the requirements.
        </p>
        <div className="mt-6">
          {demo ? (
            <>
              <DemoNotice>
                Nothing on this page is saved or uploaded yet. Continue opens
                the demo Beta tender.
              </DemoNotice>
              <div className="mt-6">
                <BriefForm />
              </div>
            </>
          ) : (
            <p>
              Starting a project from a brief needs the projects backend, which
              isn&apos;t built yet. For now,{" "}
              <Link href="/documents" className="underline">
                create a document
              </Link>{" "}
              instead.
            </p>
          )}
        </div>
      </div>
    </StepFrame>
  );
}
