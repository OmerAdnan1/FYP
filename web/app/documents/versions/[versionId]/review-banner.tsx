"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { api, type LastReviewed } from "@/lib/api";

/**
 * For a reviewer: a link to what changed since the version they last approved or
 * returned, which is what a reviewer usually wants to read first.
 */
export function ReviewBanner({ versionId }: { versionId: string }) {
  const [last, setLast] = useState<LastReviewed | null>(null);

  useEffect(() => {
    let current = true;
    api<LastReviewed>(`/versions/${versionId}/last-reviewed`)
      .then((loaded) => current && setLast(loaded))
      .catch(() => current && setLast(null));
    return () => {
      current = false;
    };
  }, [versionId]);

  if (!last?.version_id) {
    return null;
  }
  return (
    <p
      className="rounded border border-blue-300 bg-blue-50 p-2 text-sm"
      data-testid="review-banner"
    >
      You last reviewed v{last.number}.{" "}
      <Link
        href={`/documents/compare?before=${last.version_id}&after=${versionId}`}
        className="font-medium underline"
      >
        See what changed since then
      </Link>
    </p>
  );
}
