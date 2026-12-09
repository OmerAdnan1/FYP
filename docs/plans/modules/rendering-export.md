# Module plan: M3 Rendering and export

- **Status:** In progress
- **Owners:** <names>
- **Source:** M3 Rendering and export module plan (Wave 2, 7 Dec 2026, Jira KAN-7). This file turns it into Issues for this repo; when the two differ, "Changes from M3" says why.
- **Parent plan:** [documentation.md](documentation.md) (rows D2-2, D2-3, D2-4). The spec: [documentation-spec.md](documentation-spec.md), render job section.
- **Report refs:** Fig 4.1 (version states), G-15 (document text is data), rule 7 (Jobs), Ch5
- **Last updated:** 2026-12-09

<!-- Status: Draft → Approved (whole team) → In progress → Done -->

## Goal
Turn any saved version of a Quorum document into a branded Word (DOCX) file and a PDF that a person can download and send. Every file shows which version it is (number and unique ID on the title page) and whether it was approved (a watermark on every page unless it is the approved version). Every export ends with an evidence appendix built from the version's claims. **Done at the demo:** both samples (Alpha tender, Alpha proposal) export to DOCX and PDF with Alpha branding; the draft carries the watermark and the approved version of the same document does not; both files open in Word and in a normal PDF viewer.

## Already built (on `dev` since PR #17)
| M3 item | State | Where |
|---|---|---|
| 4.1 Render to DOCX and PDF with the company template | Built | `api/app/export/quarto.py`, `templates.py`, `templates/` |
| 4.1 Version on the file | Partly: a **last line** with version, state and commit SHA. Not on the title page, no version ID | `templates/_extensions/quorum/stamp.lua` |
| 4.2 Watermark | PDF: every page. Word: banner only here; every page is on M1's branch `feat/15-document-templates` | `stamp.lua`, M1 PR |
| 4.3 Evidence appendix | Not built | — |
| 4.4 Cache by (commit, template, format, state) | Built and tested | `export/service.py`, `render_outputs` (migration 0004) |
| 4.5 No code, no outside files | Partly: `--no-execute`, Quorum writes `_quarto.yml`, the format check refuses code cells, raw blocks, URL images and unknown shortcodes at save time | `quarto.py`, `engine/.../format_check.py` |
| 4.5 No network | Not built | — |
| 4.6 Org isolation, failed render retried by the Job worker, write-then-rename (no half file) | Built and tested | `export/service.py`, `jobs/` |

So M3 is mostly about finishing: the title page stamp, the appendix, network safety, and tests that prove every "Done when" in M3.

## Changes from M3
| Change | Why |
|---|---|
| The evidence appendix is **always on**, not a choice at export time | Decided 2026-12-09. No extra route option, no change to the cache key; reviewers always see evidence. A version with no claims gets no appendix |
| A superseded version says **SUPERSEDED**, not "Draft, not approved" | Decided 2026-12-09. It was approved once; calling it a draft is wrong. It still carries a watermark, so it can't pass as current |
| "No network" is done **without Docker** (D2-4 in the parent plan is replaced by M3-5 below) | Decided 2026-12-09. Input checks before render plus an offline process environment; the leftover risk is listed below |
| "Only people who can see the document" means the user's organization | Quorum has no per-document sharing yet; every member of an org can see its documents. Revisit if sharing is added |
| Watermark text stays upper case ("DRAFT, NOT APPROVED") | Same words as M3; the stamp filter only accepts `[A-Z ,]` so a document can't inject markup |

## Out of scope
Editing in Word and re-importing it. Paid export services. Docker or container isolation. Per-document permissions. Charts (D3-3) and the second company style (D4-2), which M1 and M12 own.

## Components
| Component | Folder | Owner | Talks to |
|---|---|---|---|
| Render service and routes | `api/app/export/` | <name> | versions service, jobs, templates |
| Quarto wrapper | `api/app/export/quarto.py` | <name> | Quarto CLI |
| Stamp and appendix filters | `templates/_extensions/quorum/` | <name> | Quarto (Lua) |
| Evidence appendix builder | `api/app/export/appendix.py` (new) | <name> | the version's `claims/*.json` |

## Contracts
Reads the claim shape (`Claim`: id, section key, state, evidence refs) that D1-4 / the claim checker define in `contracts/`. M3 adds no contract types. Until the claim checker exists, the appendix reads the `claims/*.json` files in the seed samples (fake until ready).

## Data
No new tables. `render_outputs` (migration 0004) stays as is: the appendix is always on, so the cache key doesn't change. The stamp change in M3-1 means files rendered before it are out of date: clear `RENDER_DIR` in dev once it merges (no production data yet).

## API surface
No new routes.
| Method | Path | Purpose |
|---|---|---|
| POST | `/versions/{id}/render?format=docx\|pdf` | Queue an export (Job); a cache hit returns a finished Job |
| GET | `/jobs/{id}` | Poll; the result names the render output, or the error code |
| GET | `/render-outputs/{id}/file` | Download; 404 for other organizations |

## Background jobs
`render` Job (exists): max 3 attempts with 30 s and 2 min waits. Known failures (`quarto_missing`, `template_missing`, `version_not_found`, and new: `format_check_failed`) give up at once. After a Job gives up, asking again queues a new Job (that's the user's "retry").

## Report rules
| Rule | How it applies |
|---|---|
| 1 org_id | Every render query filters by the session's `org_id` (exists, tested). Appendix reads only the version's own files |
| 2 submitted never changes | Render reads the version at its commit SHA; it never writes to the repo |
| 3 claim states | The appendix prints the stored state; it never upgrades one. Only Supported, Partial, Conflict, Gap are shown |
| 4 missing input | `{{< input >}}` renders as a visible "INPUT NEEDED" box (exists) |
| 5 drafts never evidence | The appendix lists evidence refs; it never uses export output as evidence or sends it to Memory |
| 6 document text is data | Format check re-runs before render; claim text in the appendix is escaped as plain text, never markup |
| 7 jobs and timeouts | Render is a Job; Quarto has a 180 s timeout; 3 attempts |
| 8 logs | Job logs hold ids, states and error codes only (exists) |
| 9 humans decide | n/a: rendering decides nothing |

## Phases and Issues
| Phase | Issue | Outcome | Depends on | Done when |
|---|---|---|---|---|
| 1 | M3-1 Title page stamp (done 2026-12-09) | The title page shows the version number, the version's ID (UUID) and the commit SHA, in Word and PDF. The last line stays | — | Test: a rendered draft and an approved version each carry their own number and ID on page 1 (DOCX: first paragraphs of `document.xml`; PDF: text of page 1) |
| 1 | M3-2 Both samples, both formats | The proposal sample and Word every-page watermark come from M1; tests render both samples to both formats | M1 PR (`feat/15-document-templates`) merged | Test: 2 samples × 2 formats render; DOCX is a valid zip with `word/document.xml`; PDF starts `%PDF-` and ends `%%EOF`. Manual: open each in Word and a PDF viewer (in the demo rehearsal) |
| 1 | M3-3 Draft vs approved, same document | One document, v1 approved and v2 draft, exported in both formats | M3-2 | Test: v2's DOCX headers and PDF hold the watermark; v1's hold none; a superseded version says SUPERSEDED |
| 2 | M3-4 Evidence appendix | `appendix.py` reads `claims/*.json` at the version's commit and writes an "Evidence" section (claim, state, source, version, page) before render. Seed samples get a claims file | M3-1 | Test: a sample with three claims exports with an appendix listing those three with the right source, version and page; no claims gives no appendix; claim text with Markdown or shortcode syntax prints as text |
| 2 | M3-5 Render safety without Docker (done 2026-12-09) | Before render: re-run the format check on the version (refuse with `format_check_failed`). During render: Quarto gets a cleaned environment (only `PATH`, `HOME`/`USERPROFILE`, temp vars; proxy vars set to an unreachable address) so a stray fetch fails fast | — | Tests: a code cell, a raw Typst block, an `include` of an outside file, a URL image, a `../` path each fail the Job with `format_check_failed` and produce no file; a render runs with the cleaned environment (env asserted with a fake Quarto) |
| 2 | M3-6 Access and failure, end to end | Fill the test gaps in 4.6 | — | Tests: another org gets 404 on render and download (exists); a forced failure ends with the error code and no output row or file; asking again after that succeeds |

Each row becomes a Jira/GitHub Issue and gets a feature plan before code.

## Libraries
No new runtime dependencies. DOCX checks use `zipfile` and `xml.etree` (standard library). Reading text out of a PDF (M3-1, M3-3) may need `pypdf` as a **dev** dependency; the Issue's plan decides, checking first how the existing PDF tests read the stamp. Considered instead: checking the Typst source Quarto writes before the PDF.

## Risks and open questions
- **No-Docker network safety is weaker.** Quarto, Pandoc and Typst could still reach the network if a feature we don't block fetches something (for example Typst `@preview` packages, which only raw Typst could ask for, and the format check refuses raw blocks). A Windows Firewall outbound rule for `quarto.exe`, `pandoc.exe` and `typst.exe` would close this without Docker, but needs admin rights on the demo machine: decide before the demo.
- **Title page in Word.** Quarto's DOCX title block comes from `reference.docx`; adding lines to it may need a change to M1's templates. Coordinate with M1's owner.
- **Claims file shape.** Until the claim checker (D3-2) lands, the appendix reads the shape in the spec (`claims/s-<key>.json`). If D3-2 changes it, M3-4 follows.
- **Stale cache after M3-1.** Files rendered before the stamp change have the old stamp; clear `RENDER_DIR` once (dev only).
- Is "page" in the appendix the page of the source document (from Memory's evidence ref) or of the export? Assumed: the source's page.

## Decisions
- Appendix always on; superseded says SUPERSEDED; no Docker (all 2026-12-09, recorded above).
- Plan approved by the user 2026-12-09; built on branch `M3-Rendering`.
- ADR needed: "render safety without containers" (records the no-Docker choice and the firewall option).

## Changes during build
- 2026-12-09 · M3-1: the version line is the first block of the body, right under the title and subtitle on page 1. Word has no separate title page in Quarto's DOCX output, so "title page" means page 1. `pypdf` added as a dev dependency to read PDF page 1 in tests.
- 2026-12-09 · M3-5: the render also checks `document.qmd` (`layout.document_problems`): only the front matter keys Quorum writes (title, subtitle, quorum, toc, number-sections), no shortcodes in it, and only section include lines in the body. Why: the format check reads sections only, so a `filters:` key would have run Lua code and an extra include could read an outside file. New Job error code `pandoc_missing` when the re-check can't run. The cleaned environment also drops the server's secrets (database URL, keys), not only the proxies.

## Handoff
- **State (2026-12-09):** M3-5 done: render re-checks the version (`export/service._check_safe_to_render`) and runs Quarto with `_offline_environment()`; 7 tampered-repo cases refused with `format_check_failed`. M3-1 done: `Stamp.version_id`, `quorum-render.version-id`, first line "Version <n> · ID <uuid>" from `stamp.lua`; tests in `api/tests/export/` (committed).
- **Next steps:** M3-6 (no dependencies); write the ADR "render safety without containers"; M3-2 and M3-3 after M1's PR merges; M3-4 after M3-1.
- **Watch out for:** the stamp filter only accepts `[A-Z ,]` watermark text; write picture paths as `assets/<name>`; don't use Quarto's brand `logo` for Typst (see `docs/context/lessons.md`).
