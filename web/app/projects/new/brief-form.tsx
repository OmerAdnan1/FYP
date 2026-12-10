"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { describedBy, Field, inputClassName } from "@/components/ui/field";
import {
  suggestProjectName,
  validateBrief,
  type Brief,
  type BriefErrors,
  type RfpFile,
} from "@/lib/projects/brief";
import {
  DEMO_BETA_TENDER_ID,
  DEMO_BRIEF,
  DEMO_RFP_FILE,
} from "@/lib/projects/demo-data";

import { RfpFileField } from "./rfp-file-field";

export const BRIEF_FORM_ID = "brief-form";

// Starts filled with the demo Beta tender's brief, as in the mockup.
const DEMO_START: Brief = {
  need: DEMO_BRIEF,
  counterpart: "Beta",
  deadline: "2027-01-15T12:00",
  projectName: suggestProjectName("Beta"),
  file: { name: DEMO_RFP_FILE.name, size: 1 },
};

/** "What are we writing?" (mockup p3). On demo data nothing is saved or uploaded. */
export function BriefForm() {
  const router = useRouter();
  const [brief, setBrief] = useState<Brief>(DEMO_START);
  const [nameEdited, setNameEdited] = useState(false);
  const [errors, setErrors] = useState<BriefErrors>({});
  // The demo file is "already read"; a file picked here only has a name and size.
  const [fileIsDemo, setFileIsDemo] = useState(true);

  function update(changes: Partial<Brief>) {
    setBrief((current) => ({ ...current, ...changes }));
  }

  function changeCounterpart(counterpart: string) {
    // Keep suggesting a name until the person types their own.
    update(
      nameEdited
        ? { counterpart }
        : { counterpart, projectName: suggestProjectName(counterpart) },
    );
  }

  function changeFile(file: RfpFile | null) {
    setFileIsDemo(false);
    update({ file });
  }

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const found = validateBrief(brief);
    setErrors(found);
    if (Object.keys(found).length === 0) {
      // No projects backend yet: go on with the demo Beta tender.
      router.push(`/projects/${DEMO_BETA_TENDER_ID}/template`);
    }
  }

  const fileDetail = fileIsDemo
    ? `${DEMO_RFP_FILE.pages} pages · read and indexed as an RFP`
    : `${((brief.file?.size ?? 0) / 1024 / 1024).toFixed(1)} MB · chosen on this computer, not uploaded (demo)`;
  const errorCount = Object.keys(errors).length;

  return (
    <form id={BRIEF_FORM_ID} onSubmit={submit} noValidate className="space-y-6">
      {errorCount > 0 && (
        <p role="alert" className="text-sm font-semibold text-red-700">
          Fix {errorCount === 1 ? "1 field" : `${errorCount} fields`} below to
          continue.
        </p>
      )}

      <RfpFileField
        file={brief.file}
        detail={fileDetail}
        error={errors.file}
        onChange={changeFile}
      />

      <Field
        id="need"
        label="What do you need?"
        hint="Plain words are fine. This guides tone and emphasis; it does not add facts."
        error={errors.need}
      >
        <textarea
          id="need"
          rows={3}
          value={brief.need}
          onChange={(event) => update({ need: event.target.value })}
          aria-describedby={describedBy("need", {
            hint: true,
            error: errors.need,
          })}
          aria-invalid={errors.need ? true : undefined}
          className={inputClassName(Boolean(errors.need))}
        />
      </Field>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="counterpart" label="Counterpart" error={errors.counterpart}>
          <input
            id="counterpart"
            value={brief.counterpart}
            onChange={(event) => changeCounterpart(event.target.value)}
            aria-describedby={describedBy("counterpart", {
              error: errors.counterpart,
            })}
            aria-invalid={errors.counterpart ? true : undefined}
            className={inputClassName(Boolean(errors.counterpart))}
          />
        </Field>
        <Field id="deadline" label="Their deadline" error={errors.deadline}>
          <input
            id="deadline"
            type="datetime-local"
            value={brief.deadline}
            onChange={(event) => update({ deadline: event.target.value })}
            aria-describedby={describedBy("deadline", {
              error: errors.deadline,
            })}
            aria-invalid={errors.deadline ? true : undefined}
            className={inputClassName(Boolean(errors.deadline))}
          />
        </Field>
      </div>

      <Field id="project-name" label="Project name" error={errors.projectName}>
        <input
          id="project-name"
          value={brief.projectName}
          onChange={(event) => {
            setNameEdited(true);
            update({ projectName: event.target.value });
          }}
          aria-describedby={describedBy("project-name", {
            error: errors.projectName,
          })}
          aria-invalid={errors.projectName ? true : undefined}
          className={inputClassName(Boolean(errors.projectName))}
        />
      </Field>
    </form>
  );
}
