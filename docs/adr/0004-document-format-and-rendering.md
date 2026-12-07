# ADR-0004: Document format, rendering and company templates

- **Status:** Proposed
- **Date:** 2026-12-07
- **Deciders:** team (proposed in #15)
- **Report impact:** Ch5 (document generation and export), D-01 (TemplateVersion)

## Context
Quorum generates professional documents (tender responses, business proposals) and must export them to **Word and PDF** with a company's look. The documentation spec (`docs/plans/modules/documentation-spec.md`, 5 Dec 2026) chose Quarto Markdown stored in one Git repo per document. Three questions were still open:
1. What renders Word and PDF, given that everything must be free and rendering must work without a network?
2. Where do company templates live, and how does a document keep the exact look it was made with (spec open risk 4)?
3. How can rendering stay safe when document text comes from people and from the AI (report rule 6)?

## Decision
- **Quarto 1.11.9 (pinned) renders both formats** from the same source: Word through Pandoc with a reference document, PDF through Typst. Both come bundled with Quarto.
- **A company template is a Quarto format extension stored in this repo, one folder per version:** `templates/<name>/v<N>/`, referred to as `<name>@v<N>` (for example `alpha-tender@v1`). A published version folder is never edited; a change is a new `v<N+1>` folder. A document records its template ref, so it always renders with the same look.
- **One shared `quorum` extension** (`templates/_extensions/quorum/`) holds the `gap` and `input` shortcodes and the render filters. Every template uses it.
- **Rendering runs in a temporary copy** that holds only the document's content. The renderer writes its own `_quarto.yml` (code execution off) and passes the render status on the command line. Nothing stored in a document can turn on code, filters or extensions, and a draft always gets the watermark (`quorum_engine.rendering`).

## Options considered
| Option | Pros | Cons |
|---|---|---|
| **Quarto (Pandoc + Typst, chosen)** | Word and PDF from one source; cross-references (`@tbl-…`, `@sec-…`) numbered in both; shortcodes, includes and template packaging built in; free (MIT); one pinned install | About 300 MB to install; its own quirks to learn (recorded in plan #15, "Changes during build") |
| Typst alone | Small, fast, beautiful PDF | No Word output, and Word export is required |
| Pandoc + Typst by hand | Smaller install | We would build the shortcodes, includes, cross-references (another tool, pandoc-crossref) and template packaging ourselves |
| LaTeX for PDF | Very mature | Large install, slow, templates much harder to read than Typst |
| Word libraries (python-docx, docx.js) | Direct control of Word | No PDF, no shared source format, every feature coded by hand |
| Templates in their own Git repo with tags | Same versioning model as documents | Another repo to fetch at render time; a folder per version is simpler to read, review and test |

## Consequences
- Every developer and CI installs Quarto 1.11.9 (`winget install --id Posit.Quarto --version 1.11.9`; CI uses `quarto-dev/quarto-actions/setup`). Render tests are skipped where Quarto is missing.
- Company branding is code-reviewed: Word styles come from `template.toml` through `scripts/build_reference_docs.py`, PDF design from the template's `page.typ`.
- Fonts used by a template are bundled in its folder (open licences only), so rendering needs no network.
- A new document type or company look is a new template folder, not new code.
- M3 (render Job and cache) and M2 (template ref on a document) build on `quorum_engine.templates` and `quorum_engine.rendering`.
