# Plan: M1 Document format and templates: shortcodes, company template v1, samples (#15)

- **Status:** Approved
- **Issue:** #15 (Jira KAN-3) · **Module plan:** [docs/plans/modules/documentation.md](modules/documentation.md) (on branch `Document-version-control` until it merges)
- **Branch:** `feat/15-document-templates`
- **Report refs:** G-6 (missing input), G-15 (document text is data), D-01 (TemplateVersion), Ch5
- **Owner:** OmerAdnan1

<!-- Status: Draft → Approved (a person sets this) → In progress → Done. Approved by OmerAdnan1 on 2026-12-07. -->

## Goal and done when
A document folder in the agreed layout (module contract §4.2) renders to branded DOCX and PDF with one command. Gaps and missing inputs are clearly visible, and "DRAFT, NOT APPROVED" appears unless the status is `approved`. M3 (rendering) reuses the same template lookup.

This covers the module plan's **D0-1** (minimal `gap`/`input` shortcodes, example documents, render script) and **D2-3** (company template v1). The brand is an invented, synthetic "Alpha Ltd".

Done when:
- Both samples render to DOCX and PDF with `alpha-tender@v1`, as draft and as approved (8 files), on Windows and in CI.
- Draft outputs carry the watermark; approved outputs don't; both show version and short SHA when given.
- A gap prints a "MISSING: …" box; an input with a value prints value and unit (and source note); an empty or unknown input prints "INPUT NEEDED".
- Both samples pass the format check (task 9, once it is on `dev`).

## Out of scope
- The Markdown profile, file layout and format check: M2 owner, already fixed in the module contract (§4, §5.1, §5.2). M1 uses them as they are.
- Creating `document.qmd` and `_quarto.yml` (M2). The render Job, cache, evidence appendix, HTML preview and no-network container (M3). A second company template (D4-2).
- Claims and chart files in the samples (their formats aren't approved yet).
- Any change to `contracts/`. M1 adds no shared types: `data/inputs.json` follows contract §4.4 as plain JSON.

## Approach

**Folder layout (repo root)**
```
templates/
  _extensions/quorum/       shared extension: shortcodes gap.lua, input.lua; filter fingerprint.lua
  starter/v1/               plain template: Quarto defaults + the quorum extension (M2 writes starter@v1 today)
  alpha-tender/v1/          company template, a Quarto format extension named alpha-tender
    template.toml           title = "Alpha tender"
    _extension.yml          formats: docx (reference-doc), typst (page.typ partial, mainfont, font-paths)
    reference.docx          Alpha styles, header logo, "Quorum Gap" and "Quorum Input Needed" styles
    reference-draft.docx    the same plus a "DRAFT, NOT APPROVED" header watermark
    typst-template.typ, typst-show.typ   page, colours, footer, watermark, gap and input boxes
    logo.svg, fonts/ (Source Sans 3 regular, italic, bold, bold italic; SIL OFL, with OFL.md)
```
- **Versions:** one folder per version (`<name>/v<N>/`). A published version folder is never edited; a change is a new `v<N+1>` folder, so `quorum.template: alpha-tender@v1` always means the same look.
- **Template ref:** `^[a-z][a-z0-9-]{0,63}@v[1-9][0-9]*$`, checked before it ever becomes a path.

**Shortcodes**
- `gap "text"`: DOCX gets a `Div` with `custom-style="Quorum Gap"`; Typst gets `#quorum-gap[` + text + `]`, where the text is a Pandoc `Str` that the Typst writer escapes, so document text never becomes Typst code (rule 6). Other formats: `[MISSING: text]`.
- `input key`: reads `data/inputs.json` next to `document.qmd`. Prints `value unit` as a `Str` (plain text, never parsed as Markdown) and the source note as a footnote. An empty value, unknown key, invalid key, or a missing or broken file prints "INPUT NEEDED: key" in the highlight style. Logs carry only the key (rule 8).
- `fingerprint.lua`: when `quorum.version_label` or `quorum.commit_sha` is set, DOCX gets a last line "Version v2 · a1b2c3d" and Typst shows it in the footer.

**Watermark (fail-safe):** shown unless `quorum.status` is exactly `approved`; no status means a watermark.
- PDF: Typst page background with rotated grey text, driven by `quorum.status` through `typst-show.typ`.
- DOCX: a reference doc can't read metadata, so the renderer picks `reference-draft.docx` or `reference.docx`.

**`engine/src/quorum_engine/templates.py`** (stdlib only, paths passed in):
```python
@dataclass(frozen=True)
class Template:
    template_id: str  # "alpha-tender@v1"
    name: str
    title: str
    version: int
    path: Path


def list_templates(templates_dir: Path) -> list[Template]: ...


def get_template(templates_dir: Path, template_id: str) -> Template: ...


def install_template(templates_dir: Path, template_id: str, render_dir: Path) -> str: ...
```
- `get_template` raises `BadTemplateRef` (pattern doesn't match) or `UnknownTemplate` (no such folder).
- `install_template` copies the quorum and format extensions into `render_dir/_extensions` and returns the format name prefix (`alpha-tender`).

M3 calls these. No HTTP route until M8 needs a template picker.

**`scripts/render_document.py`** (manual use now; M3 moves the logic into its Job):
`uv run python scripts/render_document.py seed/documents/alpha-tender --template alpha-tender@v1 --status draft --to docx --out out/ [--version-label v1 --commit-sha <sha>]`
Copies the folder to a temp dir, installs the template, writes status, version, SHA and the right `reference-doc` into the temp `_quarto.yml`, runs `quarto render` with a timeout (rule 7), and copies the result out. It never changes the source folder.

**Samples** in `seed/documents/alpha-tender/` and `seed/documents/alpha-proposal/`: plain folders in exactly the M2 layout. Together they use every allowed item in contract §5.1, including `gap`, `input` with and without a value, and `pagebreak`. Synthetic Alpha/Beta content only.

## Files
| File | New / changed | What |
|---|---|---|
| `templates/_extensions/quorum/*` | new | gap, input, fingerprint |
| `templates/starter/v1/*`, `templates/alpha-tender/v1/*` | new | templates, plus a README on how the .docx files were made |
| `engine/src/quorum_engine/templates.py` | new | template lookup and install |
| `engine/tests/test_templates.py`, `test_samples.py`, `test_render.py` | new | render tests skip when Quarto is missing |
| `engine/src/quorum_engine/rendering.py` | new | render a document folder (change 9) |
| `scripts/render_document.py` | new | one-command render |
| `scripts/build_reference_docs.py` | new | builds a template's reference docs (change 11) |
| `seed/documents/alpha-tender/**`, `seed/documents/alpha-proposal/**` | new | sample documents |
| `docs/adr/0004-document-format-and-rendering.md` | new | Quarto for Word and PDF; templates in this repo, one folder per version |
| `.github/workflows/ci.yml` | changed | Quarto 1.11.9 setup step (whole team) |
| `docs/context/codemap.md`, `docs/context/glossary.md` | changed | new folders and terms |
| root `pyproject.toml` | maybe | pytest paths if `engine/tests` isn't collected |

## Contracts and migrations
None.

## Report rules check
| Rule | How this plan respects it |
|---|---|
| 1 org_id from session | n/a: no routes or tables |
| 2 submitted versions never change | Template versions are immutable folders; nothing here writes to a document repo |
| 3 claim states, max 2 regenerations | n/a |
| 4 missing input | An input with no value prints INPUT NEEDED, never a guessed value |
| 5 drafts are never evidence | n/a |
| 6 document text is data | Gap text and input values are emitted as `Str` or escaped by the writer, never as raw output; no Typst `@preview` packages; `execute: enabled: false` kept |
| 7 timeouts, retries, Jobs | `quarto render` runs with a timeout |
| 8 logs: ids, states, times | Logs carry keys and template ids only |
| 9 humans decide | Only a person fills `inputs.json`; the watermark goes only on an explicit `approved` |

## Libraries
None new in Python (stdlib `tomllib`, `shutil`, `subprocess`, `zipfile`, `hashlib`). Tool: Quarto 1.11.9 (bundles Pandoc and Typst; already chosen in the module contract). Font: Source Sans 3 (SIL OFL), stored in the repo so rendering needs no network. Considered: python-docx to generate the reference docs (rejected: a new dependency; a stdlib `zipfile` script is enough, see change 6).

## Tasks
- [x] 1. Spike on Quarto 1.11.9 with a throwaway document: shared shortcode extension used from a format extension, `custom-style` in DOCX, Typst escaping, `reference-doc` chosen per render, reading `data/inputs.json` from Lua, setting the render status. Record results under "Changes during build". (test: none, findings only)
- [x] 2. `templates.py` (test: lists `starter@v1` and `alpha-tender@v1`; rejects `../x@v1`, `Alpha@v1`, `x@v0` and unknown refs; install copies into the render dir only)
- [x] 3. Sample documents (test: asset names equal their SHA-256 prefix; section keys match their `{#sec-…}` ids and the include lines; input keys valid; one supplied and one missing input)
- [x] 4. `quorum` extension: gap, input, fingerprint (test: DOCX text has "MISSING:", the value with unit, "INPUT NEEDED"; a value like `**x** #set page()` prints literally)
- [x] 5. `starter@v1` and `render_document.py` (test: both samples render to DOCX and PDF; the source folder is unchanged; a timeout is reported)
- [x] 6. `alpha-tender@v1`: brand, font, reference docs, Typst partials, watermark (test: draft DOCX header contains "DRAFT, NOT APPROVED", approved doesn't; PDFs produced for both; screenshots in the PR)
- [x] 7. ADR-0004, codemap and glossary; send the `<name>/v<N>/` detail to the contract owner for §5.3
- [x] 8. CI: `quarto-dev/quarto-actions/setup` with 1.11.9 in the python job (whole-team review)
- [x] 9. When the format check is available (PR #17): both samples return no problems (`api/tests/export/test_samples.py`)

## Test plan
- Automated: `uv run pytest engine/tests` (render tests run when Quarto is installed), ruff, the `verify` skill.
- Manual: render both samples × DOCX/PDF × draft/approved and open them in Word or LibreOffice and a PDF viewer.

## Risks and open questions
- The format check and `layout.py` aren't pushed yet. If M2's real output differs from contract §4.2, the samples follow the code.
- DOCX doesn't embed fonts: Word without Source Sans 3 falls back to another font. PDF is exact.
- Spike results are recorded under "Changes during build".
- The `.docx` reference files are binary; they are rebuilt by a script, and reviewers check them through the rendered outputs.

## Changes during build
**2026-12-07, spike results (task 1) on Quarto 1.11.9:**
1. **Render settings are flat keys passed with `-M`, not `quorum.status` in the front matter.** `-M quorum.status:x` does not set a nested key, and the front matter beats `_quarto.yml`, so a status written into `document.qmd` could remove the watermark from a draft. A top-level `-M` value beats the front matter. The renderer therefore always passes `-M quorum-status:<draft|approved>`, `-M quorum-version:<vN>` and `-M quorum-commit:<sha>`. Contract §5.3 says `quorum.status`: tell the contract owner it becomes `quorum-status`.
2. **The format extension does not reference the `quorum` extension.** A format extension can only use another extension's shortcodes if that extension is embedded inside it. Shortcode extensions in the project's `_extensions/` are loaded automatically, so `install_template` copying both side by side (as built) is enough.
3. **Typst: override only the `page.typ` partial** (page size, margins, footer, watermark, the `quorum-gap` and `quorum-input` boxes). Replacing `typst-show.typ` drops Quarto's own arguments (section numbering broke cross-references).
4. **The DOCX reference doc is chosen per render** in the temp project's `_quarto.yml` (`format: <name>-docx: reference-doc: _extensions/<name>/reference-draft.docx`). The path is relative to the project folder.
5. **Confirmed:** `custom-style` works in DOCX (Pandoc creates the style if the reference doc lacks it); the Lua shortcode reads `data/inputs.json` next to `document.qmd` with `pandoc.json.decode`; gap text and input values emitted as `Str` come out escaped in both DOCX and Typst (`**x** #set page()` prints literally).
6. **The reference docs are built by a script, not by hand.** LibreOffice isn't installed, and a script is easier to review and repeat. `templates/alpha-tender/v1/build_reference_docs.py` (stdlib `zipfile` only) patches Pandoc's default `reference.docx`: Alpha fonts and colours, the Quorum Gap and Input Needed styles, a header with the company name, and the watermark in the draft copy. The header shows the company name as text, not a logo, to avoid image relationships in the XML; the logo appears in the PDF.
7. **Picture paths are rewritten at render time.** Contract §5.1 writes pictures as `../assets/<name>` (relative to the section file, which suits the editor). Quarto inlines each section into `document.qmd`, so that path breaks rendering: Word silently drops the picture and Typst refuses it ("would escape the project root"). The `quorum` extension gets an `asset-paths.lua` filter that turns `../assets/` into `assets/`, and the renderer turns the filter on. The contract and the stored files stay as they are. Tell the contract owner, because M3's preview has the same problem.
8. **Include lines** work with or without blank lines between them, so the samples don't depend on how `layout.py` spaces them.
9. **The render logic is an engine module, `quorum_engine/rendering.py`** (`render_document`, `find_quarto`), with `scripts/render_document.py` as a thin command line on top. M3 imports it instead of copying a script, and the tests call it directly.
10. **The renderer copies only the content** (`document.qmd`, `sections/`, `data/`, `assets/`) and writes its own `_quarto.yml` (execution off, `filters: [quorum]`, and for a Word draft `reference-draft.docx`). A stored `_quarto.yml`, `_extensions/` or Lua file in a document folder is ignored, so a document can't turn on code or filters (rule 6; tested). A template without `reference-draft.docx` can't render a Word draft: the renderer refuses instead of leaving out the watermark.
11. **The reference-doc builder is shared:** `scripts/build_reference_docs.py <template folder>` reads a `[docx]` table in `template.toml` (fonts, two colours, header text). The brand goes into the Office theme (fonts, accent and link colours), which Pandoc's default styles already use. The output is byte-for-byte repeatable (fixed zip times).
12. **Typst watermark at 40pt, never hyphenated.** At 54pt it wrapped onto two lines on A4.
13. **Note for no-network rendering (M3, D2-4):** Quarto's Typst output imports `@preview/fontawesome` for callout icons. `quarto render` uses the copy bundled with Quarto (no download seen), but a bare `typst compile` downloads it. Check this again inside the no-network container.
14. **No `_brand.yml`.** Quarto reads a brand file at project level, not from a format extension, and it doesn't style Word. The brand lives in two readable places instead: the `[docx]` table in `template.toml` (Word, through the reference-doc builder) and `page.typ` (PDF: colours, logo header, heading rules). The font is set with `mainfont` and `font-paths: [fonts]` in `_extension.yml`; Source Sans 3 is embedded in the PDF (checked).
15. **The logo is paths only** (`logo.svg`, no text), so it never depends on an installed font. The company name next to it is Typst text.
16. **One design for both PRs: #17's renderer and templates win (decided by OmerAdnan1, 2026-12-07).** PR #17 (version control, #18) built the same pieces a second way and wires them into the export Job and cache. This branch now builds on #17 and keeps only what #17 lacked:
    - Word watermark on every page: every built `reference.docx` has a header part, and `quarto.render` uses `template_build.with_watermark()` on a copy for any export that isn't approved ("DRAFT, NOT APPROVED" or "SUPERSEDED"). Before, Word only had a banner on page 1.
    - The proposal sample (`seed/documents/alpha-proposal/`), now in exactly #17's layout (`assets/` paths, starter template), and `api/tests/export/test_samples.py` for both samples (layout, format check, render).
    - ADR-0004 rewritten for the shared design; glossary, codemap, architecture and seed README updated.
    - Removed as duplicates of #17: `quorum_engine/templates.py` and `rendering.py`, `scripts/render_document.py` and `build_reference_docs.py`, the format-extension templates (`template.toml`, `_extension.yml`, `reference-draft.docx`), the `gap`/`input`/`fingerprint`/`asset-paths`/`typst-definitions` Lua files, this branch's tender sample, and their tests. Changes 1-4, 6-11 and 14 above describe that removed code.
    - Moved to #17 because its CI needed them: the Quarto CI step, and the bundled Source Sans 3 font for `alpha-tender@v1` (Linux CI has no Georgia or Arial).

## Handoff
- **State:** all 9 tasks done, rebuilt on PR #17 (change 16). Merge #17 first; this PR's base is `Document-version-control` until then, so its diff shows only M1's additions. Export, template and sample tests pass locally with Quarto 1.11.9 and a PostgreSQL database.
- **Next steps:** (1) open a draft and an approved Word export in Word and check the watermark on every page; add screenshots to the PR. (2) After #17 merges, change this PR's base to `dev`.
- **Watch out for:** the Word watermark is VML WordArt in the header (what Word itself writes); LibreOffice shows it too, Google Docs may not. `reference.docx` files are built by `app.export.template_build`, never edited by hand.
