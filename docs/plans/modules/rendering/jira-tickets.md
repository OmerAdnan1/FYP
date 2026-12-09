# Jira tickets: M3 Rendering and export

- **Project:** KAN (PR #16 references KAN-3). Ids below (R3-xx) are plan ids; Jira assigns its own keys.
- **Estimates:** ideal developer-days for someone who knows `api/app/export/`; includes tests and docs; assumes Quarto 1.11.9 and PostgreSQL running locally, and PR #16 merged.
- **Common Definition of Done (applies to every ticket):** feature plan or `no-plan` label as AGENTS.md requires · tests first, all new branches covered · `verify` skill green (ruff, pytest, web lint/typecheck/build) · cross-org test for any new route · no document text in logs · `docs/contract.md`/`codemap.md`/`lessons.md` updated where touched · PR into `dev` with `Plan:` link, one approval, squash merge.
- **Labels used:** `module:rendering`, `area:api`, `area:engine`, `area:web`, `area:infra`, `area:docs`, `security`, `bug`, `spike`, `migration`.

---

## EPIC: M3 Rendering and export complete and demo-safe

- **Issue type:** Epic
- **Description:** Finish M3 on top of what is built (render Job, cache, stamp, templates). Fix defects F1–F6 found on 2026-12-09, add render isolation (D2-4), the evidence appendix, output validation, retention, and measured performance. Optional: exact section preview.
- **Acceptance criteria:** every ticket marked Must is Done; the demo flow exports an approved PDF and Word file with `RENDER_RUNNER=docker`, no watermark, SHA on the last line, evidence appendix present; full suite green in CI and on one Windows laptop.
- **Dependencies:** PR #16 merged.
- **Priority:** High · **Labels:** `module:rendering`
- **Estimate:** 14.5 days (without R3-12)
- **Deliverables:** tickets below; ADR-0006..0009 accepted; contract section 8 updated.
- **Definition of Done:** all child tickets Done; module plan Handoff updated.

---

## Spikes

### R3-S1 Spike: cost and safety of an exact section preview
- **Issue type:** Spike
- **Description:** Measure whether rendering one section to HTML with Quarto after each save is fast and safe enough. Technical approach: render the seed's longest section to HTML with the same extension and template (`--to html`, `embed-resources: true`), time 10 saves on a team laptop, serve the result through a throwaway route with the CSP from contract 4.1 inside `<iframe sandbox>`, try a section containing `<script>`-like text and a picture.
- **Acceptance criteria:** a short note in `docs/plans/modules/rendering/spike-preview.md` with median/max time per section on Windows, whether shortcodes render identically to export, whether the CSP breaks Quarto's HTML (fonts, styles), and a go/no-go recommendation with reasons.
- **Dependencies:** R3-03 (runner) helpful, not required.
- **Priority:** Low · **Labels:** `module:rendering`, `spike`, `area:api`
- **Estimate:** 1 day (time-boxed)
- **Deliverables:** spike note; throwaway code not merged.
- **Definition of Done:** team decides go/no-go on R3-12 in the note.

### R3-S2 Spike: Docker runner on Windows and Linux
- **Issue type:** Spike
- **Description:** Prove the container approach before building it. Technical approach: write `docker/renderer/Dockerfile` (official `ghcr.io/quarto-dev/quarto` tag 1.11.9 if it exists, else release tarball on `debian:bookworm-slim`), run the seed render with the exact flags from contract 1.4 on Docker Desktop (Windows) and Linux; time 5 runs each; check bind-mounting a Windows temp folder; confirm `socket.create_connection` fails inside.
- **Acceptance criteria:** note with image size, median render time vs local, container start overhead, any Windows path problems, and the final flag list.
- **Dependencies:** none.
- **Priority:** High · **Labels:** `module:rendering`, `spike`, `area:infra`, `security`
- **Estimate:** 1 day (time-boxed)
- **Deliverables:** spike note; Dockerfile draft.
- **Definition of Done:** R3-06 can start without open questions, or ADR-0007 is updated with the fallback.

---

## Stories and tasks

### R3-01 Use Quarto's bundled Pandoc for the format check and templates
- **Issue type:** Bug
- **Description:** `find_pandoc()` prefers a PATH `pandoc` over Quarto's bundled one; with Pandoc 3.1.3 on PATH, 4 tests fail and valid documents are rejected (ADR-0006). Technical approach: reorder candidates (configured → bundled → PATH); add a CI step that installs distro `pandoc` before tests and a step asserting the versions match.
- **Acceptance criteria:** with `/usr/bin/pandoc` 3.1.3 first on PATH, `uv run pytest` passes in full; `find_pandoc()` returns the Quarto-bundled path when Quarto is installed; unit test for the order with fake files.
- **Dependencies:** PR #16.
- **Priority:** Highest · **Labels:** `module:rendering`, `area:engine`, `bug`
- **Estimate:** 0.5 day
- **Deliverables:** `format_check.py` change, tests, CI steps, `lessons.md` line, ADR-0006.
- **Definition of Done:** common DoD.

### R3-03 Runner interface and process-tree timeout
- **Issue type:** Story
- **Description:** As an operator, I want a timed-out render to stop all its processes so the worker never fills up with stuck Pandoc/Typst. Technical approach: `api/app/export/runner.py` with `Limits`, `RunResult`, `Runner`, `LocalRunner` (new session/process group; `os.killpg` on POSIX, `taskkill /T /F` on Windows); `quarto.render(runner=…)`; `RenderFailed.code`; new code `render_timeout`; settings `RENDER_RUNNER`, `RENDER_TIMEOUT_SECONDS`.
- **Acceptance criteria:** stand-in script that spawns a child is fully gone within timeout + 2 s (Linux CI and one Windows run recorded in the PR); timeout gives Job `error_code=render_timeout` and is retried; existing export tests pass.
- **Dependencies:** R3-01.
- **Priority:** Highest · **Labels:** `module:rendering`, `area:api`
- **Estimate:** 1.5 days
- **Deliverables:** runner module, refactored `quarto.py`/`service.py`, `test_runner.py`.
- **Definition of Done:** common DoD.

### R3-14 Close the DB transaction while Quarto runs
- **Issue type:** Task
- **Description:** The handler holds its session's transaction open during the render (up to 180 s). Technical approach: commit after reading content and template; render; open a new transaction to insert the output. The Jobs service still owns the final Job commit.
- **Acceptance criteria:** a test with a fake runner asserts `db.in_transaction()` is false during `run()`; a failed render still records the Job error correctly.
- **Dependencies:** R3-03.
- **Priority:** High · **Labels:** `module:rendering`, `area:api`
- **Estimate:** 0.5 day
- **Deliverables:** `service.py` change, test.
- **Definition of Done:** common DoD.

### R3-04 Add renderer_version, duration_ms and last_served_at to render outputs
- **Issue type:** Task
- **Description:** Cache key ignores render code/extension changes (ADR-0009). Technical approach: migration `0006` adds the three columns, replaces the unique constraint, backfills `legacy`; compute `renderer_version` at worker start (contract 4.3); set `duration_ms` from `RunResult`; set `last_served_at` on download.
- **Acceptance criteria:** `alembic upgrade head && alembic check` pass; editing a file under `_extensions/quorum/` in a test changes the version and causes a re-render; downloads update `last_served_at`.
- **Dependencies:** R3-03.
- **Priority:** High · **Labels:** `module:rendering`, `area:api`, `migration`
- **Estimate:** 1 day
- **Deliverables:** migration, model, service changes, tests.
- **Definition of Done:** common DoD + whole-team approval (migration).

### R3-02 Self-healing cache and safe duplicate inserts
- **Issue type:** Bug
- **Description:** A cached row whose file is gone returns 404 forever (reproduced 2026-12-09); a racing duplicate leaves an orphan file. Technical approach: `_cached()` returns a hit only if `file_path(row).is_file()`, else deletes the row; insert inside a savepoint, on `IntegrityError` delete own file and return the existing row.
- **Acceptance criteria:** delete the file, request again → queued Job → worker → download 200; two handlers on the same key → exactly one row and one file; both Jobs report the same `render_output_id`.
- **Dependencies:** R3-04.
- **Priority:** Highest · **Labels:** `module:rendering`, `area:api`, `bug`
- **Estimate:** 1 day
- **Deliverables:** `service.py` change, tests.
- **Definition of Done:** common DoD.

### R3-05 Validate render output before storing
- **Issue type:** Task
- **Description:** Never store a broken or huge file. Technical approach: `quarto.validate(to, data, max_mb)` with stdlib only (PDF magic + `%%EOF`; DOCX zip with `word/document.xml` and `[Content_Types].xml`); codes `render_output_invalid`, `render_too_large` (not retried); setting `RENDER_MAX_OUTPUT_MB`.
- **Acceptance criteria:** unit tests for good PDF/DOCX, truncated PDF, zip missing parts, oversize; Job fails at once with the right code.
- **Dependencies:** R3-03.
- **Priority:** High · **Labels:** `module:rendering`, `area:api`
- **Estimate:** 0.5 day
- **Deliverables:** validator, tests.
- **Definition of Done:** common DoD.

### R3-06 Docker render runner with no network (D2-4)
- **Issue type:** Story
- **Description:** As the team, we want demo exports to run with no network, read-only root, non-root user and resource limits, so a hostile document or template can't reach out or exhaust the laptop (ADR-0007). Technical approach: `DockerRunner` per contract 1.4; named container per run, `docker kill` on timeout; `runner_unavailable` when the daemon isn't reachable (retried); `docker compose build renderer`; README section.
- **Acceptance criteria:** with `RENDER_RUNNER=docker` both seed documents export in both formats; docker-marked tests prove network blocked, `/` read-only, uid ≠ 0, timeout leaves no container (`docker ps -a` clean); CI job with Docker runs them.
- **Dependencies:** R3-S2, R3-03.
- **Priority:** High · **Labels:** `module:rendering`, `area:infra`, `security`
- **Estimate:** 2 days
- **Deliverables:** `DockerRunner`, Dockerfile, compose entry, CI job, README.
- **Definition of Done:** common DoD + one recorded Windows Docker Desktop run.

### R3-07 Templates may not import Typst packages or outside files
- **Issue type:** Task
- **Description:** Offline renders fail on `@preview` imports (measured), so templates must vendor what they use. Technical approach: check every `.typ` in a template for `@preview/` imports and paths leaving the folder, in `template_build` and in a test over all template folders.
- **Acceptance criteria:** fixture with `#import "@preview/cetz:0.3.4"` is refused with a clear message; `starter@v1` and `alpha-tender@v1` pass.
- **Dependencies:** none.
- **Priority:** Medium · **Labels:** `module:rendering`, `area:api`, `security`
- **Estimate:** 0.5 day
- **Deliverables:** check, tests, contract 5.3 line.
- **Definition of Done:** common DoD.

### R3-10 Evidence appendix in Word and PDF exports
- **Issue type:** Story
- **Description:** As a reviewer, I want the exported document to end with each claim, its state and its sources, so I can check the evidence offline (ADR-0008). Technical approach: `evidence.lua` in the `quorum` extension, run after includes/cross-refs, reading `claims/<key>.json` in document order, Pandoc elements only; enabled through Quorum's `_quarto.yml`; synthetic claims fixtures for the seed.
- **Acceptance criteria:** both formats show an unnumbered "Evidence" heading with sentence, state word and sources per claim, in section order; a quote containing `#set page(fill: red)`, `{{< gap >}}` and `]` appears literally; a malformed file gives the visible sentence and the export succeeds; no claims files → no appendix.
- **Dependencies:** R3-03; team approval of the claims shape (contract 4.5, `contracts/`).
- **Priority:** High · **Labels:** `module:rendering`, `area:api`, `security`
- **Estimate:** 2 days
- **Deliverables:** Lua filter, `_project_file` change, fixtures, tests, contract update.
- **Definition of Done:** common DoD.

### R3-08 Retention for render outputs in nightly reconcile
- **Issue type:** Story
- **Description:** As an operator, I want old draft exports removed so `RENDER_DIR` doesn't grow forever, while every export of a submitted, returned, approved or superseded version is kept (ADR-0009). Technical approach: `export/retention.py::sweep(db, now)` called from `maintenance/reconcile.py`; rules in contract section 3; logs counts only; setting `RENDER_KEEP_DRAFT_DAYS`.
- **Acceptance criteria:** test data with old non-head draft export, head draft export, approved export, row-without-file and file-without-row → only the eligible ones removed; report counts correct.
- **Dependencies:** R3-04.
- **Priority:** Medium · **Labels:** `module:rendering`, `area:api`
- **Estimate:** 1 day
- **Deliverables:** retention module, reconcile hook, tests, contract 4.6 update.
- **Definition of Done:** common DoD.

### R3-11 Web: show the new render error codes
- **Issue type:** Task
- **Description:** Map `render_timeout`, `render_output_invalid`, `render_too_large`, `runner_unavailable` to user messages; keep the generic default for unknown codes; regenerate API types.
- **Acceptance criteria:** Vitest case per code; a contract test fails if `service.py` has a code missing in `web/lib/jobs.ts`.
- **Dependencies:** R3-03, R3-05, R3-06.
- **Priority:** Medium · **Labels:** `module:rendering`, `area:web`
- **Estimate:** 0.5 day
- **Deliverables:** `jobs.ts`, tests.
- **Definition of Done:** common DoD.

### R3-09 Measure render performance on the demo machine
- **Issue type:** Task
- **Description:** Replace sandbox numbers (1.1–5.2 s) with demo-machine numbers. Technical approach: `api/app/export/bench.py` (seed and 20x seed, DOCX/PDF, local and docker, median of 3) and a results file.
- **Acceptance criteria:** `perf-results.md` with machine specs and the table; NFR-R3 met or the gap and decision written down.
- **Dependencies:** R3-06.
- **Priority:** Medium · **Labels:** `module:rendering`, `area:api`
- **Estimate:** 0.5 day
- **Deliverables:** script, results file.
- **Definition of Done:** common DoD.

### R3-13 Export in the end-to-end demo test, and docs
- **Issue type:** Task
- **Description:** Add "export the approved version" to `web/e2e/review-flow.e2e.ts`; fold this contract into `docs/contract.md` section 8; update `codemap.md`, `glossary.md` (Runner, Renderer version), module plan Changes and Handoff; mark ADR-0006..0009 as the team decides.
- **Acceptance criteria:** e2e downloads the approved PDF (`%PDF`, no `DRAFT` text, SHA present); docs match the code.
- **Dependencies:** R3-02, R3-06, R3-10, R3-11.
- **Priority:** High · **Labels:** `module:rendering`, `area:web`, `area:docs`
- **Estimate:** 1 day
- **Deliverables:** e2e step, docs.
- **Definition of Done:** common DoD.

### R3-12 Exact section preview (only if R3-S1 says go)
- **Issue type:** Story
- **Description:** As an author, after saving I want to see that section exactly as it will look in the export. Technical approach: `preview` Job kind, `POST /versions/{id}/sections/{key}/preview`, `GET /previews/{id}` with CSP; cache by section blob, inputs blob, template, renderer version; web shows it in `<iframe sandbox>` next to the markdown-it preview.
- **Acceptance criteria:** preview matches export for gaps, inputs, tables and pictures; Beta can't read Alpha's preview (404); a script-looking string never executes (CSP test + iframe attribute test); cached preview ≤ 1 s.
- **Dependencies:** R3-S1 go, R3-03.
- **Priority:** Low · **Labels:** `module:rendering`, `area:api`, `area:web`, `security`
- **Estimate:** 2.5 days
- **Deliverables:** routes, Job handler, web pane, tests, contract update.
- **Definition of Done:** common DoD.

---

## Traceability

| Ticket | Architecture | Contract | ADR | Defect |
|---|---|---|---|---|
| R3-01 | 2 Integrate | 1.5 `PANDOC_PATH` | 0006 | F1 |
| R3-03 | 3, 5 step 5, 7 | 1.3, 1.4, 3 | 0007 | F3 |
| R3-14 | 9 | 3 Transactions | — | — |
| R3-04 | 8 | 2.5, 4.3 | 0009 | F4 |
| R3-02 | 4, 8 | 3 Idempotency, Cache hit | 0009 | F2, F5 |
| R3-05 | 5 step 6, 7 | 2.4 validation | — | — |
| R3-06, R3-S2 | 10 | 1.4, 1.5, 3 limits | 0007 | — |
| R3-07 | 10 | 1.2 | 0007 | — |
| R3-10 | 5 step 1, 11 | 1.2 claims, 2.4 appendix | 0008 | — |
| R3-08 | 6 output lifecycle | 3 Retention, 4.2 | 0009 | F6 |
| R3-11 | 7 | 2.2, 4.4 | — | — |
| R3-09 | — | — | — | — |
| R3-12, R3-S1 | 8 preview cache, 10 | 4.1 | — | — |
| R3-13 | all | all | all | — |
