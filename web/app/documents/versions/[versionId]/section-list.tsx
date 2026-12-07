"use client";

import { useState } from "react";

import type { Section } from "@/lib/api";

/** One entry of the order sent to the API: keep a section (key) or add one (title). */
export type OrderItem = { key: string } | { title: string };

type Props = {
  sections: Section[];
  selectedKey: string | null;
  editable: boolean;
  busy: boolean;
  onSelect: (key: string) => void;
  onOrder: (items: OrderItem[]) => void;
};

/** The document's sections in order. Authors of a draft can add, move and remove them. */
export function SectionList({
  sections,
  selectedKey,
  editable,
  busy,
  onSelect,
  onOrder,
}: Props) {
  const [newTitle, setNewTitle] = useState("");
  const keys = sections.map((section) => ({ key: section.key }));

  function move(index: number, by: -1 | 1) {
    const order = [...keys];
    [order[index], order[index + by]] = [order[index + by], order[index]];
    onOrder(order);
  }

  function remove(section: Section) {
    if (
      window.confirm(
        `Remove the section "${section.title}"? Its text leaves this draft.`,
      )
    ) {
      onOrder(keys.filter((item) => item.key !== section.key));
    }
  }

  function add(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const title = newTitle.trim();
    if (title) {
      onOrder([...keys, { title }]);
      setNewTitle("");
    }
  }

  return (
    <nav aria-label="Sections" className="flex flex-col gap-2">
      <ol className="space-y-1" data-testid="section-list">
        {sections.map((section, index) => (
          <li key={section.key} className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => onSelect(section.key)}
              aria-current={section.key === selectedKey ? "true" : undefined}
              className={`flex-1 truncate rounded px-2 py-1 text-left text-sm focus-visible:outline-2 ${
                section.key === selectedKey
                  ? "bg-gray-900 text-white"
                  : "hover:bg-gray-100"
              }`}
            >
              {index + 1}. {section.title}
            </button>
            {editable && (
              <>
                <IconButton
                  label={`Move ${section.title} up`}
                  disabled={busy || index === 0}
                  onClick={() => move(index, -1)}
                >
                  ↑
                </IconButton>
                <IconButton
                  label={`Move ${section.title} down`}
                  disabled={busy || index === sections.length - 1}
                  onClick={() => move(index, 1)}
                >
                  ↓
                </IconButton>
                <IconButton
                  label={`Remove ${section.title}`}
                  disabled={busy || sections.length === 1}
                  onClick={() => remove(section)}
                >
                  ×
                </IconButton>
              </>
            )}
          </li>
        ))}
      </ol>
      {editable && (
        <form onSubmit={add} className="flex gap-1">
          <label className="sr-only" htmlFor="new-section-title">
            New section title
          </label>
          <input
            id="new-section-title"
            value={newTitle}
            maxLength={200}
            placeholder="New section title"
            onChange={(event) => setNewTitle(event.target.value)}
            className="min-w-0 flex-1 rounded border px-2 py-1 text-sm"
          />
          <button
            type="submit"
            disabled={busy || !newTitle.trim()}
            className="rounded border px-2 text-sm disabled:opacity-50"
          >
            Add
          </button>
        </form>
      )}
    </nav>
  );
}

function IconButton(props: {
  label: string;
  disabled: boolean;
  onClick: () => void;
  children: string;
}) {
  return (
    <button
      type="button"
      aria-label={props.label}
      title={props.label}
      disabled={props.disabled}
      onClick={props.onClick}
      className="rounded px-1.5 text-sm hover:bg-gray-100 focus-visible:outline-2 disabled:opacity-30"
    >
      {props.children}
    </button>
  );
}
