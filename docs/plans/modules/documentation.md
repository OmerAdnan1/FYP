# Module plan: Documentation (Quarto + Git document system)

- **Status:** Approved
- **Owners:** Person A (store, workflow, render) · Person B (format, editor, compare): names to fill in
- **Report refs:** Fig 4.1 (version states), FR-13, FR-14 (tender sections from requirements), G-4 (max 2 regenerations, then Gap), G-6 (missing input), G-14 (one bounded writer per section), G-15 (document text is data), D-01 (TemplateVersion), Table 4.22 (data), Ch5
- **Spec:** [documentation-spec.md](documentation-spec.md) (ali, 5 Dec 2026, approved direction). This plan turns it into Issues; when the two differ, the spec wins unless "Changes from the spec" says otherwise.
- **Last updated:** 2026-12-07
- **Work list per module (M0–M12):** [documentation-build-guide.md](documentation-build-guide.md)

<!-- Status: Draft → Approved (whole team) → In progress → Done -->

## Goal
Quorum drafts professional documents (tender response first, then a business proposal) section by section from company Memory, with every claim checked against evidence. People edit the Quarto Markdown source only inside Quorum, and every save is a Git commit in that document's own repo. Submitting tags an immutable version, and a reviewer approves or returns it. Word and PDF exports come from `quarto render` with the company template. **Done at the demo:** one click drafts a tender for Alpha; the author edits a section; v1 is submitted, returned, edited into v2 and approved; the compare screen shows a changed table cell and a replaced picture; the approved PDF and Word files carry the company brand and the commit SHA, with no DRAFT watermark.

## Out of scope
- Comparing or versioning documents Quorum did not generate (spec: later option).
- Round trips through Word (Word is export only).
- WYSIWYG editing (Milkdown is a later upgrade), real-time co-editing.
- Real SSO or OAuth. The session Issue (D1-1) gives seeded users and a dev login only.
- Building the Memory module or the claim checker. This module calls them (fakes until they exist).

## Changes from the spec
| Change | Why |
|---|---|
| Minimal `gap` and `input` shortcodes move from Phase 1 to Phase 0 | The Phase 0 example uses them and has to render |
| New Issue D1-1: organizations, users, roles, session | No auth exists yet; every route needs the org and user from the session (rule 1) and author or reviewer roles (decided 2026-12-07) |
| New Issue D2-1: Job table and worker | Rendering and generation are Jobs (rule 7), and the Job table doesn't exist yet |
| Tag integrity check on read moves to Phase 1 (D1-3) | The spec says "on every read"; only the nightly cleanup stays in Phase 4 |
| States: Draft, Submitted, Approved, Returned, Superseded | Chosen 2026-12-07 as the reading of Fig 4.1; the report isn't in the repo. Check against the report before D1-3 |
| Pictures are written `assets/<name>`, not `../assets/<name>` | Quarto's `include` pastes each section into `document.qmd`, so paths are relative to it; Typst refuses `../` as outside the project (found 2026-12-07) |
| Each repo has a `main` branch that holds only the approved version | Asked for 2026-12-07: unapproved edits stay on `draft`; `main` is set to the tag at approval |
| Render cache key is `(org_id, commit_sha, template_ref, format, state)`, not `(sha, template, format)` | Approving or superseding a version changes its watermark but not its commit, so the state must be in the key (found 2026-12-07) |
| D2-2 is split: render Job, cache, stamp and download now; evidence appendix with M5, section HTML preview later | The appendix needs claims (M5) and the browser preview already covers editing; D2-3 template comes next |
| Templates are folders in this repo, `templates/<name>/v<N>/` (ref `<name>@v<N>`), not their own Git repo | Open question 4, decided 2026-12-07 as the simplest: versions are new folders and a released one never changes. A template names its owner organization; another organization's is refused |
| One `template.json` per template; `_brand.yml` and `reference.docx` are built from it (`app.export.template_build`) | Quarto's brand.yml styles Typst (PDF) but not Word, so Word's styles are built from the same values |
| The PDF page layout is a `page.typ` partial (header, logo, footer), not a whole Typst custom format | It keeps Quarto's own template and only changes the page; Quarto's brand logo uses the page background, which the DRAFT watermark needs |
| Review comments are anchored by section key + start/end (UTF-16 units) on the submitted version; the quoted words are read from Git | Submitted text never changes, so the anchor stays exact, and no document text goes into PostgreSQL |
| Compare details are grouped per section (`tables`, `pictures`, `values`, `gaps_*`) plus a top-level `inputs` list, not separate top-level lists | The screen shows them per section; decided 2026-12-07 |
| Value changes are found by pattern (amounts, %, dates, durations including number words, numbers), paired by kind | Simple and explainable; ids, shortcodes and picture names are ignored |
| Nightly reconcile is a command run by the server's scheduler, not a Job | It works across all organizations and needs no user; Jobs run as a user |
| Charts and claim states in compare wait for D3-3 and M5 | Neither exists yet |

## Components
| Component | Folder | Owner | Talks to |
|---|---|---|---|
| Session and roles | `api/app/auth/` | A | PostgreSQL |
| Git store (pygit2, bare repo per document) | `api/app/documents/git_store.py` | A | disk under `DOCUMENT_REPOS_DIR` |
| Documents and versions (routes, service, state machine) | `api/app/documents/`, `api/app/versions/` | A | Git store, format check, PostgreSQL |
| Format check (Pandoc JSON AST) | `engine/src/quorum_engine/format_check.py` | B | `quarto pandoc -t json` |
| Quarto shortcodes `gap`, `input` | `templates/_extensions/quorum/` | B | Quarto |
| Company templates (`reference.docx`, Typst format, `_brand.yml`) | `templates/<name>/` | A | Quarto |
| Jobs (table + worker) | `api/app/jobs/` | A | PostgreSQL |
| Render and preview (job, cache, watermark, evidence appendix) | `api/app/export/` | A | Quarto CLI, Git store |
| Compare | `api/app/compare/` (+ jsdiff in web) | B | Git store, Pandoc AST |
| Review (decision, supersede, comments) | `api/app/review/` | A | versions, PostgreSQL |
| AI section writer, charts, suggestions | `engine/src/quorum_engine/drafting/` | B | Memory API, claim checker, model wrapper, vl-convert |
| Editor and compare screens | `web/app/documents/` | B | API |

Documentation reaches knowledge only through the Memory API. Until the Memory module exists, the fake Memory (`USE_FAKES=true`) returns Alpha/Beta passages from `seed/`.

## Contracts
New types in `contracts/` (whole team approves). Each gets its own PR with the first Issue that needs it:
- `ClaimState` (Supported, Partial, Conflict, Gap), `Claim` (id, section key, sentence anchor, state, evidence refs). Shared with the claim checker. **D1-4**
- `VersionState` (Draft, Submitted, Approved, Returned, Superseded). **D1-3**
- `SectionDraft`: the AI writer's structured output `{markdown, claims[], charts[], gaps[], inputs[]}`; `InputValue` (key, value, unit, source note, supplied_by); `ChartSpec` (data rows + Vega-Lite spec). **D3-2**

## Data
Every table has `org_id` and an index that starts with it. One migration per Issue.

| Table | Key columns | Issue |
|---|---|---|
| `organizations`, `users` | user: org_id, email, name, role (author / reviewer) | D1-1 |
| `documents` | org_id, title, document_type, template_ref (`alpha-tender@v2`), repo_path, created_by | D1-3 |
| `document_versions` | org_id, document_id, number, state, head_sha (draft), commit_sha + tag (submitted), based_on_id, author_id. Partial unique indexes: one Draft and one Approved per document | D1-3 |
| `version_events` | org_id, version_id, from_state, to_state, user_id, at | D1-3 |
| `edit_events` | org_id, version_id, commit_sha, section_key, user_id, kind (edit / ai / suggestion) | D1-3 |
| `jobs` | org_id, kind, payload ids, state, attempts (max 3), error code, times | D2-1 |
| `render_outputs` | org_id, commit_sha, template_version, format, file path (cache key is the first three) | D2-2 |
| `review_decisions`, `review_comments` | decision: version_id, reviewer_id, approve / return, note. Comment: version_id, section_key, claim_id, body, resolved | D3-1 |

Git holds the content (spec section 3 layout); PostgreSQL holds the workflow. Document text is never stored in PostgreSQL.

## API surface
| Method | Path | Purpose | Issue |
|---|---|---|---|
| POST | `/auth/login`, `/auth/logout`; GET `/auth/me` | dev session for seeded users | D1-1 |
| POST | `/documents` | create from a template → v1 Draft, repo and first commit | D1-3 |
| GET | `/versions/{id}` | sections (source + preview), claims, inputs, assets, `head_sha` | D1-3 |
| PUT | `/versions/{id}/sections/{key}` | save with `expected_head` → format check → commit; 409 if stale | D1-3, D1-4 |
| PUT | `/versions/{id}/order` | add, remove, reorder sections | D1-3 |
| POST | `/versions/{id}/assets` | upload a picture → `assets/img-<hash>.<ext>` | D1-5 |
| POST | `/versions/{id}/submit`, `/new-draft` | workflow | D1-3 |
| PUT | `/versions/{id}/inputs/{key}` | a person supplies an input value (rule 4) | D1-3 |
| POST | `/versions/{id}/render?format=docx\|pdf` | export Job → file | D2-2 |
| GET | `/versions/{a}/compare/{b}` | change list (spec section 6) | D2-5, D2-6 |
| POST | `/versions/{id}/decision`; POST/GET `/versions/{id}/comments` | review | D3-1 |
| POST | `/documents/{id}/generate` | AI drafts all sections (Job) | D3-2 |
| POST | `/versions/{id}/suggestions` | AI suggestion for a passage; accepting is a save | D4-1 |
| GET | `/jobs/{id}` | job state for polling | D2-1 |

## Background jobs
- **render** (D2-2): check out the tag or draft head into a temp folder, add the template, run `quarto render` for docx or the company Typst format, store the file and a `render_outputs` row. Triggered by the render route. Also renders the exact section preview after a save (cached by section file hash).
- **generate** (D3-2): outline → one writer per section → format check → claim checker (max 2 regenerations) → one commit. Triggered by the generate route.
- **reconcile and backup** (D4-3): nightly; remove orphan commits and tags, check tags against PostgreSQL, `git bundle` each repo.

All jobs: max 3 attempts, steps safe to repeat, logs carry ids, states and times only.

## Report rules
| Rule | How it applies |
|---|---|
| 1 org_id from session | `CurrentUser` dependency (D1-1); repo path is `{org_id}/{document_id}.git` and only built from the DB row; cross-org test on every route |
| 2 submitted versions never change | Submit tags `vN` and deletes `draft`; saves only work on a Draft branch; tag checked against `commit_sha` on read; new draft branches from the tag |
| 3 claim states, max 2 regenerations | `ClaimState` enum in contracts; writer regenerates at most twice, then writes `{{< gap >}}` and state Gap; tests for both limits |
| 4 missing input | Prices, dates and quantities found only in old documents become `{{< input key >}}` with an empty value; only a person supplies one |
| 5 drafts never evidence | Generation asks Memory for approved content only; this module never sends drafts to Memory. Approved versions go to Memory only after approval (later Issue with Memory) |
| 6 document text is data | Format check rejects code cells, raw blocks, unknown shortcodes and outside images; `execute: enabled: false`; prompts put evidence in a delimited data block |
| 7 timeouts, retries, Jobs | render and generate are Jobs (max 3 attempts); model wrapper 60 s timeout, 2 retries; `quarto render` has a timeout too |
| 8 logs | ids, SHAs, states, times; never section text, prompts or model output |
| 9 humans decide | Suggestions are applied only when a person accepts them; only a reviewer approves or returns; gaps block approval but the system never resolves them |

## Phases and Issues
| Phase | Issue | Outcome | Depends on | Done when |
|---|---|---|---|---|
| 0 | D0-1 Markdown profile, file layout, example document | Profile and layout written down (spec sections 3–4); hand-written Alpha tender example in `seed/documents/`; minimal `gap` and `input` shortcodes; a render script | Quarto CLI installed (pinned version) | `quarto render` gives DOCX and PDF of the example on both laptops, with gaps and inputs visible |
| 1 | D1-1 Organizations, users, session | Seeded Alpha/Beta users (author, reviewer), signed session cookie, `CurrentUser`, dev login page | — | Login works; cross-org and role tests pass |
| 1 | D1-2 Git store | `git_store.py`: create bare repo, commit to `draft`, read files at a ref, tag, delete branch, branch from tag, history, head check | — | Unit tests on temp repos for each operation, including a stale head |
| 1 | D1-3 Documents, versions, state machine, routes | Tables + migration, python-statemachine, create / read / save / order / submit / new-draft / inputs routes, 409 on stale head, tag integrity on read | D1-1, D1-2 | Five saves give five commits; submit tags v1; new draft keeps history; stale save returns 409; edits on a non-draft rejected |
| 1 | D1-4 Format check | Pandoc AST check (allowed subset, cross-refs, images in `assets/`, claim ids match sentences) on every save | D0-1 | Code cell, raw block, URL image, unknown shortcode, bad cross-ref, missing image and front matter change each rejected in tests |
| 1 | D1-5 Asset upload | Upload → content-hash name in `assets/`, type and size checks | D1-3 | Upload commits the file; duplicate upload reuses the name; non-images rejected |
| 1 | D1-6 Editor screen | Section list (add, remove, reorder), CodeMirror with toolbar, markdown-it preview, save with `head_sha`, Excel table paste, read-only when not author or not Draft | D1-3, D1-4, D1-5 | Edit the example in the browser, five commits in history, submit v1 (Playwright) |
| 2 | D2-1 Job table and worker | `jobs` table, worker loop with `SKIP LOCKED`, max 3 attempts, `/jobs/{id}` | D1-1 | Tests: claim, retry, give up after 3 |
| 2 | D2-2 Render job, cache, exact preview | docx and PDF render, cache by (sha, template version, format), DRAFT watermark unless Approved, evidence appendix, SHA on export, section HTML preview | D2-1, D2-3 | v1 and v2 export to Word and PDF; second request hits the cache |
| 2 | D2-3 Company template v1 (Alpha tender) | `reference.docx`, Typst custom format, `_brand.yml`, versioned | D0-1 | Example renders with Alpha branding in both formats |
| 2 | D2-4 Render isolation | Render runs in a container with no network | D2-2, Docker | Test: render inside the container fails to reach the network and still succeeds |
| 2 | D2-5 Compare: sections and text | Section added / removed / moved / renamed, word-level diff (jsdiff), compare screen | D1-3 | Compare v1/v2 shows each case |
| 2 | D2-6 Compare: tables, pictures, charts, values, claims | Cell-level table diff, replaced pictures, chart spec diff, flagged numbers / dates / amounts, claim state, gaps closed, inputs supplied | D2-5 | Compare shows a changed table cell and a replaced picture |
| 3 | D3-1 Review flow | Decision (approve / return), supersede old Approved, gaps block approval, anchored comments, "changes since last reviewed" default | D1-3, D2-5 | Reviewer approves v2; v1 Approved → Superseded; approve with a gap refused |
| 3 | D3-2 AI section writer | Model wrapper (fake / Ollama / provider), outline from template (tender: from extracted requirements), parallel section writers, structured output, format check, claim checker, ≤2 regenerations → gap, inputs, one commit | D1-4, D2-1, Memory API (fake ok), claim checker (fake ok) | One click drafts the tender with fakes; regeneration limit and gap tests pass |
| 3 | D3-3 Charts | Vega-Lite spec + data → vl-convert PNG in `assets/` | D3-2 | A chart appears in the draft and in both exports |
| 4 | D4-1 Suggestions | Passage-level AI suggestion; accept = commit `suggestion accepted: …` | D3-2 | Suggest, accept, and see the commit |
| 4 | D4-2 Second template (proposal) | Another company style and document type with no new code | D2-3 | Same content renders in two company styles |
| 4 | D4-3 Backups and reconcile | Nightly job: orphan cleanup, tag check, `git bundle` backups | D2-1 | Test repo with an orphan tag is cleaned; bundle restores |
| 4 | D4-4 End-to-end demo flow | Playwright: create → generate → edit → submit → review → approve → export → new draft → compare | all | Demo rehearsal passes on a clean setup |

Each row becomes a GitHub Issue (labels: `module:documentation`, priority) and gets its own feature plan before code.

## Libraries
| Library | For | Considered instead |
|---|---|---|
| Quarto CLI (bundles Pandoc and Typst), pinned version | render, AST parsing | LaTeX (heavier; kept as fallback), docx libraries (no shared source format) |
| pygit2 | bare repos without a `git` install | GitPython (shells out to `git`), Dulwich (slower, fewer features) |
| python-statemachine | version states | hand-written transitions table (fine too; spec chose the library) |
| vl-convert-python | chart PNG/SVG without a browser | matplotlib (would mean running chart code) |
| `@codemirror/*` (v6) | source editor | Milkdown (later upgrade), Monaco (heavier) |
| markdown-it | instant preview | remark (more setup for a rough preview) |
| diff (jsdiff) | word highlights | diff-match-patch (character-level, less readable) |

Exact versions and APIs are checked against current docs in each feature plan.

## Risks and open questions
1. **Quarto, Docker and CI.** Neither is installed on this laptop yet. CI needs Quarto (official setup action) for the format check and render tests. D2-4 needs Docker.
2. **Fig 4.1 states** were chosen without the report at hand. Check them before D1-3.
3. **Windows paths and pygit2.** The repos live on disk, outside OneDrive sync, to avoid lock conflicts. `DOCUMENT_REPOS_DIR` is a setting.
4. **Templates as their own Git repo** (spec section 9) versus a folder in this repo. Decided at D2-3: a folder per version in this repo (see Changes from the spec).
9. **Template fonts**: `alpha-tender@v1` bundles its open font (Source Sans 3, SIL OFL) in `fonts/`, so PDFs look the same everywhere (Linux CI has no Arial or Georgia). The starter uses Calibri, which Typst replaces with its own font where Calibri is missing.
5. **Requirement extraction (FR-13/14)** for tender outlines belongs to the engine. Until it exists, the outline comes from the template only.
6. **Model for the demo** (spec open point 3): Ollama or fakes in development, credits for the demo run.
7. **Who designs the company template** (spec open point 2): about a day of work.
8. **Hosting** needs a persistent disk for repos, or run the demo locally.

## Decisions
- ADR needed: **0004 document storage and rendering** (Quarto Markdown + Git repo per document + Quarto/Typst rendering), written with D0-1.
- ADR needed: **0005 session and roles for the demo** (seeded users, signed cookie, no SSO), written with D1-1.
- Progress is tracked in this file's Handoff section and in feature plans, not in a separate `IMPLEMENTATION_STATUS.md`.

## Changes during build

## Handoff
- **State (2026-12-07):** PR #17 builds D0-1, D1-1 to D1-6, D2-1, D2-2 (no evidence appendix yet), D2-3, D2-5, D2-6, D3-1 and D4-3. 315 Python tests and 21 web tests pass; migrations 0001-0005 apply cleanly. Not built: D2-4 (render isolation), D3-2 (AI writer), D3-3 (charts), D4-1 (suggestions), D4-2 (second template), D4-4 (full demo flow).
- **Next steps:** team approves this plan; merge PR #17, then PR #16 (Quarto in CI, Word watermark on every page, the proposal sample, ADR-0004); open Issues for the rows not built yet.
- **Watch out for:** confirm the Fig 4.1 states against the report. On Supabase use the session pooler (5432) and turn the Data API off (contract section 11). A version with "INPUT NEEDED" can still be approved; decide whether missing inputs should block approval like gaps do.
