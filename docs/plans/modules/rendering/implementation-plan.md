# Implementation plan: M3 Rendering and export

- **Owner:** Person A (store, workflow, render), per the module plan
- **Estimates:** ideal developer-days for someone who knows this codebase, including tests and docs. Add ~30% for a teammate new to `api/app/export/`.
- **Ticket ids** match [jira-tickets.md](jira-tickets.md).

## Order at a glance

```mermaid
flowchart TD
  P0[PR #16 merged<br/>Word watermark, ADR-0004] --> T01[R3-01 One Pandoc]
  T01 --> T03[R3-03 Runner + tree kill]
  T03 --> T14[R3-14 Release DB tx]
  T03 --> T04[R3-04 renderer_version migration]
  T04 --> T02[R3-02 Cache self-heal]
  T03 --> T05[R3-05 Output validation]
  S2[R3-S2 Docker spike] --> T06[R3-06 Docker runner]
  T03 --> T06
  T06 --> T07[R3-07 No @preview rule]
  T04 --> T08[R3-08 Retention]
  T05 --> T11[R3-11 Web codes]
  T03 --> T10[R3-10 Evidence appendix]
  S1[R3-S1 Preview spike] -->|go| T12[R3-12 Section preview]
  T06 --> T09[R3-09 Perf baseline]
  T02 & T06 & T10 & T11 --> T13[R3-13 E2E + docs]
```

Critical path for the demo: **PR #16 → R3-01 → R3-03 → R3-04 → R3-02 → R3-06 → R3-13**. R3-10 needs the claims file shape approved (contract 4.5) but not M5 itself. R3-12 is optional.

---

## Phase 1: Foundation

**Objective:** one trustworthy toolchain before changing anything else.
- **Approach:** merge PR #16. Change `format_check.find_pandoc()` to prefer Quarto's bundled Pandoc (`<quarto>/bin/tools/<arch>/pandoc[.exe]`), then `PANDOC_PATH`, then PATH only when Quarto isn't installed. Add a startup check in the worker and a CI step that the format-check Pandoc version equals `quarto pandoc --version`.
- **Files:** `engine/src/quorum_engine/format_check.py`, `api/app/export/template_build.py` (uses `find_pandoc`), `.github/workflows/ci.yml`, `docs/context/lessons.md`.
- **Dependencies:** PR #16.
- **Deliverables:** R3-01.
- **Acceptance:** with a system Pandoc 3.1.3 first on PATH and Quarto 1.11.9 installed, the full suite passes (today: 4 failures). CI prints both versions and fails if they differ.
- **Risks:** Windows path of the bundled Pandoc differs (`tools\pandoc.exe` vs `tools/x86_64/pandoc`): already in `find_pandoc`'s candidate list, so reorder, don't rewrite.

## Phase 2: Core (runner)

**Objective:** separate "how Quarto is run" from "what is rendered", and make timeouts actually stop the work.
- **Approach:** new `api/app/export/runner.py` with `Limits`, `RunResult`, `Runner` protocol, `LocalRunner`, `from_settings()`. `quarto.render()` takes `runner=` instead of `quarto=`. `LocalRunner` uses `Popen(start_new_session=True)` on POSIX and kills the group with `os.killpg`; on Windows `CREATE_NEW_PROCESS_GROUP` and `taskkill /T /F /PID`. `RenderFailed` gains a `code`. Timeout raises `render_timeout`. Handler commits/closes the DB transaction before running (R3-14).
- **Files:** `api/app/export/runner.py` (new), `quarto.py`, `service.py`, `config.py`, tests in `api/tests/export/test_runner.py`.
- **Dependencies:** Phase 1.
- **Deliverables:** R3-03, R3-14.
- **Acceptance:** a fake "quarto" script that spawns a long-lived child is killed with its child within `timeout + 2 s` on Linux and Windows; existing 64 export/job tests pass unchanged apart from the `runner=` argument.
- **Risks:** Windows process-tree kill is the least tested path → test on a team laptop, not only CI.

## Phase 3: Input hardening

**Objective:** nothing outside the commit and Quorum's own files can influence a render.
- **Approach:** add a template check (in `template_build` and a test over every `templates/*/v*/`) that refuses `#import "@preview/` and `#include` of paths outside the template folder in `page.typ`/any `.typ`. Keep the existing path refusals. Read `claims/*.json` only inside the Lua filter (Phase 4), never in Python.
- **Files:** `api/app/export/template_build.py`, `api/tests/export/test_templates.py`.
- **Dependencies:** none (can run in parallel with Phase 2).
- **Deliverables:** R3-07.
- **Acceptance:** a template fixture with `#import "@preview/cetz:0.3.4"` fails the check with a clear message; both real templates pass.
- **Risks:** low.

## Phase 4: Rendering features

**Objective:** isolation for the demo (D2-4) and the evidence appendix.

**4a. Docker runner (R3-S2 then R3-06)**
- **Approach:** spike first: build `docker/renderer/Dockerfile` (pinned Quarto 1.11.9 from the official image if a matching tag exists, else the release tarball on `debian:bookworm-slim`, plus `fonts-*` not needed because templates bundle fonts), measure container start overhead on Windows Docker Desktop and Linux, check bind-mount behaviour on Windows paths. Then implement `DockerRunner` with the exact flags in contract 1.4 and a named container per run (`quorum-render-<job id>`) so a timeout can `docker kill` it.
- **Files:** `docker/renderer/Dockerfile` (new), `api/app/export/runner.py`, `docker-compose.yml` (a `build`-only service so `docker compose build renderer` makes the image), `README.md`.
- **Acceptance:** with `RENDER_RUNNER=docker`: both seed documents render to DOCX and PDF; a test inside the container proves `socket.create_connection(("1.1.1.1", 443))` fails; a template importing `@preview` fails offline (measured behaviour today). Test is marked `docker` and skipped when Docker isn't reachable, **never skipped in a dedicated CI job**.
- **Risks:** Docker Desktop start-up overhead could push export time past NFR-R3 → measure in the spike; if over budget, keep `local` for interactive exports and use `docker` for approved/submitted exports only (decision recorded in ADR-0007 "Changes").

**4b. Evidence appendix (R3-10)**
- **Approach:** `templates/_extensions/quorum/evidence.lua`, a `Pandoc(doc)` filter that runs after includes, reads `claims/<key>.json` for each `{#sec-<hex>}` heading in order (key = `s-<hex>`), and appends an unnumbered `Evidence` section built only from Pandoc elements. Switched on by `quorum-render.evidence: true` in Quorum's `_quarto.yml`. Malformed file → one visible sentence for that section.
- **Files:** `evidence.lua` (new), `_extension.yml`, `quarto.py` (`_project_file`), seed fixtures `seed/documents/alpha-tender/claims/*.json` (hand-written, synthetic), tests.
- **Dependencies:** team approval of contract 4.5 shape (`Claim`, `ClaimState` in `contracts/`). Not M5 code.
- **Acceptance:** seed with two claims files renders an `Evidence` heading in both formats listing each sentence, its state word and each source; a quote containing `#set page(fill: red)` or `]` `[` appears as literal text in the PDF; a broken JSON file yields the visible sentence and the render still succeeds.
- **Risks:** filter ordering with Quarto's include/crossref filters → run it at `at: post-quarto` so includes and cross-references are resolved first; the first test of R3-10 confirms Quarto 1.11.9 honours that position for an extension filter.

## Phase 5: Output

**Objective:** never store or serve a broken file; make the cache correct across code changes.
- **Approach:** `validate(to, data, limits)` in `quarto.py` (magic bytes, zip parts, size). Migration `0006`: add `renderer_version`, `duration_ms`, `last_served_at`; new unique constraint; backfill `legacy`. Compute renderer version once per worker start (contract 4.3).
- **Files:** `quarto.py`, `models.py`, `api/migrations/versions/0006_*.py`, `service.py`.
- **Dependencies:** Phase 2.
- **Deliverables:** R3-04, R3-05.
- **Acceptance:** truncated PDF bytes and a zip without `word/document.xml` are rejected with `render_output_invalid`; a change to `stamp.lua` changes `renderer_version` and the next request re-renders; `alembic upgrade head && alembic check` pass in CI.
- **Risks:** migration touches a shared table → whole-team approval (AGENTS.md).

## Phase 6: Integration

**Objective:** the web app and other modules see the new behaviour.
- **Approach:** add the new codes to `web/lib/jobs.ts` (`render_timeout`, `render_output_invalid`, `render_too_large`, `runner_unavailable`); regenerate `api-types.ts`; add an export step to the Playwright review-flow test (export approved PDF, check `%PDF` and no `DRAFT` text). Update `docs/contract.md` section 8, `codemap.md`, `glossary.md` ("Renderer version", "Runner").
- **Files:** `web/lib/jobs.ts`, `web/lib/jobs.test.ts`, `web/e2e/review-flow.e2e.ts`, docs.
- **Deliverables:** R3-11, R3-13.
- **Acceptance:** `npm run lint typecheck build` pass; Vitest covers each new code; e2e exports and checks the approved PDF.

## Phase 7: Resilience

**Objective:** recover from lost files, duplicates and growth.
- **Approach:** cache lookup checks `path.is_file()`; stale row deleted and a Job queued. Wrap the insert in a savepoint; on `IntegrityError` delete own file, select existing row. `retention.sweep()` called from `maintenance/reconcile.py` (rules in contract section 3). Set `last_served_at` on download.
- **Files:** `service.py`, `api/app/export/retention.py` (new), `maintenance/reconcile.py`, tests.
- **Deliverables:** R3-02, R3-08.
- **Acceptance:** the probe that reproduced F2 (delete file, request again) now returns a queued Job and a downloadable file after the worker runs; two handlers racing on one key leave one row and one file; sweep removes an old non-head draft export and keeps approved ones.

## Phase 8: Performance

**Objective:** honest numbers on the demo machine; optional preview.
- **Approach:** R3-09 records `duration_ms` per output and adds an `engine-eval`-style script `api/app/export/bench.py` (seed and 20x seed, both runners, median of 3). R3-S1 measures per-save HTML preview cost and its security setup; the team decides go/no-go. R3-12 builds it only on "go".
- **Acceptance:** a results table committed to `docs/plans/modules/rendering/perf-results.md` with machine specs; NFR-R3 met or the gap explained.
- **Risks:** Windows + Docker Desktop may be several times slower than the sandbox numbers (1.1–5.2 s) → the reason to measure, not assume.

## Phase 9: Testing

Runs inside each ticket (test first, per `tdd`). See [testing-strategy.md](testing-strategy.md). Exit gate: full `verify` skill green; docker-marked tests green in their CI job; Windows laptop run recorded.

## Phase 10: Docs and release

- ADR-0006..0009 status `Accepted` by the team; contract merged into `docs/contract.md`; module plan "Changes during build" and Handoff updated; `lessons.md` gets the Pandoc-on-PATH and Typst-package lessons.
- Release: PR into `dev` per ticket (Conventional Commits, plan link). M3 is "Done" when every Must ticket is merged and the demo export runs with `RENDER_RUNNER=docker`.

## Effort summary

| Ticket | Days | Priority |
|---|---|---|
| R3-01 One Pandoc | 0.5 | Highest |
| R3-03 Runner + tree kill | 1.5 | Highest |
| R3-14 Release DB tx | 0.5 | High |
| R3-04 renderer_version migration | 1 | High |
| R3-05 Output validation | 0.5 | High |
| R3-02 Cache self-heal + duplicates | 1 | Highest |
| R3-S2 Docker spike | 1 | High |
| R3-06 Docker runner | 2 | High |
| R3-07 No `@preview` rule | 0.5 | Medium |
| R3-08 Retention | 1 | Medium |
| R3-10 Evidence appendix | 2 | High |
| R3-11 Web codes | 0.5 | Medium |
| R3-09 Perf baseline | 0.5 | Medium |
| R3-13 E2E + docs | 1 | High |
| R3-S1 Preview spike | 1 | Low |
| R3-12 Section preview (conditional) | 2.5 | Low |
| **Total, without R3-12** | **14.5** | |
