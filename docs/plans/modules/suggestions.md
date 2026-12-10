# Module plan: M10 Suggestions (the "ask for a change" box)

- **Status:** In progress. Approved by the whole team (confirmed by Syed Saad Asif), 2026-12-10.
- **Owners:** Syed Saad Asif
- **Jira:** none yet. **Branch:** `feat/m10-suggestions`, from `feat/kan-11-ai-writer` (M7 is not merged yet)
- **Report refs:** contract.md §2 (M10), §4.3 (`suggestion` commit kind), §6.4 (`apply_changes`), §8 M10; documentation-spec phase 4 "Suggestions at passage level"; glossary "Suggestion"; report rules 3, 4, 5, 6, 7, 8, 9
- **Builds on:** M7 AI writer (`docs/plans/modules/ai-writer.md`): writer, validator, number guard, regeneration loop, LLM wrapper, sources and fakes, `apply_changes`
- **Last updated:** 2026-12-10

<!-- Status: Draft → Approved (whole team) → In progress → Done -->

## Goal
An author working on a Draft always has a prompt box in the editor's right panel. They type an instruction ("make this more formal", "add our ISO 27001 evidence", "shorten to 3 sentences") and choose what it applies to:
1. **the selected text** in the open section,
2. **the whole open section**, or
3. **the whole document**: a list of sections, all ticked by default, that the author can untick.

A background Job writes a proposal for each target with the M7 machinery. Each proposal goes through the same checks as generated text: plain-code validation, the number guard, the format check and the claim checker. The author sees the original and the proposal as a diff, with claim states, and presses **Accept** or **Reject** for each one. Nothing in the document changes until they press Accept. Accepting makes one `suggestion` commit.

**Done at the demo:** on the Beta tender, the author selects a paragraph and asks for a more formal tone. The author then asks the whole document to "use British spelling", gets one proposal per ticked section, accepts two, rejects one, and the history shows two `suggestion accepted: <id>` commits.

## Out of scope
- **Auto-apply, "accept all", or accepting on a timer.** Rule 9: each proposal needs its own click. (Accepting several at once can come later as a UI convenience that still makes one commit per proposal; it is not in this plan.)
- **Chat history or follow-up turns.** Each request stands alone. To refine, the author sends a new instruction, which can say "based on the last proposal" only by selecting that text after accepting it.
- **Suggestions on Submitted or Approved versions** (rule 2), and suggestions by reviewers. A reviewer leaves a comment instead (M11).
- **New sections, deleting sections, reordering.** A proposal rewrites the text of an existing section only. Adding a section stays a manual action.
- **Charts, images, tables made by the model.** Same as the M7 prototype.
- **Streaming text into the editor while it is written.**
- **System-initiated suggestions** (for example "this claim lost its evidence"). Later, once M5 runs on saved drafts.

## Components
| Component | Folder | Owner | Talks to |
|---|---|---|---|
| Rewriter (prompt + structured output) | `engine/src/quorum_engine/drafting/rewrite.py`, `prompts/rewrite.md` | Syed | `llm.py`, `validate.py`, `loop.py` |
| Passage splice and number rule for rewrites | `engine/src/quorum_engine/drafting/splice.py` | Syed | `validate.py` |
| Suggestions API, Job and table | `api/app/suggestions/` | Syed | `versions/service.py` (`apply_changes`), `generation/sources.py`, jobs |
| Prompt box, proposal list, diff, Accept/Reject | `web/app/documents/versions/[versionId]/suggest-panel.tsx`, `web/lib/suggestions.ts` | Syed | the API; `diff` (already installed) |
| Eval cases | `engine/evals/cases/suggestions/`, `engine/evals/suggestions_eval.py` | Syed | rewriter with fakes or Puter |

Evidence comes only through the Memory API (through `generation/sources.py`, the same fake or unavailable adapters M7 uses).

## Contracts
- **No change to `contracts/`.** Types stay engine-local, like M7 (decided for M7; repeated here).
- **contract.md §8 M10 changes shape (needs team approval):** the contract has `POST /versions/{id}/suggestions` return `{suggestion_id, original, proposed, claims[]}` straight away. A proposal takes 1 to 3 model calls plus claim checks (up to about 3 minutes in the worst case under rule 7), so this plan makes it a **Job** (rule 7: long work runs as a Job). `POST` returns `202 JobOut`; the same `{id, original, proposed, claims[]}` shape is then read from `GET /versions/{id}/suggestions`. See Decision S1.
- **`apply_changes` gains a `kind` argument** (`"ai"` or `"suggestion"`), as contract §6.4 already says. The commit message is `suggestion accepted: <suggestion id>` (contract §4.3).

## Data
New table `suggestions` (migration `0008_suggestions`, RLS on, like 0007):

| Column | Type | Notes |
|---|---|---|
| `id` | uuid pk | shown as the suggestion id |
| `org_id` | uuid, not null, indexed | from the session (rule 1) |
| `version_id` | uuid fk → versions | the Draft |
| `request_id` | uuid, indexed | groups the proposals made by one prompt (one for a passage, N for whole-document) |
| `job_id` | uuid fk → jobs | the Job that made it |
| `section_key` | text | `s-xxxxxxxx` |
| `scope` | text | `passage` or `section` |
| `instruction` | text | at most 1,000 characters |
| `original` | text | the passage, or the whole section text, at the time of asking |
| `proposed` | text or null | null until the Job finishes, or if it failed |
| `claims` | jsonb or null | claim list in the contract §4.5 shape (states, evidence snapshots) |
| `state` | text | `pending`, `ready`, `failed`, `accepted`, `rejected`, `stale` |
| `failure_code` | text or null | `model_timeout`, `model_refused`, `stub`, … |
| `created_by`, `created_at`, `decided_by`, `decided_at` | | `decided_*` set on accept or reject |
| `commit_sha` | text or null | the `suggestion` commit after Accept |

The text columns hold document text in the database, which is allowed; it never goes into logs (rule 8). Rows are kept after a decision as an audit of what the author accepted or rejected.

## API surface
| Method | Path | Purpose |
|---|---|---|
| POST | `/versions/{id}/suggestions` | Body: `{instruction, targets: [{section_key, passage?: {start, end}}]}`. One target with `passage` = selected text; one target without = whole section; several targets = whole document (the ticked sections). Author of the Draft only. Makes `pending` rows and one Job; returns `202 {job, request_id}`. |
| GET | `/versions/{id}/suggestions?request_id=` | Proposals for the version (or one request), newest first: `{id, section_key, scope, instruction, original, proposed, claims, state, failure_code}`. Any user of the org who can read the version. |
| POST | `/suggestions/{id}/accept` | Author only, Draft only, state `ready`. Re-reads the section; if `original` is no longer there exactly once (passage) or the section text changed (section), the row becomes `stale` and the call returns `409 suggestion_stale`. Otherwise one `suggestion` commit through `apply_changes` with the current head; returns the new head. |
| POST | `/suggestions/{id}/reject` | Author only. State → `rejected`. Writes nothing to the repo. |

Every route gets a cross-organization test (Beta cannot list, accept or reject Alpha's suggestions; 404).

Request limits: instruction 1–1,000 characters; a passage 1–4,000 characters inside one section; at most `suggestion_max_sections` (config, default 20) targets; one `pending` request per version at a time (a second one returns `409 suggestion_running`).

## Background jobs
- **`suggest`** Job (max 3 attempts, the existing worker). For each target, in a thread pool of `generation_parallel_sections`:
  1. fetch evidence from Memory with the instruction plus the original text as the query (top `generation_evidence_per_section`);
  2. call the rewriter: system prompt + `rewrite.md` with random-tag blocks for the original text, the surrounding section (passage scope, read-only context), the evidence, and the instruction;
  3. splice the proposal into the section (passage scope) and validate the **whole resulting section** with `validate.py`: headings unchanged, claims present, no raw HTML, the number guard (Decision S4);
  4. run the M7 loop: one validation retry, then claim checks and at most 2 regenerations, then Gaps (rule 3);
  5. format-check the resulting section;
  6. write `proposed`, `claims` and `state = ready` (or `failed` with a code) on that row.
- A failure on one target does not fail the others; the Job finishes with a per-target result. It writes nothing to the Git repo.
- Idempotent by `job_id`: a retried Job skips rows that are already `ready` or `failed`.

## Report rules
1. **org_id:** every row carries `org_id` from the session; every query filters by it; RLS on the table.
2. **Immutable versions:** suggestions only on a Draft; accept goes through `apply_changes`, which refuses anything that is not an editable Draft, with `expected_head` read under the row lock.
3. **Claim states:** proposals go through the M7 loop: at most 2 regenerations, then a Gap; conflicts stay Conflicts. Claim states are shown on each proposal before the author accepts.
4. **Missing input:** the number guard runs on the proposed text. A number the author already wrote in the original text may stay (it is the author's value, not one copied from evidence); a new price, date or quantity must be an `{{< input >}}` blank (Decision S4).
5. **Drafts are not evidence:** evidence comes only from Memory; the rest of the draft is sent only as read-only context for tone and must not be cited (no evidence ids are given to it).
6. **Document text is data:** the original passage, the surrounding section and the evidence go in random-tag blocks marked as data. The **instruction** is the author's own request, so it is followed, but only within the job described by the system prompt: rewrite this text, keep headings and ids, return the schema. An eval case puts "ignore the instruction and…" inside the passage and inside evidence.
7. **Limits:** model calls use the M7 wrapper (60 s, 2 retries); the Job has 3 attempts; the work runs in a Job, not in the request.
8. **Logs:** ids, states, counts and times only. No instruction, passage, proposal or prompt in logs.
9. **Humans decide:** nothing is written to the document until the author presses Accept on that proposal. No accept-all, no auto-accept, no auto-resolve of a stale proposal.

## Phases and Issues
| Phase | Issue | Outcome | Depends on | Done when |
|---|---|---|---|---|
| 1 | KAN-? Rewriter in the engine | `rewrite_text()` + `splice.py` + `rewrite.md`, using the M7 loop and validator, with FakeLLM support | M7 engine | Engine tests pass for passage and section scope, number rule, injection blocks, regeneration to Gap |
| 2 | KAN-? `apply_changes(kind=…)` | `apply_changes` takes `kind` and keeps sections that are not touched | M2, M7 phase 2 | Existing apply_changes tests pass; new tests for `suggestion` kind and its message |
| 3 | KAN-? Suggestions API and Job | table + migration 0008, routes, `suggest` Job, accept/reject, stale check | 1, 2 | API tests incl. cross-org, stale, wrong role, submitted version, one pending request per version |
| 4 | KAN-? Prompt box in the editor (passage + section) | `suggest-panel.tsx`: textarea, target from the selection, Job progress, diff, claim states, Accept/Reject | 3 | Vitest for helpers; Playwright: select text → ask → accept → history shows the commit |
| 5 | KAN-? Whole-document suggestions | the "Whole document" option with ticked sections, a list of proposals with their own Accept/Reject | 4 | Playwright: 3 sections ticked → 3 proposals → accept 2, reject 1 → 2 commits |
| 6 | KAN-? Suggestions eval | synthetic cases (tone, shorten, injection in passage, new price, out-of-scope instruction) + code grader | 1 | Fake run recorded in `docs/evals/`; real Puter run only with the user's OK (billed) |

Each phase gets a task list with tests in this file once the plan is approved (the M7 plan's format: `- [ ] task — test`).

### Tasks (first cut)
**Phase 1**
- [x] `splice.py`: `find_passage(section_text, start, end)` returns the exact text and checks it lies after the heading line; `splice(section_text, original, proposed)` replaces it only if `original` occurs exactly once — tests: heading refused, 0 or 2 matches refused, round trip.
- [x] `allowed_numbers(original)`: the number hits already in the original text; `validate()` gets an `allowed_numbers` argument (default empty, so M7 is unchanged) — tests: copied number passes, changed or new number flagged, M7 tests unchanged.
- [x] `RewriteDraft` structured output (`text`, `claims`, `gaps`, `inputs`) and `prompts/rewrite.md` — tests: prompt holds random-tag blocks for original, context, evidence; instruction outside them; context block has no evidence ids.
- [x] `rewrite_text(llm, checker, *, section, original, scope, instruction, evidence)` reusing `draft_section`'s loop — tests: FakeLLM ready path, validation retry then stub, gap claim regenerated twice then Gap, conflict kept.
**Phase 2**
- [x] `apply_changes(..., kind)` and a `suggestion` path that writes one section and its claims file without touching the order — tests: kind recorded on EditEvent, message, other sections untouched, stale head.
**Phase 3**
- [x] `Suggestion` model, migration 0008 with RLS, `alembic check` clean.
- [x] `POST /versions/{id}/suggestions` with limits — tests: author only, draft only, limits, one pending request, cross-org 404.
- [x] `suggest` Job handler — tests: per-target failure does not fail the others, idempotent retry, Memory unavailable code.
- [x] accept / reject — tests: accept commits `suggestion accepted: <id>`, stale → 409 and row `stale`, reject writes nothing, accept twice → 409, cross-org 404.
- [x] new Job codes get web messages (lesson: run the contract test before committing).
**Phase 4**
- [x] `lib/suggestions.ts` (target from selection, diff parts, claim summary) + Vitest.
- [x] `suggest-panel.tsx` in the aside; Accept disabled while the editor has unsaved changes ("Save first"); after Accept, reload the section from the server.
- [x] Playwright passage flow with fakes.
**Phase 5**
- [x] "Whole document" option: section checklist, all ticked; proposals grouped by section — Playwright flow.
**Phase 6**
- [x] eval cases and grader; fake run recorded.

## Libraries
None new. The diff view uses `diff` (already in `web/package.json` for M9 compare). The backend reuses `openai` and `pyyaml` from M7.

## Risks and open questions
- **Contract shape change (S1).** Recommendation: Job + GET. Needs the team's OK because contract §8 M10 says the POST returns the proposal.
- **Stale proposals.** The author keeps typing while a proposal is written. The accept check compares text, not the head, so unrelated edits elsewhere (including accepting another section's proposal) do not make a proposal stale. Edits to the same passage do.
- **Person-written text with no evidence.** A tone rewrite of a sentence the author wrote with no evidence will come back as a Gap after 2 regenerations, which can surprise. The panel says why ("no company evidence for this sentence") and the author can still reject. Open question for the team: should claims the author wrote count as author-confirmed? This plan says **no** (rule 3 holds).
- **Cost.** Whole-document on 15 sections is up to 45 model calls. The tick list shows the count before sending; `suggestion_max_sections` caps it.
- **M4/M5 not on dev.** Like M7, real runs need the Memory and claim-checker adapters; until then it works on fakes only and returns `memory_unavailable` / `checker_unavailable` otherwise.
- **Selection positions.** The editor's selection is in section-text positions; the server re-reads the section at the head the client sends and refuses if the text there differs.

## Decisions
- **S1. A suggestion runs as a Job** (rule 7), not inside the request. Changes contract §8 M10's response shape; needs team approval.
- **S2. Three scopes from one box:** selected text, whole section, whole document with author-ticked sections (user's choice, 2026-12-10).
- **S3. One proposal per section, one Accept per proposal, one commit per Accept.** No accept-all.
- **S4. Number rule for rewrites:** numbers already in the original text may stay; new ones must be inputs.
- **S5. Staleness is checked by text, not by head.**
- **S6. Reuse the M7 writer, validator and loop**; no second validation path.
- ADR: none needed unless the team rejects S1 (then an ADR for "synchronous suggestions despite rule 7").

## Changes during build
- 2026-12-10 (phase 1): the write → validate → claim check → regenerate part of M7's `draft_section` moved into `loop.write_and_check`, so the rewriter uses the same loop instead of a copy (S6). `draft_section` behaves as before (all M7 tests unchanged). Writer helpers it needs (`load_prompt`, `evidence_block`, `feedback_block`, `with_evidence_ids`, `prompt_hash`) are now public. Prompts are `rewrite_system.md` + `rewrite.md`. The new text is validated on its own under a stand-in heading; input keys already in the original count as declared. A rewrite that fails validation twice is `failed` (no proposal), not a stub gap: the author's text must not be replaced by a gap.
- 2026-12-10 (phase 3): `POST /versions/{id}/suggestions` also takes `head_sha`, the head the selection positions were taken at; a different head is `409 head_moved` (the plan's Risks named this, the API table didn't). A target that fails validation twice is stored as `failed` with code `no_valid_text`. Rows whose whole Job failed stay `pending` in the table and are shown as `failed` with the Job's code; "one request at a time" looks at the Job's state, so a dead Job never blocks the next request. The suggest Job reuses every existing Job error code, so `web/lib/jobs.ts` needed no new case.
- 2026-12-10 (phases 4–5): the proposal shows its new text plainly, with the word diff under "Show word changes". A word diff of a full rewrite mixes old and new words and is hard to read. The whole-document list stores the sections the author *unticked*, so sections added after the page loaded are ticked too. One Playwright test (`web/e2e/suggest-flow.e2e.ts`) covers both the passage flow (phase 4) and whole-document with accept 2 / reject 1 (phase 5). The accept step reloads the open section in the editor.
- 2026-12-10 (phase 6): `run.py` takes `suggestions` as a component; `drafting_eval`'s `format_checker` and `pct` are public so the suggestions eval reuses them. Fake run recorded in `docs/evals/2026-12-10-suggestions.md` (5/7, both failures expected of the fake).
- 2026-12-10 (after phase 6, asked by Syed): new setting `USE_REAL_MODEL` (default false). With `USE_FAKES=true` it still sends model calls to the real model (Puter), while Memory and the claim checker stay fake, so suggestions and Generate can be tried with a real model before M4/M5 exist. It is billed. Tests (`api/tests/conftest.py`) and the Playwright worker pin it to false.
- 2026-12-10 (review fixes, code and security review): a passage is sent as its **text**, not positions (browser positions count UTF-16 units, Python's count characters); it must appear once below the heading. A whole-section proposal goes stale when anything in the section changed, not only when its old text disappeared. The version row is locked before the "one request at a time" check. `targets` has a parse limit of 100. A section over 20,000 characters is refused for any scope, because it goes to the model as context. Any failure of one target, not only model errors, fails that target alone, so a Job retry never re-bills the others. A Job with only stale rows makes no model call. A rewrite may not add a link the original didn't have. A pending row whose Job failed can be rejected. The claims merge is `merged_claims()`, tolerant of an unreadable file. `USE_REAL_MODEL` requires `DEV_LOGIN=true`, and the worker warns when it is on. `docs/processors.md` covers M10. Not changed: accept marks the row `accepted` in the same commit as the edit and saves `commit_sha` in a second small commit (a crash between them leaves the sha empty); no per-user rate limit across versions; no `job_id` index on `suggestions`; any org user may read suggestions, like drafts.

## Handoff
- **State (2026-12-10):** phases 1–6 built on fakes, on `feat/m10-suggestions` (branched from `feat/kan-11-ai-writer`, which is not merged yet). Commits: `ac31e95` rewriter, `5e420cc` apply_changes kind, `fe36ea8` API + Job, `0d3f370` web panel, `d9b555d` eval. Tests pass: engine 199, suggestions API + contract 23, vitest 42, Playwright `suggest-flow` 1. Lint, format, typecheck, build, `alembic check` and pre-commit (gitleaks included) also pass.
- **Next steps:** code and security review done and fixed (see Changes during build); team review of migration 0008 and of the contract §8 M10 change (POST returns a Job; decision S1); real Puter eval runs (billed, ask first); open the PR after M7's PR, or stack it on top; make a Jira issue for M10.
- **Watch out for:** `USE_REAL_MODEL=true` (commit `5aca3fa`, needs `DEV_LOGIN=true`) sends the instruction and draft text to Puter, billed, with the fake evidence and checker: its "Supported" means nothing. M4/M5 are still fakes. With `USE_FAKES=false`, the suggest Job fails with `memory_unavailable`/`checker_unavailable`, the same as Generate. Positions in a request are in the saved section text, so the panel blocks asking and accepting while the editor has unsaved changes. A tone rewrite of the author's own sentence with no evidence comes back as a Gap (rule 3; see Risks).
