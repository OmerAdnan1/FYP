import Link from "next/link";
import type { ReactNode } from "react";

import { AppHeader } from "@/components/ui/app-header";
import { Stepper } from "@/components/ui/stepper";
import type { User, Version } from "@/lib/api";
import { stageFromVersionState, stepPath } from "@/lib/projects/stages";
import { STAGES, type VersionState } from "@/lib/projects/types";

/**
 * The top of the draft editor (mockup p8): breadcrumbs, the title with the version's
 * state, the workflow and export buttons, and the guided-flow stepper.
 */
export function EditorHeader({
  version,
  me,
  editable,
  actions,
}: {
  version: Version;
  me: User;
  editable: boolean;
  /** The workflow and export buttons. */
  actions: ReactNode;
}) {
  const stage = stageFromVersionState(version.state as VersionState);
  const steps = STAGES.map((label) => ({
    label,
    href: stepPath(version.document_id, version.id, label) ?? undefined,
  }));

  return (
    <>
      <AppHeader
        breadcrumbs={[
          { label: "Projects", href: "/projects" },
          { label: version.title, href: `/projects/${version.document_id}` },
          { label: `v${version.number}` },
        ]}
        orgName={me.org_name}
        userName={me.name}
      />
      <div className="border-b border-gray-200 bg-white px-6 py-3">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-semibold">{version.title}</h1>
            <p className="text-sm text-gray-600" data-testid="version-status">
              v{version.number} · <strong>{version.state}</strong>
              {version.tag &&
                ` · tag ${version.tag} (${version.commit_sha?.slice(0, 7)})`}
              {!editable && " · read-only"}
              {version.based_on_id && (
                <>
                  {" · "}
                  <Link
                    href={`/documents/compare?before=${version.based_on_id}&after=${version.id}`}
                    className="underline"
                  >
                    Compare with the version it came from
                  </Link>
                </>
              )}
            </p>
          </div>
          <div className="flex flex-wrap items-start gap-3">{actions}</div>
        </div>
        <div className="mt-3 border-t border-gray-100 pt-3">
          <Stepper steps={steps} currentIndex={STAGES.indexOf(stage)} />
        </div>
      </div>
    </>
  );
}
