import Link from "next/link";

import type { MeetingSource, MeetingState, User } from "@/lib/api";
import { SOURCE_LABELS, STATE_LABELS } from "@/lib/meetings";

/*
 * Small styling pieces for the Meetings pages only. The rest of the app keeps its own look
 * for now; these can move to `components/ui` when the whole app is styled.
 */

export const buttonPrimary =
  "inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-500 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 disabled:cursor-not-allowed disabled:opacity-50";

export const buttonSecondary =
  "inline-flex items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 disabled:cursor-not-allowed disabled:opacity-50";

export const fieldLabel =
  "flex flex-col gap-1 text-sm font-medium text-slate-700";

export const fieldInput =
  "rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-900 shadow-sm focus:border-indigo-500 focus:outline-2 focus:outline-indigo-200";

/** The top bar of the Meetings pages. */
export function MeetingsHeader({ user }: { user?: User | null }) {
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-6 py-3">
        <nav aria-label="Main" className="flex items-center gap-6 text-sm">
          <Link href="/" className="text-base font-semibold text-slate-900">
            Quorum
          </Link>
          <Link
            href="/documents"
            className="text-slate-600 hover:text-slate-900"
          >
            Documents
          </Link>
          <Link href="/meetings" className="font-medium text-indigo-700">
            Meetings
          </Link>
        </nav>
        {user && (
          <p className="text-sm text-slate-600">
            {user.name} · <span className="font-medium">{user.org_name}</span>
          </p>
        )}
      </div>
    </header>
  );
}

/** A white panel with a heading, an optional line under it and an optional button on the right. */
export function Card({
  id,
  title,
  description,
  action,
  children,
}: {
  id: string;
  title: string;
  description?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section
      aria-labelledby={id}
      className="rounded-xl border border-slate-200 bg-white shadow-sm"
    >
      <div className="flex items-start justify-between gap-4 border-b border-slate-100 px-5 py-4">
        <div>
          <h2 id={id} className="text-base font-semibold text-slate-900">
            {title}
          </h2>
          {description && (
            <p className="mt-0.5 text-sm text-slate-500">{description}</p>
          )}
        </div>
        {action}
      </div>
      <div className="px-5 py-4">{children}</div>
    </section>
  );
}

const STATE_TONES: Record<MeetingState, string> = {
  imported: "bg-sky-50 text-sky-800 ring-sky-200",
  transcript_checked: "bg-cyan-50 text-cyan-800 ring-cyan-200",
  extracted: "bg-violet-50 text-violet-800 ring-violet-200",
  draft: "bg-amber-50 text-amber-800 ring-amber-200",
  in_review: "bg-indigo-50 text-indigo-800 ring-indigo-200",
  approved: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  rejected: "bg-rose-50 text-rose-800 ring-rose-200",
};

const badge =
  "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset";

/** A meeting's state, always named in text (colour only helps). */
export function StateBadge({ state }: { state: MeetingState }) {
  return (
    <span className={`${badge} ${STATE_TONES[state]}`}>
      <span aria-hidden className="size-1.5 rounded-full bg-current" />
      {STATE_LABELS[state]}
    </span>
  );
}

export function SourceBadge({ source }: { source: MeetingSource }) {
  const tone =
    source === "fireflies"
      ? "bg-fuchsia-50 text-fuchsia-800 ring-fuchsia-200"
      : "bg-slate-50 text-slate-700 ring-slate-200";
  return <span className={`${badge} ${tone}`}>{SOURCE_LABELS[source]}</span>;
}

/** A result line: errors are announced at once, other messages politely. */
export function Message({
  kind,
  children,
}: {
  kind: "error" | "success" | "info";
  children: React.ReactNode;
}) {
  const tone = {
    error: "border-rose-200 bg-rose-50 text-rose-800",
    success: "border-emerald-200 bg-emerald-50 text-emerald-800",
    info: "border-slate-200 bg-slate-50 text-slate-700",
  }[kind];
  return (
    <p
      role={kind === "error" ? "alert" : "status"}
      className={`rounded-lg border px-3 py-2 text-sm ${tone}`}
    >
      {children}
    </p>
  );
}

/** A dashed box for "nothing here yet". */
export function EmptyState({ children }: { children: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-slate-300 px-4 py-8 text-center text-sm text-slate-500">
      {children}
    </div>
  );
}

/** The page frame: grey background, the top bar, and a centred content column. */
export function MeetingsFrame({
  user,
  children,
}: {
  user?: User | null;
  children: React.ReactNode;
}) {
  return (
    <div className="min-h-screen bg-slate-50">
      <MeetingsHeader user={user} />
      <main className="mx-auto max-w-6xl px-6 py-8">{children}</main>
    </div>
  );
}
