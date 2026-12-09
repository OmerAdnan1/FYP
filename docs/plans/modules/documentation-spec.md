# Quorum document system: plan (Quarto + Git)

**5 Dec 2026. Approved direction (ali).** This is the current plan for how Quorum stores, versions, edits and renders the documents it generates. It replaces `version-control-build-plan.md` and narrows `document-versioning-general-plan.md`. Comparing *outside* documents stays a later option.

**Decisions this plan follows (ali, 5 Dec):**
- Documents change only inside Quorum (no round trip through Word).
- Only Quorum's own generated documents are versioned for now.
- It must handle everything a professional document needs, so it has to be versatile.
- Export to Word and PDF.
- **Connect existing tools well; don't build editors or layout engines.** Quorum's own value is AI generation grounded in company knowledge.
- **Everything free.** The one cost is AI model calls (section 12).

---

## 1. The idea in one picture

```mermaid
flowchart LR
  MEM[(Memory:<br/>company knowledge)] --> GEN[AI section writer<br/>Quorum code]
  GEN -->|Quarto Markdown<br/>+ claims JSON| LINT[Format check<br/>Quorum code]
  LINT --> GIT[(Git repo per document<br/>source + assets)]
  ED[Editor + preview<br/>CodeMirror, free] <--> GIT
  GIT --> DIFF[Compare<br/>Git diff + jsdiff]
  GIT -->|tag v3| REN[Render<br/>Quarto CLI]
  TPL[(Company templates:<br/>reference.docx, Typst,<br/>_brand.yml)] --> REN
  REN --> DOCX[/Word/]
  REN --> PDF[/PDF via Typst/]
```

**What Quorum builds:** the AI section writer, the format check, the version workflow and the glue. **What it reuses:** Quarto and Pandoc (format and rendering), Typst (PDF, bundled inside Quarto), Git through pygit2 (history), CodeMirror (editor), jsdiff (word highlights), Vega-Lite (charts).

---

## 2. Tools (all free)

| Job | Tool | Licence | Notes |
|---|---|---|---|
| Document format + rendering | **Quarto CLI** (includes Pandoc and the Typst CLI) | MIT (Pandoc GPL-2, Typst Apache-2.0) | One `quarto render` gives DOCX and PDF; no separate Typst install |
| Word styling | `reference.docx` per company | — | Quarto copies styles (fonts, headings, tables, headers and footers) from it |
| PDF styling | Quarto **Typst custom format** per company | — | Typst templates are short and readable; LaTeX is a later fallback if a template needs it |
| Brand (colours, logos, fonts) | Quarto **`_brand.yml`** | — | One file feeds both outputs |
| Git from Python | **pygit2** | GPL-2 with linking exception | Bare repos, no `git` install needed |
| Workflow states | **python-statemachine** | MIT | Report Fig 4.1 |
| Editor | **CodeMirror 6** (Markdown mode) | MIT | Edits the source exactly, so Quarto syntax is never damaged. **Milkdown** (MIT, WYSIWYG) is an optional later upgrade, once it's tested to keep Quarto syntax intact |
| Fast live preview | **markdown-it** (browser) | MIT | Instant rough preview; the exact preview comes from Quarto (section 8) |
| Word-level highlights | **jsdiff** | BSD | Compare screen |
| Charts | **Vega-Lite** spec → PNG/SVG with **vl-convert** | BSD-3 | The AI writes data + a chart spec, never code |
| Markdown parsing for checks | **Pandoc JSON AST** (`pandoc -t json`, bundled) | GPL-2 | Same parser Quarto uses, so the check matches the output |

Paid features to avoid: Tiptap Pro and Cloud (version history, collaboration), the Typst web app's paid plans, and Quarto Pub private hosting. None are needed.

---

## 3. What a document looks like

Each document is one Git repo:

```
document.qmd            # front matter + section order (includes)
sections/
  s-4f1c.qmd            # one file per section (key = stable id)
  s-9a07.qmd
claims/
  s-4f1c.json           # claims, states, evidence refs for that section
assets/
  img-3b9e…png          # pictures and charts, named by content hash
  chart-71ac….vl.json   # chart spec (rendered to chart-71ac….png)
data/
  inputs.json           # attributed inputs (price etc.) with source notes
_quarto.yml             # points to the company template and brand
```

**`document.qmd`**
```markdown
---
title: "Response to Beta RFP 2026-14"
subtitle: "Onboarding services"
author: "Alpha Ltd"
date: last-modified
quorum:
  document_type: tender_response
  template: alpha-tender@v2
  status: draft            # the template prints a DRAFT watermark when not approved
toc: true
number-sections: true
---

{{< include sections/s-4f1c.qmd >}}

{{< include sections/s-9a07.qmd >}}
```

**`sections/s-4f1c.qmd`**
```markdown
## Onboarding timeline {#sec-onboarding}

Alpha completes onboarding within six weeks of contract signature
(@tbl-plan).

| Phase | Weeks | Owner |
|-------|------:|-------|
| Setup | 2 | Alpha |
| Training | 4 | Alpha + Beta |

: Onboarding plan {#tbl-plan}

![Delivery approach](../assets/img-3b9e1c.png){#fig-approach width=80%}

Price per seat: {{< input price_per_seat >}}

{{< gap "ISO 27001 certificate not found in company memory" >}}
```

**What this gives you for "everything a professional document needs":** numbered sections, a table of contents, tables with captions, figures, cross-references (`@tbl-plan`, `@fig-approach`, `@sec-onboarding`), footnotes, citations (BibTeX/CSL), equations, callout boxes, page breaks, appendices, multi-column layout in PDF, headers and footers, title pages and brand from templates.

**Two custom shortcodes** (small Quarto Lua extensions, Quorum code):
- `{{< gap "…" >}}` prints a highlighted "MISSING: …" box in Word and PDF. A document with gaps can't be approved.
- `{{< input key >}}` prints the supplied value from `data/inputs.json` with its source note, or a highlighted "INPUT NEEDED" if empty.

---

## 4. The Quorum Markdown profile (the format contract)

The AI and the editor may only produce an **allowed subset** of Quarto Markdown. That keeps documents safe, consistent and diffable.

| Allowed | Not allowed (rejected by the format check) |
|---|---|
| Headings `##`–`####` with `{#sec-…}` ids, paragraphs, lists, bold/italic, links | Code cells (```` ```{python} ````), so nothing ever executes |
| Pipe tables and grid tables with captions and `{#tbl-…}` | Raw blocks (`{=latex}`, `{=typst}`, `{=html}`, `{=openxml}`), which could inject layout or scripts |
| Figures from `assets/` only, with `{#fig-…}` | Images from URLs or outside `assets/` |
| Footnotes, citations, equations, callouts, `{{< pagebreak >}}` | Any shortcode other than `include`, `pagebreak`, `gap`, `input` |
| `gap` and `input` shortcodes | Front matter changes outside `title`, `subtitle`, `toc` (others are set by Quorum) |

**The format check** (`engine/format_check.py`, Quorum code): parse with `pandoc -t json`, walk the AST, reject anything not allowed, check that every cross-reference points to an existing id, every image exists in `assets/`, and every claim id in `claims/*.json` matches a sentence that still exists. It runs on every AI output and every save. This also enforces report rule G-15 (document text is data, never instructions or code).

---

## 5. Version control (Git + PostgreSQL)

Same design as the Git plan, now with this file layout:
- **One bare repo per document:** `REPO_ROOT/{org_id}/{document_id}.git`, accessed only through `git_store.py` (pygit2).
- **Draft:** branch `draft`, one commit per save. Commit messages are generated (`edit: Onboarding timeline`, `ai: drafted 6 sections`, `suggestion accepted: s-42`), and the Quorum user is the author.
- **Submit:** tag `v{N}` on the draft head, delete the `draft` branch. The commit SHA is the content fingerprint printed on exports.
- **Edit a returned or approved version:** create a new `draft` branch from tag `vN`. That's version N+1, with no copying.
- **PostgreSQL** holds the workflow: `documents`, `document_versions` (number, state, `head_sha`/`commit_sha`, tag, `based_on`), `version_events`, `review_decisions`, `review_comments` (anchored to section key + claim id), `edit_events` (commit SHA). States follow report Fig 4.1 with python-statemachine. There's at most one draft and one approved version (partial unique indexes).
- **Stale tab:** every save sends the `head_sha` it loaded; if the branch moved on, the save returns 409.
- **Integrity:** on every read, the tag must point to the SHA in PostgreSQL. A nightly job removes orphan commits and tags, and bundles the repos for backup.

---

## 6. Compare (what changed and how)

Because the source is structured text, changes are exact:

| Change | How it's found | Shown as |
|---|---|---|
| Section added, removed, moved, renamed | section keys in `document.qmd` include order | list with badges |
| Text edited | Git diff per section file, then jsdiff word highlights | inline red and green |
| Table changed | parse both tables from the Pandoc AST, compare cell by cell | table with changed cells highlighted, rows added or removed |
| Picture replaced | asset reference changed (new content hash) | before and after images side by side |
| Chart changed | chart spec diff (data values and settings) | before and after chart + changed data rows |
| Number, date or amount changed | values pulled out of changed sentences (regex: currency, %, dates, durations) | flagged separately as high importance |
| Claim state changed | `claims/*.json` diff | "Supported → Conflict" list |
| Gap closed or input supplied | shortcode and `inputs.json` diff | list |

The Reviewer sees "changes since last reviewed" by default. Anyone can compare any two versions. This replaces the heavy Docling/visual comparison from the general plan, which isn't needed for documents Quorum generates.

---

## 7. AI generation (Quorum's real work)

How the AI fills the format:
1. **Plan:** for a document type, a template supplies the section outline (e.g. tender: cover letter, understanding, approach, timeline, team, pricing, compliance matrix). For a tender, sections map to extracted requirements (report FR-13, FR-14).
2. **Write each section separately** (in parallel, one bounded writer per section, report G-14). The model gets: the section goal, the requirement(s), evidence passages from Memory, the Markdown profile rules and two short examples. It returns **structured output**: `{markdown, claims[], charts[], gaps[], inputs[]}`.
3. **Check:** the format check, then the claim checker (P3) on every claim. Unsupported claims are regenerated at most twice, then become `{{< gap >}}` (G-4). Prices and dates only found in old documents become `{{< input >}}` (G-6).
4. **Charts:** the model gives a data table + Vega-Lite spec. Quorum renders it with vl-convert into `assets/`. No code runs.
5. **Commit** all section files, claims, assets and the generation record (model, prompt version) as one commit: `ai: drafted 7 sections`.
6. **Suggestions** (co-authoring) work the same way at passage level. Accepting one is a commit.

---

## 8. Editor and preview (reuse, minimal build)

- **Layout:** section list on the left. The middle shows the rendered preview of the document. Clicking a section opens its source in a **CodeMirror** pane with Markdown highlighting and a toolbar (heading, table, image, gap, input). The right holds claims and evidence plus suggestions.
- **Preview:** markdown-it gives an instant rough preview while typing. On save, the server renders the section to HTML with Quarto (cached by section file hash) for an exact preview with numbering and cross-references.
- **Uploads:** a picture upload is stored as `assets/img-<hash>.<ext>` and the image line is inserted.
- **Tables:** the toolbar inserts a pipe table skeleton. Bigger tables can be pasted from Excel and are converted to Markdown on paste.
- **Read-only** for everyone but the author, and for every non-draft version.

---

## 9. Rendering Word and PDF

- **Render job** (background, report Job table): check out tag `vN` into a temp folder, add the company template extension, run `quarto render document.qmd --to docx` and `--to <company>-typst` (PDF). Set `quorum.status` so unapproved versions print "DRAFT, NOT APPROVED". Append the evidence list (generated from the claims files) as an appendix.
- **Cache** outputs by `(commit_sha, template_version, format)`. The same version is never rendered twice.
- **Safety:** code execution is off (`execute: enabled: false`), the format check has already removed raw blocks, and rendering runs in a worker container with no network access.
- **Templates:** a company template = `reference.docx` + Typst format + `_brand.yml`, stored in its own Git repo and tagged (`alpha-tender@v2`), so a document always records which template version it used (report D-01, TemplateVersion). New document types (proposal, report, financial summary, contract) are new templates, not new code.

---

## 10. API (main routes)

| Route | Purpose |
|---|---|
| `POST /documents` | create from a template (+ optional RFP for tenders) → v1 draft |
| `POST /documents/{id}/generate` | AI drafts all sections (job) |
| `GET /versions/{id}` | sections (source + HTML preview), claims, inputs, assets list, `head_sha` |
| `PUT /versions/{id}/sections/{key}` | save a section (`expected_head`) → format check → commit |
| `PUT /versions/{id}/order` | add, remove or reorder sections |
| `POST /versions/{id}/assets` | upload a picture |
| `POST /versions/{id}/suggestions` | AI suggestion for a passage |
| `POST /versions/{id}/submit` · `/decision` · `/new-draft` | workflow |
| `GET /versions/{a}/compare/{b}` | change list (section 6) |
| `POST /versions/{id}/render?format=docx|pdf` | export (job) → file |

---

## 11. Build order and split

| Phase | Person A (store, workflow, render) | Person B (format, editor, compare) | Done when |
|---|---|---|---|
| 0 (together) | Agree the **Markdown profile** and **file layout**; one hand-written example document in `seed/` | same | Example renders to DOCX and PDF with `quarto render` on both laptops |
| 1 | `git_store` (pygit2), tables, state machine, create/read/save/submit/new-draft routes | Format check (Pandoc AST), `gap` and `input` shortcodes, CodeMirror editor + preview | Edit the example in the browser, five commits in history, submit v1, invalid input (code cell, raw block) rejected |
| 2 | Render job + cache + company template v1 (`reference.docx`, Typst format, brand), draft watermark | Compare: section order, word diff, tables, pictures, values, claims | v1 and v2 export to Word and PDF with branding; compare shows a changed table cell and a replaced picture |
| 3 | Review flow (decide, supersede, comments) | AI section writer integration (structured output → format check → commit), charts via Vega-Lite | One click drafts a tender; Reviewer approves v2; approved PDF has no watermark and shows its SHA |
| 4 | Second template (e.g. proposal) to prove versatility; backups and reconcile job | Suggestions at passage level; polish | Same content renders in two company styles; demo rehearsal |

**Day-1 contract:** the profile (section 4), the file layout (section 3) and the example document. After that the two people can work in parallel without waiting on each other.

---

## 12. Free-only notes

- Every tool above is free and open source.
- **AI model calls are the one possible cost.** Options: (a) a provider's free tier or student credits, (b) a local open model through **Ollama** (free; slower and weaker, fine for development), (c) `USE_FAKES=true` for all UI work. Recommended: Ollama or fakes in development, credits only for the demo run.
- Hosting: the API needs a persistent disk for the repos. Pick a free tier with a disk, or run the demo locally.

## 13. Open points

1. First two document types for templates (recommended: tender response, then a business proposal).
2. Who designs the company template (`reference.docx` + Typst)? Takes about a day.
3. Model choice for the demo under the free-only rule (section 12).

**Sources:** [Quarto licence](https://quarto.org/license), [Quarto Typst output](https://quarto.org/docs/output-formats/typst/), [Quarto Word templates](https://quarto.org/docs/output-formats/ms-word-templates.html), [Quarto custom formats](https://quarto.org/docs/extensions/formats.html), [Milkdown](https://github.com/Milkdown/milkdown).
