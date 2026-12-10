"use client";

import { useEffect, useState } from "react";

import { api, ApiError, type Version } from "@/lib/api";
import { type Job, jobErrorMessage, waitForJob } from "@/lib/jobs";
import {
  claimSummary,
  problemMessage,
  type Suggestion,
  type SuggestScope,
  targetsFor,
} from "@/lib/suggestions";
import { wordDiff } from "@/lib/word-diff";

import type { Selection } from "./comments-panel";

type Asked = { job: Job; request_id: string };
type Accepted = { suggestion: Suggestion; head_sha: string };

const SCOPES: { value: SuggestScope; label: string }[] = [
  { value: "selection", label: "Selected text" },
  { value: "section", label: "This section" },
  { value: "document", label: "Whole document" },
];

/**
 * Suggestions (M10): the author asks for a change in their own words; the system proposes
 * new text, checked like generated text (claims, numbers, format); the author accepts or
 * rejects each proposal. Nothing in the document changes until they press Accept (rule 9).
 * The background worker (`python -m app.jobs.worker`) must be running.
 */
export function SuggestPanel({
  version,
  editable,
  dirty,
  selectedKey,
  selection,
  onAccepted,
}: {
  version: Version;
  editable: boolean;
  dirty: boolean;
  selectedKey: string | null;
  selection: Selection;
  onAccepted: (updated: Version, sectionKey: string) => void;
}) {
  const [instruction, setInstruction] = useState("");
  const [scope, setScope] = useState<SuggestScope>("selection");
  // Sections the author unticked; every other section, including ones added later, is in.
  const [unticked, setUnticked] = useState<string[]>([]);
  const [running, setRunning] = useState(false);
  const [deciding, setDeciding] = useState<string | null>(null);
  const [status, setStatus] = useState("");
  const [proposals, setProposals] = useState<Suggestion[]>([]);

  // Open proposals stay until the author decides, across visits.
  const openOnly = (all: Suggestion[]) =>
    all.filter((item) => item.state === "ready");

  async function reload() {
    setProposals(
      openOnly(await api<Suggestion[]>(`/versions/${version.id}/suggestions`)),
    );
  }

  useEffect(() => {
    let current = true;
    api<Suggestion[]>(`/versions/${version.id}/suggestions`)
      .then((all) => current && setProposals(openOnly(all)))
      .catch(() => current && setProposals([]));
    return () => {
      current = false;
    };
  }, [version.id]);

  if (!editable) {
    return null;
  }

  const ticked = version.sections
    .map((section) => section.key)
    .filter((key) => !unticked.includes(key));
  const targets = targetsFor(
    scope,
    selectedKey,
    selection,
    ticked,
    version.sections.find((section) => section.key === selectedKey)?.source,
  );
  const titleOf = (key: string) =>
    version.sections.find((section) => section.key === key)?.title ?? key;

  async function ask(event: React.FormEvent) {
    event.preventDefault();
    if (!targets) {
      return;
    }
    setRunning(true);
    setStatus("Writing a proposal… this can take a minute.");
    try {
      const asked = await api<Asked>(`/versions/${version.id}/suggestions`, {
        method: "POST",
        body: JSON.stringify({
          instruction,
          head_sha: version.head_sha,
          targets,
        }),
      });
      const job = await waitForJob(() => api<Job>(`/jobs/${asked.job.id}`), {
        timeoutMs: 10 * 60_000,
      });
      if (job.state !== "succeeded") {
        setStatus(jobErrorMessage(job.error_code));
        return;
      }
      const made = await api<Suggestion[]>(
        `/versions/${version.id}/suggestions?request_id=${asked.request_id}`,
      );
      const problems = made
        .filter((item) => item.state !== "ready")
        .map(
          (item) =>
            `${titleOf(item.section_key)}: ${problemMessage(item.state, item.failure_code)}`,
        );
      await reload();
      setStatus(
        problems.length > 0
          ? problems.join(" ")
          : "Review each proposal, then accept or reject it.",
      );
    } catch (error) {
      setStatus(
        error instanceof ApiError
          ? error.detail
          : "Could not ask for a change.",
      );
    } finally {
      setRunning(false);
    }
  }

  async function decide(item: Suggestion, decision: "accept" | "reject") {
    setDeciding(item.id);
    try {
      if (decision === "accept") {
        await api<Accepted>(`/suggestions/${item.id}/accept`, {
          method: "POST",
        });
        onAccepted(
          await api<Version>(`/versions/${version.id}`),
          item.section_key,
        );
        setStatus(`Accepted the change to ${titleOf(item.section_key)}.`);
      } else {
        await api<Suggestion>(`/suggestions/${item.id}/reject`, {
          method: "POST",
        });
        setStatus(`Rejected the change to ${titleOf(item.section_key)}.`);
      }
    } catch (error) {
      setStatus(
        error instanceof ApiError
          ? error.detail
          : "Could not save the decision.",
      );
    } finally {
      setDeciding(null);
      await reload().catch(() => undefined);
    }
  }

  return (
    <section aria-labelledby="suggest-heading" className="flex flex-col gap-2">
      <h2 id="suggest-heading" className="font-semibold">
        Ask for a change
      </h2>
      <form onSubmit={ask} className="flex flex-col gap-2">
        <label htmlFor="suggest-instruction" className="text-sm">
          What should change?
        </label>
        <textarea
          id="suggest-instruction"
          value={instruction}
          onChange={(event) => setInstruction(event.target.value)}
          maxLength={1000}
          rows={3}
          placeholder="For example: make this more formal"
          className="rounded border p-2 text-sm"
        />
        <fieldset className="flex flex-col gap-1 text-sm">
          <legend className="mb-1">Apply to</legend>
          {SCOPES.map((option) => (
            <label key={option.value} className="flex items-center gap-2">
              <input
                type="radio"
                name="suggest-scope"
                value={option.value}
                checked={scope === option.value}
                onChange={() => setScope(option.value)}
              />
              {option.label}
            </label>
          ))}
        </fieldset>
        {scope === "document" && (
          <fieldset className="flex flex-col gap-1 pl-4 text-sm">
            <legend className="sr-only">Sections to change</legend>
            {version.sections.map((section) => (
              <label key={section.key} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={ticked.includes(section.key)}
                  onChange={(event) =>
                    setUnticked((keys) =>
                      event.target.checked
                        ? keys.filter((key) => key !== section.key)
                        : [...keys, section.key],
                    )
                  }
                />
                {section.title}
              </label>
            ))}
            <p className="text-gray-600">
              {ticked.length} section{ticked.length === 1 ? "" : "s"} will be
              rewritten.
            </p>
          </fieldset>
        )}
        {dirty && (
          <p className="text-sm text-gray-600">Save the section first.</p>
        )}
        {scope === "selection" && !targets && (
          <p className="text-sm text-gray-600">
            Select some text in the editor.
          </p>
        )}
        <button
          type="submit"
          disabled={running || dirty || !targets || !instruction.trim()}
          className="rounded bg-gray-900 px-3 py-1.5 text-sm text-white focus-visible:outline-2 disabled:opacity-50"
        >
          {running ? "Asking…" : "Suggest a change"}
        </button>
      </form>
      <p role="status" aria-live="polite" className="text-sm text-gray-600">
        {status}
      </p>
      {proposals.length > 0 && (
        <ul className="flex flex-col gap-3" data-testid="suggestions">
          {proposals.map((item) => (
            <li key={item.id} className="rounded border p-2 text-sm">
              <p className="font-medium">
                {titleOf(item.section_key)} ·{" "}
                {item.scope === "passage" ? "selected text" : "whole section"}
              </p>
              <p className="text-gray-600">“{item.instruction}”</p>
              <p className="mt-1 text-gray-600">Proposed text:</p>
              <p
                className="whitespace-pre-wrap rounded bg-green-50 p-1"
                data-testid="proposed-text"
              >
                {item.proposed}
              </p>
              <details className="mt-1">
                <summary className="cursor-pointer text-gray-600">
                  Show word changes
                </summary>
                <p className="whitespace-pre-wrap">
                  {wordDiff(item.original, item.proposed ?? "").map(
                    (piece, index) =>
                      piece.kind === "added" ? (
                        <ins
                          key={index}
                          className="bg-green-100 text-green-900"
                        >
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
                </p>
              </details>
              <p className="mt-1 text-gray-600">{claimSummary(item.claims)}</p>
              <div className="mt-2 flex gap-2">
                <button
                  type="button"
                  onClick={() => decide(item, "accept")}
                  disabled={dirty || deciding !== null}
                  className="rounded bg-gray-900 px-2 py-1 text-white disabled:opacity-50"
                >
                  Accept
                </button>
                <button
                  type="button"
                  onClick={() => decide(item, "reject")}
                  disabled={deciding !== null}
                  className="rounded border px-2 py-1 disabled:opacity-50"
                >
                  Reject
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
