"use client";

import { useEffect, useState } from "react";

import { api, ApiError, type Comment, type Section } from "@/lib/api";

export type Selection = { start: number; end: number } | null;

type Props = {
  /** The version whose comments are shown: this one, or for a draft the one it came from. */
  versionId: string;
  title: string;
  sections: Section[];
  selectedKey: string | null;
  /** Words selected in the source; comments can be added only when this is set. */
  selection: Selection;
  canComment: boolean;
};

/** Review comments anchored to exact words of a submitted version. */
export function CommentsPanel({
  versionId,
  title,
  sections,
  selectedKey,
  selection,
  canComment,
}: Props) {
  const [comments, setComments] = useState<Comment[]>([]);
  const [text, setText] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let current = true;
    api<Comment[]>(`/versions/${versionId}/comments`)
      .then((loaded) => current && setComments(loaded))
      .catch(() => current && setMessage("Could not load the comments."));
    return () => {
      current = false;
    };
  }, [versionId]);

  async function run(request: () => Promise<Comment>) {
    setBusy(true);
    setMessage("");
    try {
      const saved = await request();
      setComments((all) => [
        ...all.filter((comment) => comment.id !== saved.id),
        saved,
      ]);
      return true;
    } catch (error) {
      setMessage(
        error instanceof ApiError ? error.detail : "Could not reach the API.",
      );
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function add(event: React.FormEvent) {
    event.preventDefault();
    if (!selection || !selectedKey) {
      return;
    }
    const added = await run(() =>
      api<Comment>(`/versions/${versionId}/comments`, {
        method: "POST",
        body: JSON.stringify({ section_key: selectedKey, ...selection, text }),
      }),
    );
    if (added) {
      setText("");
    }
  }

  const sectionTitle = (key: string) =>
    sections.find((section) => section.key === key)?.title ?? "Removed section";

  return (
    <section aria-label={title} className="text-sm">
      <h2 className="font-medium">{title}</h2>
      {message && (
        <p role="alert" className="text-red-700">
          {message}
        </p>
      )}
      {canComment && (
        <form onSubmit={add} className="mt-1 flex flex-col gap-1">
          <label className="flex flex-col text-xs">
            {selection
              ? "Comment on the selected words"
              : "Select words in the source to comment on them"}
            <textarea
              value={text}
              onChange={(event) => setText(event.target.value)}
              disabled={!selection}
              maxLength={2000}
              rows={2}
              className="rounded border px-1 py-0.5 text-sm"
            />
          </label>
          <button
            type="submit"
            disabled={busy || !selection || !text.trim()}
            className="self-start rounded bg-gray-900 px-2 py-0.5 text-xs text-white disabled:opacity-50"
          >
            Add comment
          </button>
        </form>
      )}
      {comments.length === 0 ? (
        <p className="mt-1 text-gray-600">No comments.</p>
      ) : (
        <ul className="mt-2 flex flex-col gap-2" data-testid="comments">
          {comments.map((comment) => (
            <li
              key={comment.id}
              className={`rounded border p-2 ${
                comment.section_key === selectedKey ? "border-gray-900" : ""
              } ${comment.resolved ? "opacity-60" : ""}`}
            >
              <p className="text-xs text-gray-600">
                {sectionTitle(comment.section_key)} · {comment.author_name}
                {comment.resolved && " · resolved"}
              </p>
              <blockquote className="border-l-2 pl-2 text-gray-700 italic">
                {comment.quote}
              </blockquote>
              <p>{comment.text}</p>
              {!comment.resolved && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() =>
                    run(() =>
                      api<Comment>(`/comments/${comment.id}/resolve`, {
                        method: "POST",
                      }),
                    )
                  }
                  className="mt-1 text-xs underline"
                >
                  Mark resolved
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
