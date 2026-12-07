"use client";

import { markdown } from "@codemirror/lang-markdown";
import { EditorSelection, EditorState } from "@codemirror/state";
import { EditorView } from "@codemirror/view";
import { basicSetup } from "codemirror";
import { useEffect, useRef, useState } from "react";

import { tsvToMarkdownTable } from "@/lib/markdown-table";

type Props = {
  initialText: string; // read once: give the component a new `key` to load another section
  readOnly: boolean;
  onChange: (text: string) => void;
  /** Uploads a picture and returns the Markdown that shows it, or null on failure. */
  onUpload: (file: File) => Promise<string | null>;
  /** The selected range (positions in the text), or null when nothing is selected. */
  onSelect?: (range: { start: number; end: number } | null) => void;
};

const TABLE_SKELETON =
  "\n| Column | Column |\n| --- | --- |\n| Cell | Cell |\n\n: Caption {#tbl-name}\n";
const INPUT_KEY = /^[a-z][a-z0-9_]{0,63}$/;

const TOOLS: [string, (editor: EditorView) => void][] = [
  ["Heading", (editor) => insert(editor, "\n## ")],
  ["Bold", (editor) => wrap(editor, "**")],
  ["Italic", (editor) => wrap(editor, "*")],
  ["Table", (editor) => insert(editor, TABLE_SKELETON)],
  ["Gap", (editor) => insert(editor, '{{< gap "What is missing" >}}')],
  ["Input", addInput],
];

/** CodeMirror on one section's Markdown source, with a small toolbar. */
export function SourceEditor({
  initialText,
  readOnly,
  onChange,
  onUpload,
  onSelect,
}: Props) {
  const host = useRef<HTMLDivElement>(null);
  const view = useRef<EditorView | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const initial = useRef({ initialText, readOnly });
  const onChangeRef = useRef(onChange);
  const onSelectRef = useRef(onSelect);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    onChangeRef.current = onChange;
    onSelectRef.current = onSelect;
  }, [onChange, onSelect]);

  useEffect(() => {
    const { initialText: doc, readOnly: locked } = initial.current;
    const editor = new EditorView({
      parent: host.current!,
      state: EditorState.create({
        doc,
        extensions: [
          basicSetup,
          markdown(),
          EditorView.lineWrapping,
          EditorState.readOnly.of(locked),
          EditorView.contentAttributes.of({
            "aria-label": "Section source (Markdown)",
          }),
          EditorView.updateListener.of((update) => {
            if (update.docChanged) {
              onChangeRef.current(update.state.doc.toString());
            }
            if (update.selectionSet) {
              // CodeMirror counts positions like JavaScript strings (UTF-16), as the API does.
              const { from, to } = update.state.selection.main;
              onSelectRef.current?.(
                from < to ? { start: from, end: to } : null,
              );
            }
          }),
          EditorView.domEventHandlers({
            paste(event, target) {
              if (target.state.readOnly) {
                return false; // read-only text can be selected, never changed
              }
              const table = tsvToMarkdownTable(
                event.clipboardData?.getData("text/plain") ?? "",
              );
              if (!table) {
                return false;
              }
              event.preventDefault();
              insert(target, table);
              return true;
            },
          }),
        ],
      }),
    });
    view.current = editor;
    return () => editor.destroy();
  }, []);

  async function upload(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = ""; // so choosing the same file again still fires
    if (!file || !view.current) {
      return;
    }
    setUploading(true);
    const markdownLine = await onUpload(file);
    setUploading(false);
    if (markdownLine && view.current) {
      insert(view.current, `\n${markdownLine}\n`);
    }
  }

  function applyTool(tool: (editor: EditorView) => void) {
    if (view.current) {
      tool(view.current);
    }
  }

  return (
    <div className="flex min-h-0 flex-col rounded border">
      {!readOnly && (
        <div
          role="toolbar"
          aria-label="Formatting"
          className="flex flex-wrap gap-1 border-b p-1"
        >
          {TOOLS.map(([label, tool]) => (
            <button
              key={label}
              type="button"
              onClick={() => applyTool(tool)}
              className="rounded px-2 py-0.5 text-sm hover:bg-gray-100 focus-visible:outline-2"
            >
              {label}
            </button>
          ))}
          <button
            type="button"
            onClick={() => fileInput.current?.click()}
            disabled={uploading}
            className="rounded px-2 py-0.5 text-sm hover:bg-gray-100 focus-visible:outline-2 disabled:opacity-50"
          >
            {uploading ? "Uploading…" : "Picture"}
          </button>
          <input
            ref={fileInput}
            type="file"
            accept="image/png,image/jpeg,image/gif"
            onChange={upload}
            className="hidden"
            aria-label="Upload a picture"
          />
        </div>
      )}
      <div
        ref={host}
        className="min-h-64 flex-1 overflow-auto text-sm"
        data-testid="source-editor"
      />
    </div>
  );
}

function insert(view: EditorView, text: string) {
  view.dispatch(view.state.replaceSelection(text));
  view.focus();
}

function wrap(view: EditorView, marker: string) {
  view.dispatch(
    view.state.changeByRange((range) => ({
      changes: [
        { from: range.from, insert: marker },
        { from: range.to, insert: marker },
      ],
      range: EditorSelection.range(
        range.from + marker.length,
        range.to + marker.length,
      ),
    })),
  );
  view.focus();
}

function addInput(view: EditorView) {
  const key = window.prompt("Input name (lowercase, e.g. price_per_seat)");
  if (key && INPUT_KEY.test(key)) {
    insert(view, `{{< input ${key} >}}`);
  }
}
