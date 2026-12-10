"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { use, useEffect, useState } from "react";

import {
  api,
  ApiError,
  currentUser,
  type Asset,
  type FormatProblem,
  type User,
  type Version,
} from "@/lib/api";

import { CommentsPanel, type Selection } from "./comments-panel";
import { HistoryPanel } from "./history-panel";
import { InputsPanel } from "./inputs-panel";
import { PreviewPane } from "./preview-pane";
import { ReviewBanner } from "./review-banner";
import { SectionList, type OrderItem } from "./section-list";
import { SourceEditor } from "./source-editor";
import { ExportButtons } from "./export-buttons";
import { GeneratePanel } from "./generate-panel";
import { SuggestPanel } from "./suggest-panel";
import { VersionActions } from "./version-actions";

type LoadState = "loading" | "ready" | "logged-out" | "not-found" | "error";

/** The editor for one version: sections, source, preview, history and workflow. */
export function VersionEditor({
  params,
}: {
  params: Promise<{ versionId: string }>;
}) {
  const { versionId } = use(params);
  const router = useRouter();
  const [state, setState] = useState<LoadState>("loading");
  const [me, setMe] = useState<User | null>(null);
  const [version, setVersion] = useState<Version | null>(null);
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [problems, setProblems] = useState<FormatProblem[]>([]);
  const [selection, setSelection] = useState<Selection>(null);
  // Bumped when the open section changes on the server (an accepted suggestion), so the
  // editor reloads its text.
  const [editorRevision, setEditorRevision] = useState(0);

  useEffect(() => {
    async function load() {
      try {
        const user = await currentUser();
        if (!user) {
          setState("logged-out");
          return;
        }
        const loaded = await api<Version>(`/versions/${versionId}`);
        setMe(user);
        setVersion(loaded);
        setSelectedKey(loaded.sections[0]?.key ?? null);
        setText(loaded.sections[0]?.source ?? "");
        setState("ready");
      } catch (error) {
        setState(
          error instanceof ApiError && error.status === 404
            ? "not-found"
            : "error",
        );
      }
    }
    load();
  }, [versionId]);

  if (state !== "ready" || !version || !me) {
    return <LoadMessage state={state} />;
  }

  const editable = version.state === "draft" && version.author_id === me.id;
  const selected =
    version.sections.find((section) => section.key === selectedKey) ?? null;

  /** Runs one change against the API; shows its message or format problems if it fails. */
  async function change(
    request: () => Promise<Version>,
  ): Promise<Version | null> {
    setBusy(true);
    setMessage("");
    setProblems([]);
    try {
      const updated = await request();
      setVersion(updated);
      return updated;
    } catch (error) {
      if (error instanceof ApiError) {
        setMessage(error.detail);
        setProblems(error.problems);
      } else {
        setMessage("Could not reach the API.");
      }
      return null;
    } finally {
      setBusy(false);
    }
  }

  function select(key: string) {
    if (
      dirty &&
      !window.confirm("This section has unsaved changes. Leave them?")
    ) {
      return;
    }
    setSelectedKey(key);
    setText(
      version!.sections.find((section) => section.key === key)?.source ?? "",
    );
    setDirty(false);
    setProblems([]);
    setSelection(null);
  }

  const body = (data: object) => ({
    body: JSON.stringify({ ...data, expected_head: version.head_sha }),
  });

  async function save() {
    const saved = await change(() =>
      api<Version>(`/versions/${version!.id}/sections/${selectedKey}`, {
        method: "PUT",
        ...body({ content: text }),
      }),
    );
    if (saved) {
      setDirty(false);
    }
  }

  async function order(items: OrderItem[]) {
    const updated = await change(() =>
      api<Version>(`/versions/${version!.id}/order`, {
        method: "PUT",
        ...body({ sections: items }),
      }),
    );
    if (
      updated &&
      !updated.sections.some((section) => section.key === selectedKey)
    ) {
      setSelectedKey(updated.sections[0].key);
      setText(updated.sections[0].source);
      setDirty(false);
    }
  }

  async function upload(file: File): Promise<string | null> {
    const form = new FormData();
    form.append("file", file);
    form.append("expected_head", version!.head_sha ?? "");
    let markdown: string | null = null;
    await change(async () => {
      const asset = await api<Asset>(`/versions/${version!.id}/assets`, {
        method: "POST",
        body: form,
      });
      markdown = asset.markdown;
      return asset.version;
    });
    return markdown;
  }

  async function newDraft() {
    const draft = await change(() =>
      api<Version>(`/versions/${version!.id}/new-draft`, { method: "POST" }),
    );
    if (draft) {
      router.push(`/documents/versions/${draft.id}`);
    }
  }

  return (
    <main className="flex min-h-screen flex-col gap-4 p-4">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b pb-3">
        <div>
          <Link href="/documents" className="text-sm text-gray-600 underline">
            Documents
          </Link>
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
        <VersionActions
          version={version}
          me={me}
          dirty={dirty}
          busy={busy}
          onSubmit={() =>
            change(() =>
              api<Version>(`/versions/${version.id}/submit`, {
                method: "POST",
                ...body({}),
              }),
            )
          }
          onDecision={(decision) =>
            change(() =>
              api<Version>(`/versions/${version.id}/decision`, {
                method: "POST",
                body: JSON.stringify({ decision }),
              }),
            )
          }
          onNewDraft={newDraft}
        />
        {/* A new key after a save or a decision drops a link to an older file. */}
        <ExportButtons
          key={`${version.id}-${version.head_sha ?? version.commit_sha}-${version.state}`}
          versionId={version.id}
        />
      </header>

      {me.role === "reviewer" && version.state !== "draft" && (
        <ReviewBanner versionId={version.id} />
      )}

      {(message || problems.length > 0) && (
        <div
          role="alert"
          className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800"
        >
          <p>{message}</p>
          {problems.length > 0 && (
            <ul className="mt-1 list-disc pl-5" data-testid="format-problems">
              {problems.map((problem, index) => (
                <li key={index}>
                  {sectionTitle(version, problem.section)}
                  {problem.message}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="grid flex-1 gap-4 lg:grid-cols-[16rem_1fr_1fr]">
        <aside className="flex flex-col gap-6">
          <GeneratePanel
            version={version}
            editable={editable}
            onGenerated={(updated) => {
              setVersion(updated);
              setSelectedKey(updated.sections[0]?.key ?? null);
              setText(updated.sections[0]?.source ?? "");
              setDirty(false);
            }}
          />
          <SuggestPanel
            key={version.id}
            version={version}
            editable={editable}
            dirty={dirty}
            selectedKey={selectedKey}
            selection={selection}
            onAccepted={(updated, key) => {
              setVersion(updated);
              if (key === selectedKey) {
                setText(
                  updated.sections.find((section) => section.key === key)
                    ?.source ?? "",
                );
                setDirty(false);
                setSelection(null);
                setEditorRevision((revision) => revision + 1);
              }
            }}
          />
          <SectionList
            sections={version.sections}
            selectedKey={selectedKey}
            editable={editable}
            busy={busy}
            onSelect={select}
            onOrder={order}
          />
          <InputsPanel
            version={version}
            editable={editable}
            busy={busy}
            onSupply={async (key, value) =>
              (await change(() =>
                api<Version>(`/versions/${version.id}/inputs/${key}`, {
                  method: "PUT",
                  ...body(value),
                }),
              )) !== null
            }
          />
          {version.state !== "draft" ? (
            <CommentsPanel
              key={version.id}
              versionId={version.id}
              title="Review comments"
              sections={version.sections}
              selectedKey={selectedKey}
              selection={selection}
              canComment
            />
          ) : (
            version.based_on_id && (
              <CommentsPanel
                key={version.based_on_id}
                versionId={version.based_on_id}
                title="Comments on the version this draft came from"
                sections={version.sections}
                selectedKey={selectedKey}
                selection={null}
                canComment={false}
              />
            )
          )}
          <HistoryPanel
            versionId={version.id}
            head={version.head_sha ?? version.commit_sha}
          />
        </aside>

        <section aria-label="Source" className="flex min-h-0 flex-col gap-2">
          {selected && (
            <SourceEditor
              key={`${version.id}:${selected.key}:${editable}:${editorRevision}`}
              initialText={text}
              readOnly={!editable}
              onChange={(value) => {
                setText(value);
                setDirty(true);
              }}
              onUpload={upload}
              onSelect={setSelection}
            />
          )}
          {editable && (
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={save}
                disabled={busy || !dirty}
                className="rounded bg-gray-900 px-3 py-1.5 text-sm text-white disabled:opacity-50"
              >
                {busy ? "Saving…" : "Save section"}
              </button>
              <span className="text-sm text-gray-600">
                {dirty ? "Unsaved changes" : "Saved"}
              </span>
            </div>
          )}
        </section>

        <section className="overflow-auto rounded border p-4">
          <PreviewPane
            versionId={version.id}
            sections={version.sections}
            inputs={version.inputs}
            selectedKey={selectedKey}
            selectedText={text}
          />
        </section>
      </div>
    </main>
  );
}

function sectionTitle(version: Version, key: string | null): string {
  const section = version.sections.find((candidate) => candidate.key === key);
  return section ? `${section.title}: ` : "";
}

function LoadMessage({ state }: { state: LoadState }) {
  const text: Record<LoadState, React.ReactNode> = {
    loading: "Loading…",
    ready: "Loading…",
    "logged-out": (
      <>
        You are not logged in.{" "}
        <Link href="/login" className="underline">
          Log in
        </Link>{" "}
        first.
      </>
    ),
    "not-found":
      "This version doesn't exist, or it belongs to another organization.",
    error: "Could not load this version. Check that the API is running.",
  };
  return (
    <p role={state === "error" ? "alert" : undefined} className="p-6">
      {text[state]}
    </p>
  );
}
