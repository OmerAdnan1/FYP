"use client";

import { useEffect, useState } from "react";

import { api, type Commit } from "@/lib/api";

/** The commits of this version, newest first. Reloads when the head moves. */
export function HistoryPanel({
  versionId,
  head,
}: {
  versionId: string;
  head: string | null;
}) {
  const [commits, setCommits] = useState<Commit[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let current = true;
    api<Commit[]>(`/versions/${versionId}/history`)
      .then((loaded) => {
        if (current) {
          setCommits(loaded);
          setFailed(false);
        }
      })
      .catch(() => current && setFailed(true));
    return () => {
      current = false;
    };
  }, [versionId, head]);

  return (
    <section aria-label="History" className="text-sm">
      <h2 className="font-medium">History</h2>
      {failed && (
        <p role="alert" className="text-red-700">
          Could not load the history.
        </p>
      )}
      {!failed && commits === null && <p>Loading…</p>}
      {commits && (
        <ol className="mt-2 space-y-1" data-testid="history">
          {commits.map((commit) => (
            <li key={commit.sha}>
              <span className="font-mono text-xs text-gray-500">
                {commit.sha.slice(0, 7)}
              </span>{" "}
              {commit.message.trim()}
              <span className="block text-xs text-gray-500">
                {commit.author_name} ·{" "}
                {new Date(commit.committed_at).toLocaleString()}
              </span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
