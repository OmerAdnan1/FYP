# ADR-0004: Document format, rendering and company templates

- **Status:** Proposed
- **Date:** 2026-12-07
- **Deciders:** team (proposed in #15; design from the version-control work, #18)
- **Report impact:** Ch5 (document generation and export), D-01 (TemplateVersion)

## Context
Quorum generates professional documents (tender responses, business proposals) and must export them to **Word and PDF** with a company's look. The documentation spec (`docs/plans/modules/documentation-spec.md`, 5 Dec 2026) chose Quarto Markdown stored in one Git repo per document. Three questions were still open:
1. What renders Word and PDF, given that everything must be free and rendering must work without a network?
2. Where do company templates live, and how does a document keep the exact look it was made with (spec open risk 4)?
3. How can rendering stay safe when document text comes from people and from the AI (report rule 6)?

## Decision
- **Quarto 1.11.9 (pinned) renders both formats** from the same source: Word through Pandoc with a reference document, PDF through Typst. Both come bundled with Quarto.
- **A company template is a folder in this repo, one per version:** `templates/<name>/v<N>/`, referred to as `<name>@v<N>` (for example `alpha-tender@v1`). It holds `template.json` (owner organization, document types, colours, fonts, header text), the `_brand.yml` and `reference.docx` built from it (`app.export.template_build`), an optional `page.typ` page layout for PDF, a logo and its open fonts. A published version folder is never edited; a change is a new `v<N+1>` folder. A document records its template ref, so it always renders with the same look.
- **One shared `quorum` extension** (`templates/_extensions/quorum/`) holds the `gap` and `input` shortcodes (`quorum.lua`) and the stamp filter (`stamp.lua`: banner and version/commit line). Every render uses it.
- **Rendering runs in a temporary folder** that holds the document's files from Git, the template in `_template/` and the extension in `_extensions/` (`app.export.quarto`, run as a background Job with a cache). The renderer writes its own `_quarto.yml` (code execution off, the stamp from the version's state); a document may not bring `_extensions/` or `_template/` files, and the format check refuses settings blocks in sections. Every export that isn't the approved version carries a watermark on every page: in PDF as the Typst page background, in Word in the header of a watermarked copy of the reference doc.

## Options considered
| Option | Pros | Cons |
|---|---|---|
| **Quarto (Pandoc + Typst, chosen)** | Word and PDF from one source; cross-references (`@tbl-…`, `@sec-…`) numbered in both; shortcodes, includes and brand files built in; free (MIT); one pinned install | About 300 MB to install; its own quirks to learn (recorded in plan #15, "Changes during build", and `docs/context/lessons.md`) |
| Typst alone | Small, fast, beautiful PDF | No Word output, and Word export is required |
| Pandoc + Typst by hand | Smaller install | We would build the shortcodes, includes, cross-references (another tool, pandoc-crossref) and template packaging ourselves |
| LaTeX for PDF | Very mature | Large install, slow, templates much harder to read than Typst |
| Word libraries (python-docx, docx.js) | Direct control of Word | No PDF, no shared source format, every feature coded by hand |
| Templates in their own Git repo with tags | Same versioning model as documents | Another repo to fetch at render time; a folder per version is simpler to read, review and test |
| A Quarto format extension per template, with a second `reference-draft.docx` (built in #15 first) | Watermark fixed in the file | Two Word files per template to keep in step; the shared folder-plus-`template.json` design from the version-control work was chosen instead, and the watermark is added at render time |

## Consequences
- Every developer and CI installs Quarto 1.11.9 (`winget install --id Posit.Quarto --version 1.11.9`; CI uses `quarto-dev/quarto-actions/setup` and fails if Pandoc can't be found). Render tests are skipped on laptops without Quarto, never in CI.
- Company branding is code-reviewed: Word and PDF styles come from the same `template.json` through `app.export.template_build`, the PDF page design from the template's `page.typ`.
- Fonts used by a template are bundled in its `fonts/` folder (open licences only, e.g. Source Sans 3 for `alpha-tender@v1`), so a PDF looks the same on every machine. Word doesn't embed them: a PC without the font shows a similar one.
- A new document type or company look is a new template folder, not new code.
- The render Job, its cache (`org_id, commit_sha, template_ref, format, state`) and the template picker (`templates.pick`) live in `api/app/export/`.
