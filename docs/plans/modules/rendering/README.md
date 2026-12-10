# Render Module (M3): plan package

- **Status:** In progress (approved by the user 2026-12-09, with the changes below; ADRs 0006-0009 still need the team)
- **Module:** M3 Rendering and export (`docs/contract.md` section 8)
- **Branch:** `M3-Rendering` (from `dev`, c58b77b)
- **Written:** 2026-12-09, from the code on `dev` plus open PR #16 (`feat/15-document-templates`)

## Read this first

M3 is **not greenfield**. The render function, render Job, cache, DRAFT stamp, download route and company templates are built and tested (D2-2, D2-3). PR #16 adds the Word watermark on every page and ADR-0004. This package plans **what is left** to make M3 complete, safe and demo-ready, and fixes three defects found while inspecting it. It does not redesign what works.

## What was checked (evidence, not assumptions)

Run on 2026-12-09 in a Linux sandbox (2 vCPU, 7 GB RAM), Quarto 1.11.9, PostgreSQL 16:

| Check | Result |
|---|---|
| Full Python suite on `dev` | 315 passed, **but only once Quarto's own Pandoc is first on PATH**. With a system Pandoc 3.1.3 on PATH, 4 tests fail (see F1) |
| Quarto 1.11.9 bundles | Pandoc 3.10, Typst 0.15.1 |
| Render seed tender (6 sections), median of 3 | DOCX 1.11 s, PDF 1.69 s |
| Render 20x seed (120 sections) | DOCX 4.27 s, PDF 5.16 s (548 KB PDF) |
| Peak memory of the Quarto process tree | about 158 MB |
| Render with no network at all (`unshare -n`) | DOCX and PDF succeed, same output sizes |
| A Typst file importing `@preview/…` with no network | fails: "failed to download package" |
| Cached render whose file was deleted | export returns 404 **forever** (see F2) |
| `subprocess.run(timeout=…)` on a process that has children | the child keeps running after the timeout (see F3; shown with a stand-in script, not with a hung Quarto) |

Numbers come from a sandbox, not your Windows laptop. They set an order of magnitude for targets; re-measure on the demo machine (ticket R3-09).

## Defects found

| # | Defect | Effect | Ticket |
|---|---|---|---|
| F1 | `find_pandoc()` prefers any `pandoc` on PATH over Quarto's bundled one | The format check (save gate) and the renderer can parse the same Markdown differently. A machine with an older Pandoc rejects valid documents (`@tbl-plan points to nothing`) and builds a different `reference.docx` | R3-01 |
| F2 | The cache trusts the `render_outputs` row without checking the file exists | Once a file is lost, that version+state can never be exported again | R3-02 |
| F3 | Timeout kills only Quarto, not Pandoc/Typst under it | A stuck render leaves processes eating CPU and memory on the worker | R3-03 |
| F4 | The cache key has no renderer version | After a change to `stamp.lua`, `quorum.lua` or the Quarto pin, old cached files are served with the old look | R3-04 |
| F5 | Two workers rendering the same key: the second insert hits the unique constraint after writing its file | An orphan file on disk, and a wasted retry | R3-02 |
| F6 | Render files are never cleaned up | Every draft save that is exported adds files forever | R3-08 |

## Files

| File | What |
|---|---|
| [research.md](research.md) | Requirements discovery and market/ecosystem research |
| [technology-evaluation.md](technology-evaluation.md) | Tool comparison table and choices |
| [architecture.md](architecture.md) | Components, data flow, Mermaid diagrams, build/reuse/avoid |
| [contract.md](contract.md) | The M3 contract: input, output, execution, integration (source of truth once approved; then merged into `docs/contract.md` section 8) |
| [implementation-plan.md](implementation-plan.md) | Phases with objectives, files, acceptance criteria, risks |
| [testing-strategy.md](testing-strategy.md) | Test levels and measurable acceptance |
| [risk-register.md](risk-register.md) | Risks with owners and mitigations |
| [../../../adr/](../../../adr/) | ADR-0006 to ADR-0009, in `docs/adr/` (0004 is in PR #16; 0005 is reserved for session and roles) |
| [jira-tickets.md](jira-tickets.md) | Epic, stories, tasks, spikes |

## Where these go in the repo

`docs/plans/modules/rendering/` as a module plan folder, ADRs into `docs/adr/`. Once approved, fold `contract.md` into `docs/contract.md` section 8 and keep this folder as the plan of record (AGENTS.md: "the plan of record is the file in `docs/plans/`").

## Changes from this package (decided 2026-12-09)
This package replaced the earlier one-file plan `rendering-export.md` (removed). These decisions override the files above where they differ.

| Change | Why |
|---|---|
| **No Docker.** Build the `Runner` interface (R3-03) with `LocalRunner` only. R3-S2 and R3-06 are dropped for now; `RENDER_RUNNER` accepts only `local`. M3 is "Done" with the local runner | The user wants no Docker on the demo machine. The interface keeps a `DockerRunner` possible later without rework. ADR-0007 records this |
| Network guard without Docker: Quarto runs with a cleaned environment (only the variables it needs; proxies pointed at a closed local port; no server secrets) | Built as M3-5 (commit b21841a). It is not a sandbox: R3-07 (no `@preview` in templates) matters more without Docker |
| The render re-checks every version before Quarto runs: the format check on sections, and `document.qmd` must have Quorum's shape (allowed front matter keys, no shortcodes, only section includes). Failure: Job error `format_check_failed`, not retried; `pandoc_missing` if Pandoc can't be found | Built as M3-5. The format check alone never read `document.qmd`, so a `filters:` key in it would have run Lua code. Add both codes to the contract's error table and `web/lib/jobs.ts` (R3-11) |
| The evidence appendix is always on: `evidence=True` on every export | Decided with the user; no export option, no cache key change |
| Every export also names its version **ID**: a first line `Version <v2 \| draft v3> · ID <version uuid>` on page 1, and `Stamp` has `version_id` | Built as M3-1 (commit 94aabc0), from the M3 brief ("the title page shows the version number and the version's unique ID"). Contract 1.3 and 2.4 gain this |
| A superseded version keeps the watermark `SUPERSEDED` | Decided with the user |
| `pypdf` is a **dev** dependency (tests read PDF page 1) | Added with M3-1. Runtime code still adds no package; the technology evaluation's "avoid pypdf" stays true for validation (R3-05 uses magic bytes) |

## Changes during build
- 2026-12-09 · M3-1 and M3-5 above were built before this package was adopted; they stay.
- 2026-12-09 · R3-01 done: `find_pandoc` order is configured, Quarto's bundled, then PATH; CI installs a distro Pandoc and fails if the format check's Pandoc differs from `quarto pandoc`.
- 2026-12-09 · R3-03 done (local runner only): `api/app/export/runner.py` holds `Limits`, `RunResult`, `Runner`, `LocalRunner`, `from_settings`, `find_quarto`, `RenderFailed(code)` and the offline environment (moved from `quarto.py`). `Runner.version()` from contract 1.4 is left for R3-04, its first user. Settings `RENDER_RUNNER` (only `local`) and `RENDER_TIMEOUT_SECONDS`. Process-tree kill tested on Windows; Linux runs in CI.
- 2026-12-09 · R3-05 done: `quarto.validate()` runs inside `render()` on every output (PDF header and `%%EOF` in the last 1 KB; DOCX zip with `[Content_Types].xml` and `word/document.xml`; size limit `RENDER_MAX_OUTPUT_MB`, carried in `Limits.max_output_mb`). The render Job retries only `render_failed` and `render_timeout`.
- 2026-12-09 · R3-14 done: the render handler commits (it has written nothing) after reading the version, files and template, so no transaction or pooled connection is held while Quarto runs; storing the output uses a new short transaction.
- 2026-12-09 · R3-04 done: migration `0006` adds `renderer_version` (in the unique key; old rows `legacy`), `duration_ms` (old rows 0) and `last_served_at`; downgrade keeps the newest row per old key. `quarto.renderer_version()` hashes every file under `templates/_extensions/` (today only `quorum/`), and `LocalRunner.version()` asks `quarto --version` once per process. If Quarto is missing in the API process, `request_render` skips the cache and queues the Job, and the worker reports `quarto_missing`. `duration_ms` is measured around `quarto.render()` in the service, so `render()` still returns bytes (contract 1.3). **Needs whole-team approval (migration).**
- 2026-12-09 · R3-02 done: `_cached()` is a hit only if the file exists; otherwise it deletes the row and the version renders again. The output insert runs in a savepoint: on a unique-key clash the Job deletes its own file and returns the existing row (`cached: true`), so both Jobs give the same `render_output_id`.
- 2026-12-09 · R3-08 done: `app/export/retention.py::sweep()` runs from `reconcile.main()` after the backup; setting `RENDER_KEEP_DRAFT_DAYS` (7). Change from contract section 3: a draft export's age counts from its last download if that is later than its creation (`last_served_at`), so files people still download are kept. It visits every organization with a render folder or with rows, so a row whose whole folder is gone is still removed.
- 2026-12-09 · R3-07 done: `templates.typst_problems()` refuses `@package` imports, `plugin()` (WebAssembly runs code) and any file path in `image`/`read`/`json`/`csv`/`yaml`/`toml`/`xml`/`cbor`/`bibliography`/`include`/`import` that isn't `_template/...` or contains `..`. `template_build.build` refuses before writing anything; a test runs it over every template folder (both pass). Not checked at render time: templates are reviewed code, and the test covers every committed one.
- 2026-12-09 · R3-11 done: `web/lib/jobs.ts` explains every code the API can store: the package's `render_timeout`, `render_output_invalid`, `render_too_large`, plus `format_check_failed` and `pandoc_missing` (M3-5) and the older `internal_error` and `user_gone`. `runner_unavailable` is not added (no Docker runner). `api/tests/export/test_export_contract.py` reads every literal code in `api/app` and fails if one has no `case` in `jobs.ts`. API types unchanged (no schema change), so no regeneration.
- 2026-12-10 · Not a ticket: a second sample, `seed/documents/alpha-managed-services` (a synthetic 7-page Alpha tender to Beta with tables, a figure, inputs and gaps), and a dev tool `app/documents/load_seed.py` that loads a seed folder into the app as a Draft through the normal services (`cd api && uv run python -m app.documents.load_seed ../seed/documents/<folder>`), so exports can be tried by hand. Tests in `api/tests/documents/test_load_seed.py`.

## Handoff
- **State (2026-12-09):** package adopted. Built on `M3-Rendering`: M3-1 (version ID on page 1), M3-5 (re-check before render, offline environment). R3-01, R3-02, R3-03, R3-04, R3-05, R3-07, R3-08, R3-11 and R3-14 done.
- **Next steps (critical path without Docker):** R3-10 when the claims shape (contract 4.5) is approved; R3-11 after the new codes exist.
- **Watch out for:** the stamp filter only accepts `[A-Z ,]` watermark text; write picture paths as `assets/<name>`; don't use Quarto's brand `logo` for Typst (see `docs/context/lessons.md`).
