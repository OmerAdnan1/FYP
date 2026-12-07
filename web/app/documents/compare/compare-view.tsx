"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import {
  api,
  ApiError,
  type Comparison,
  type DocumentSummary,
  type SectionChange,
} from "@/lib/api";
import { wordDiff } from "@/lib/word-diff";

import {
  GapChanges,
  InputChanges,
  PictureChanges,
  TableChanges,
  ValueChanges,
} from "./change-details";

type Loaded = { comparison: Comparison; document: DocumentSummary | null };

/** Loads the comparison named in the URL and shows it, with pickers for other versions. */
export function CompareView() {
  const params = useSearchParams();
  const router = useRouter();
  const before = params.get("before");
  const after = params.get("after");
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!before || !after) {
      return;
    }
    async function load() {
      setMessage("");
      try {
        const [comparison, documents] = await Promise.all([
          api<Comparison>(`/versions/${before}/compare/${after}`),
          api<DocumentSummary[]>("/documents"),
        ]);
        // The pickers list the versions of the document being compared.
        const document =
          documents.find((d) => d.versions.some((v) => v.id === after)) ?? null;
        setLoaded({ comparison, document });
      } catch (error) {
        setLoaded(null);
        setMessage(
          error instanceof ApiError
            ? error.status === 401
              ? "You are not logged in."
              : error.status === 404
                ? "One of these versions doesn't exist, or belongs to another organization."
                : error.detail
            : "Could not load the comparison. Check that the API is running.",
        );
      }
    }
    load();
  }, [before, after]);

  if (!before || !after) {
    return <p className="p-6">Choose two versions to compare.</p>;
  }
  if (message) {
    return (
      <p role="alert" className="p-6">
        {message}{" "}
        <Link href="/documents" className="underline">
          Documents
        </Link>
      </p>
    );
  }
  if (!loaded) {
    return <p className="p-6">Loading…</p>;
  }

  const { comparison, document } = loaded;
  const choose = (side: "before" | "after", id: string) => {
    const next = { before, after, [side]: id };
    router.replace(
      `/documents/compare?before=${next.before}&after=${next.after}`,
    );
  };

  return (
    <main className="mx-auto flex max-w-5xl flex-col gap-4 p-4">
      <header className="flex flex-col gap-2 border-b pb-3">
        <Link href="/documents" className="text-sm text-gray-600 underline">
          Documents
        </Link>
        <h1 className="text-xl font-semibold">
          Compare{document ? `: ${document.title}` : ""}
        </h1>
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <VersionPicker
            label="From"
            current={comparison.before}
            document={document}
            onChoose={(id) => choose("before", id)}
          />
          <span aria-hidden="true">→</span>
          <VersionPicker
            label="To"
            current={comparison.after}
            document={document}
            onChoose={(id) => choose("after", id)}
          />
        </div>
        <Summary sections={comparison.sections} />
      </header>

      <ol className="flex flex-col gap-3" data-testid="section-changes">
        {comparison.sections.map((section) => (
          <SectionCard
            key={section.key}
            section={section}
            comparison={comparison}
          />
        ))}
      </ol>

      <InputChanges inputs={comparison.inputs} />
    </main>
  );
}

function VersionPicker({
  label,
  current,
  document,
  onChoose,
}: {
  label: string;
  current: Comparison["before"];
  document: DocumentSummary | null;
  onChoose: (id: string) => void;
}) {
  const versions = document?.versions ?? [
    { id: current.id, number: current.number, state: current.state },
  ];
  return (
    <label className="flex items-center gap-1">
      {label}
      <select
        value={current.id}
        onChange={(event) => onChoose(event.target.value)}
        className="rounded border px-2 py-1"
      >
        {versions.map((version) => (
          <option key={version.id} value={version.id}>
            v{version.number} · {version.state}
          </option>
        ))}
      </select>
      <span className="font-mono text-xs text-gray-500">
        {current.sha.slice(0, 7)}
      </span>
    </label>
  );
}

function Summary({ sections }: { sections: SectionChange[] }) {
  const count = (test: (s: SectionChange) => boolean) =>
    sections.filter(test).length;
  const parts = [
    [count((s) => s.status === "added"), "added"],
    [count((s) => s.status === "removed"), "removed"],
    [count((s) => s.status === "edited"), "edited"],
    [count((s) => s.moved), "moved"],
    [count((s) => s.renamed), "renamed"],
    [sections.reduce((n, s) => n + s.values.length, 0), "values changed"],
  ].filter(([n]) => n !== 0);
  return (
    <p className="text-sm text-gray-700" data-testid="compare-summary">
      {parts.length === 0
        ? "No changes between these versions."
        : parts.map(([n, what]) => `${n} ${what}`).join(" · ")}
    </p>
  );
}

const BADGE_STYLES: Record<string, string> = {
  Added: "border-green-700 text-green-800",
  Removed: "border-red-700 text-red-800",
  Edited: "border-amber-700 text-amber-800",
  Moved: "border-blue-700 text-blue-800",
  Renamed: "border-purple-700 text-purple-800",
};

function SectionCard({
  section,
  comparison,
}: {
  section: SectionChange;
  comparison: Comparison;
}) {
  const badges = [
    section.status === "added" && "Added",
    section.status === "removed" && "Removed",
    section.status === "edited" && "Edited",
    section.moved && "Moved",
    section.renamed && "Renamed",
  ].filter((badge): badge is string => Boolean(badge));
  const title = section.title_after ?? section.title_before ?? section.key;

  return (
    <li className="rounded border p-3">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="font-medium">{title}</h2>
        {badges.map((badge) => (
          <span
            key={badge}
            className={`rounded border px-1.5 text-xs ${BADGE_STYLES[badge]}`}
          >
            {badge}
          </span>
        ))}
        {section.status === "unchanged" && (
          <span className="text-xs text-gray-500">No text changes</span>
        )}
      </div>
      {section.renamed && (
        <p className="mt-1 text-sm text-gray-700">
          Was “{section.title_before}”
        </p>
      )}
      <ValueChanges values={section.values} />
      <TableChanges tables={section.tables} />
      <PictureChanges pictures={section.pictures} comparison={comparison} />
      <GapChanges section={section} />
      {section.status !== "unchanged" && (
        <TextChanges
          before={section.before ?? ""}
          after={section.after ?? ""}
        />
      )}
    </li>
  );
}

/** The section's Markdown with removed words struck through and added words underlined. */
function TextChanges({ before, after }: { before: string; after: string }) {
  return (
    <pre className="mt-2 overflow-x-auto rounded bg-gray-50 p-2 font-mono text-sm whitespace-pre-wrap">
      {wordDiff(before, after).map((piece, index) =>
        piece.kind === "added" ? (
          <ins key={index} className="bg-green-100 text-green-900">
            {piece.text}
          </ins>
        ) : piece.kind === "removed" ? (
          <del key={index} className="bg-red-100 text-red-900">
            {piece.text}
          </del>
        ) : (
          <span key={index}>{piece.text}</span>
        ),
      )}
    </pre>
  );
}
