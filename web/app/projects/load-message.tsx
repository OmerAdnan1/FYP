import Link from "next/link";

import type { ProjectLoadState } from "./use-project";

/** What a project page shows while it loads or when it can't. */
export function LoadMessage({ state }: { state: ProjectLoadState }) {
  switch (state) {
    case "loading":
      return <p className="mt-8">Loading the project…</p>;
    case "logged-out":
      return (
        <p className="mt-8">
          You are not logged in.{" "}
          <Link href="/login" className="underline">
            Log in
          </Link>{" "}
          first.
        </p>
      );
    case "not-found":
      return (
        <p className="mt-8">
          This project doesn&apos;t exist, or demo data is turned off.{" "}
          <Link href="/projects" className="underline">
            Back to projects
          </Link>
        </p>
      );
    case "error":
      return (
        <p role="alert" className="mt-8 text-red-700">
          Could not load the project. Check that the API is running.
        </p>
      );
    case "ready":
      return null;
  }
}
