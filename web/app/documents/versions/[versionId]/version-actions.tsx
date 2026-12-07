"use client";

import type { User, Version } from "@/lib/api";

type Props = {
  version: Version;
  me: User;
  dirty: boolean;
  busy: boolean;
  onSubmit: () => void;
  onDecision: (decision: "approve" | "return") => void;
  onNewDraft: () => void;
};

/** The workflow buttons this user may use on this version right now. */
export function VersionActions({
  version,
  me,
  dirty,
  busy,
  onSubmit,
  onDecision,
  onNewDraft,
}: Props) {
  const isAuthor = me.role === "author";
  const buttons: [string, () => void, boolean][] = [];

  if (version.state === "draft" && version.author_id === me.id) {
    buttons.push(["Submit for review", onSubmit, dirty]);
  }
  if (version.state === "submitted" && me.role === "reviewer") {
    buttons.push(["Approve", () => onDecision("approve"), false]);
    buttons.push(["Return for changes", () => onDecision("return"), false]);
  }
  if (
    isAuthor &&
    (version.state === "returned" || version.state === "approved")
  ) {
    buttons.push(["Start a new draft", onNewDraft, false]);
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      {buttons.map(([label, action, blocked]) => (
        <button
          key={label}
          type="button"
          onClick={action}
          disabled={busy || blocked}
          title={blocked ? "Save your changes first" : undefined}
          className="rounded border px-3 py-1 text-sm hover:bg-gray-50 focus-visible:outline-2 disabled:opacity-50"
        >
          {label}
        </button>
      ))}
    </div>
  );
}
