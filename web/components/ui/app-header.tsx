import Link from "next/link";
import type { ReactNode } from "react";

import { initials } from "./initials";

export type Crumb = { label: string; href?: string };

/**
 * The top bar on every screen. With `breadcrumbs` it shows "Quorum / Projects / …"
 * (inside a project); without, the Projects and Knowledge tabs (the projects list).
 * `actions` sits on the right, e.g. "Save and exit" or "Submit v2 for review".
 */
export function AppHeader({
  breadcrumbs,
  orgName,
  userName,
  actions,
}: {
  breadcrumbs?: Crumb[];
  orgName?: string;
  userName?: string;
  actions?: ReactNode;
}) {
  return (
    <header className="border-b border-gray-200 bg-white">
      <div className="flex h-14 items-center gap-6 px-6">
        <Link
          href="/projects"
          className="text-lg font-bold text-gray-900 focus-visible:outline-2 focus-visible:outline-brand-500"
        >
          Quorum
        </Link>
        {breadcrumbs ? <Breadcrumbs crumbs={breadcrumbs} /> : <MainTabs />}
        <div className="ml-auto flex items-center gap-3">
          {actions}
          {orgName && <span className="text-sm text-gray-600">{orgName}</span>}
          {userName && (
            <span
              title={userName}
              className="flex size-8 items-center justify-center rounded-full bg-brand-50 text-xs font-semibold text-brand-800"
            >
              <span aria-hidden="true">{initials(userName)}</span>
              <span className="sr-only">Signed in as {userName}</span>
            </span>
          )}
        </div>
      </div>
    </header>
  );
}

function MainTabs() {
  return (
    <nav aria-label="Main" className="flex h-full items-stretch gap-5 text-sm">
      <Link
        href="/projects"
        aria-current="page"
        className="flex items-center border-b-2 border-brand-700 font-semibold text-gray-900"
      >
        Projects
      </Link>
      {/* The Knowledge screen belongs to the Memory module and doesn't exist yet. */}
      <span
        aria-disabled="true"
        title="Comes with the Memory module"
        className="flex items-center text-gray-400"
      >
        Knowledge
      </span>
    </nav>
  );
}

function Breadcrumbs({ crumbs }: { crumbs: Crumb[] }) {
  return (
    <nav aria-label="Breadcrumb" className="min-w-0 text-sm">
      <ol className="flex items-center gap-2">
        {crumbs.map((crumb, index) => {
          const last = index === crumbs.length - 1;
          return (
            <li key={index} className="flex min-w-0 items-center gap-2">
              <span aria-hidden="true" className="text-gray-400">
                /
              </span>
              {crumb.href && !last ? (
                <Link
                  href={crumb.href}
                  className="text-gray-600 hover:underline"
                >
                  {crumb.label}
                </Link>
              ) : (
                <span
                  aria-current={last ? "page" : undefined}
                  className="truncate font-semibold text-gray-900"
                >
                  {crumb.label}
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
