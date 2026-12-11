"use client";

import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import { toStructure, type ApiStructure } from "@/lib/projects/source";
import type { RequirementGroup } from "@/lib/projects/types";

type Structure = ReturnType<typeof toStructure>;
type Props = {
  projectId: string;
  current: Structure;
  groups: RequirementGroup[];
  canEdit: boolean;
  onSaved: () => void;
};
const topics = [
  "format",
  "font",
  "page_limit",
  "file",
  "copies",
  "language",
  "delivery",
  "signature",
  "other",
];

export function StructureEditor({
  projectId,
  current,
  groups,
  canEdit,
  onSaved,
}: Props) {
  const path = `/documents/${encodeURIComponent(projectId)}/response-structure`;
  const [editing, setEditing] = useState(false);
  const [sections, setSections] = useState(current.sections);
  const [rules, setRules] = useState(current.rules);
  const [original, setOriginal] = useState<Structure | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function showOriginal() {
    if (original) {
      setOriginal(null);
      return;
    }
    setBusy(true);
    setError("");
    try {
      setOriginal(
        toStructure(await api<ApiStructure>(path + "?view=original")),
      );
    } catch {
      setError("Could not load the original response structure.");
    } finally {
      setBusy(false);
    }
  }
  async function save() {
    setBusy(true);
    setError("");
    try {
      await api(path, {
        method: "PUT",
        body: JSON.stringify({
          expected_head: current.head,
          sections: sections.map((s) => ({
            id: s.id,
            title: s.title,
            kind: s.kind,
            parent_id: s.parentId,
            group_ids: s.groupIds,
          })),
          rules,
        }),
      });
      setEditing(false);
      onSaved();
    } catch (problem) {
      setError(
        problem instanceof ApiError
          ? problem.detail
          : "Could not save the response structure.",
      );
    } finally {
      setBusy(false);
    }
  }
  function move(i: number, step: number) {
    const next = [...sections];
    [next[i], next[i + step]] = [next[i + step], next[i]];
    setSections(next);
  }
  function update(id: string, changes: Partial<Structure["sections"][number]>) {
    setSections(sections.map((s) => (s.id === id ? { ...s, ...changes } : s)));
  }
  return (
    <div className="space-y-3">
      {current.revision > 0 && (
        <button type="button" disabled={busy} onClick={showOriginal}>
          {original ? "Hide original structure" : "Show original structure"}
        </button>
      )}
      {original && (
        <section aria-label="Original response structure">
          <h3>Original response structure</h3>
          <ol>
            {original.sections.map((s) => (
              <li key={s.id}>
                {s.title}
                {s.pageLimit && ` (maximum ${s.pageLimit} pages)`}
              </li>
            ))}
          </ol>
          <ul>
            {original.rules.map((r) => (
              <li key={r.id}>{r.text}</li>
            ))}
          </ul>
        </section>
      )}
      {!editing && canEdit && (
        <button
          type="button"
          onClick={() => {
            setSections(current.sections);
            setRules(current.rules);
            setError("");
            setEditing(true);
          }}
        >
          Edit response structure
        </button>
      )}
      {editing && (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void save();
          }}
        >
          <fieldset disabled={busy} className="space-y-4">
            <legend>Edit response structure</legend>
            {sections.map((s, i) => (
              <fieldset key={s.id} className="space-x-2 rounded border p-2">
                <legend>Section {i + 1}</legend>
                <label>
                  Title{" "}
                  <input
                    required
                    value={s.title}
                    onChange={(e) => update(s.id, { title: e.target.value })}
                  />
                </label>
                <label>
                  Kind{" "}
                  <select
                    value={s.kind}
                    onChange={(e) => update(s.id, { kind: e.target.value })}
                  >
                    {["section", "form", "annex", "artifact"].map((k) => (
                      <option key={k}>{k}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Parent{" "}
                  <select
                    value={s.parentId ?? ""}
                    onChange={(e) =>
                      update(s.id, { parentId: e.target.value || null })
                    }
                  >
                    <option value="">Top level</option>
                    {sections.slice(0, i).map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.title}
                      </option>
                    ))}
                  </select>
                </label>
                <button type="button" disabled={!i} onClick={() => move(i, -1)}>
                  Move up
                </button>
                <button
                  type="button"
                  disabled={i === sections.length - 1}
                  onClick={() => move(i, 1)}
                >
                  Move down
                </button>
                <button
                  type="button"
                  onClick={() =>
                    setSections(
                      sections
                        .filter((p) => p.id !== s.id)
                        .map((p) =>
                          p.parentId === s.id
                            ? { ...p, parentId: s.parentId }
                            : p,
                        ),
                    )
                  }
                >
                  Remove section
                </button>
              </fieldset>
            ))}
            <button
              type="button"
              onClick={() =>
                setSections([
                  ...sections,
                  {
                    id: crypto.randomUUID(),
                    title: "",
                    kind: "section",
                    parentId: null,
                    pageLimit: null,
                    source: null,
                    groupIds: [],
                  },
                ])
              }
            >
              Add section
            </button>
            <fieldset>
              <legend>Requirement groups</legend>
              {groups.map((g) => (
                <label key={g.id} className="block">
                  {g.name}{" "}
                  <select
                    value={
                      sections.find((s) => s.groupIds.includes(g.id))?.id ?? ""
                    }
                    onChange={(e) =>
                      setSections(
                        sections.map((s) => ({
                          ...s,
                          groupIds: [
                            ...s.groupIds.filter((id) => id !== g.id),
                            ...(s.id === e.target.value ? [g.id] : []),
                          ],
                        })),
                      )
                    }
                  >
                    <option value="">Unassigned</option>
                    {sections.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.title}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
            </fieldset>
            <fieldset>
              <legend>Submission rules</legend>
              {rules.map((r, i) => (
                <div key={r.id}>
                  <label>
                    Rule {i + 1}{" "}
                    <input
                      required
                      value={r.text}
                      onChange={(e) =>
                        setRules(
                          rules.map((v) =>
                            v.id === r.id ? { ...v, text: e.target.value } : v,
                          ),
                        )
                      }
                    />
                  </label>
                  <label>
                    Topic{" "}
                    <select
                      value={r.topic}
                      onChange={(e) =>
                        setRules(
                          rules.map((v) =>
                            v.id === r.id ? { ...v, topic: e.target.value } : v,
                          ),
                        )
                      }
                    >
                      {topics.map((t) => (
                        <option key={t}>{t}</option>
                      ))}
                    </select>
                  </label>
                  <button
                    type="button"
                    onClick={() => setRules(rules.filter((v) => v.id !== r.id))}
                  >
                    Remove rule
                  </button>
                </div>
              ))}
              <button
                type="button"
                onClick={() =>
                  setRules([
                    ...rules,
                    { id: crypto.randomUUID(), text: "", topic: "other" },
                  ])
                }
              >
                Add rule
              </button>
            </fieldset>
            <button type="submit">Save response structure</button>
            <button
              type="button"
              onClick={() => {
                setEditing(false);
                setError("");
              }}
            >
              Cancel
            </button>
          </fieldset>
        </form>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
