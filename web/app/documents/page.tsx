"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import {
  api,
  ApiError,
  currentUser,
  type DocumentSummary,
  type User,
  type Version,
} from "@/lib/api";

type LoadState = "loading" | "ready" | "logged-out" | "error";

/** The organization's documents, and a form to create one (authors only). */
export default function DocumentsPage() {
  const router = useRouter();
  const [me, setMe] = useState<User | null>(null);
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [state, setState] = useState<LoadState>("loading");
  const [title, setTitle] = useState("");
  const [documentType, setDocumentType] = useState("tender_response");
  const [message, setMessage] = useState("");
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    async function load() {
      try {
        const user = await currentUser();
        if (!user) {
          setState("logged-out");
          return;
        }
        setMe(user);
        setDocuments(await api<DocumentSummary[]>("/documents"));
        setState("ready");
      } catch {
        setState("error");
      }
    }
    load();
  }, []);

  async function create(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage("");
    setCreating(true);
    try {
      const version = await api<Version>("/documents", {
        method: "POST",
        body: JSON.stringify({ title, document_type: documentType }),
      });
      router.push(`/documents/versions/${version.id}`);
    } catch (error) {
      setMessage(
        error instanceof ApiError
          ? error.detail
          : "Could not create the document.",
      );
      setCreating(false);
    }
  }

  return (
    <main className="mx-auto max-w-3xl px-6 py-12">
      <h1 className="text-2xl font-semibold">Documents</h1>

      {state === "loading" && <p className="mt-8">Loading documents…</p>}
      {state === "error" && (
        <p role="alert" className="mt-8 text-red-700">
          Could not load documents. Check that the API is running.
        </p>
      )}
      {state === "logged-out" && (
        <p className="mt-8">
          You are not logged in.{" "}
          <Link href="/login" className="underline">
            Log in
          </Link>{" "}
          first.
        </p>
      )}

      {state === "ready" && me && (
        <>
          <p className="mt-2 text-sm text-gray-600">
            {me.name} · {me.role} · {me.org_name}
          </p>

          {me.role === "author" && (
            <form
              onSubmit={create}
              className="mt-8 flex flex-wrap items-end gap-3 rounded border p-4"
            >
              <label className="flex flex-1 flex-col text-sm">
                Title
                <input
                  required
                  maxLength={200}
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                  className="mt-1 rounded border px-2 py-1"
                />
              </label>
              <label className="flex flex-col text-sm">
                Type
                <select
                  value={documentType}
                  onChange={(event) => setDocumentType(event.target.value)}
                  className="mt-1 rounded border px-2 py-1"
                >
                  <option value="tender_response">Tender response</option>
                  <option value="proposal">Business proposal</option>
                </select>
              </label>
              <button
                type="submit"
                disabled={creating}
                className="rounded bg-gray-900 px-3 py-1.5 text-white disabled:opacity-50"
              >
                {creating ? "Creating…" : "New document"}
              </button>
              {message && (
                <p role="alert" className="w-full text-sm text-red-700">
                  {message}
                </p>
              )}
            </form>
          )}

          {documents.length === 0 ? (
            <p className="mt-8">No documents yet.</p>
          ) : (
            <ul
              className="mt-8 divide-y rounded border"
              data-testid="document-list"
            >
              {documents.map((document) => (
                <li key={document.id} className="p-4">
                  <p className="font-medium">{document.title}</p>
                  <p className="text-sm text-gray-600">
                    {document.document_type}
                  </p>
                  <ul className="mt-2 flex flex-wrap gap-2">
                    {document.versions.map((version) => (
                      <li key={version.id}>
                        <Link
                          href={`/documents/versions/${version.id}`}
                          className="rounded border px-2 py-0.5 text-sm hover:bg-gray-50"
                        >
                          v{version.number} · {version.state}
                        </Link>
                      </li>
                    ))}
                    {document.versions.length >= 2 && (
                      <li>
                        <Link
                          href={`/documents/compare?before=${document.versions.at(-2)!.id}&after=${document.versions.at(-1)!.id}`}
                          className="rounded px-2 py-0.5 text-sm underline"
                        >
                          Compare the last two
                        </Link>
                      </li>
                    )}
                  </ul>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </main>
  );
}
