# Plan: Meeting Phase 1: Fireflies connection and meeting import (#22)

- **Status:** In progress
- **Issue:** #22 · **Module plan:** [docs/plans/modules/meeting.md](modules/meeting.md) (Phase 1)
- **Branch:** `feat/22-fireflies-import`
- **Report refs:** FR-11, FR-15 / UC-10 steps 1-2, E4 / NFR Input limits, Language support, Fault handling, Isolation / AT-08 / Sec 5.4.1, 5.7.1, 5.7.2 / Table 4.23 (Counterpart, Meeting) / Fig 4.7 / A9, A10, A11 (ADR-0002)
- **Owner:** Khazin

<!-- Status: Draft → Approved (a person sets this) → In progress → Done. Keep the plan as short as the work allows. -->

## Goal and done when
A user presses "Sync now" on the Meetings screen and sees the finished Fireflies meetings that aren't in Quorum yet. For each one, they pick the counterpart it was with and press "Import". A background Job then brings it in as a meeting with transcript version 1. Uploading an exported transcript file (also with a counterpart) gives the same result. Both sources are turned into the common transcript form (speakers, times, text) that later phases use. Every meeting has a counterpart from the moment it exists (FR-11).

Done when (Issue #22):
- [ ] A new scripted test call appears in the "Sync now" list, and after "Import" with a counterpart it is a meeting with correct speakers and times.
- [ ] The uploaded-file fallback gives the same meeting.
- [ ] An imported meeting no longer appears in the "Sync now" list and cannot be imported twice.
- [ ] Transcripts over 200,000 characters, and non-English ones, are refused with a reason.
- [ ] Fireflies' summary and action items are kept as reference notes only.
- [ ] A failed import shows its reason and can be retried.
- [ ] The Meetings list shows each meeting with its counterpart and state.
- [ ] Counterparts can be listed and added; Alpha and Beta have seeded counterparts.
- [ ] Tests use a fake Fireflies client and saved synthetic Alpha/Beta transcripts; every route has a cross-org test.

## Out of scope
- Speaker matching and corrections (Phase 2), outcome extraction (Phase 3).
- Webhooks and timed polling (module plan: later).
- Editing, merging or archiving counterparts (only list and add are needed now).

## Stand-ins
None. The session and the Job table came in with PR #17 (`app/auth`, `app/jobs`), and this plan builds the real Counterpart table.

## Approach
Reuses what PR #17 built:
- **Session:** `CurrentUser` from `app/auth/session.py`. Every query uses `user.org_id`.
- **Jobs:** `jobs.enqueue` and `JobError` from `app/jobs/service.py`. The handler is registered in `HANDLERS` in `app/jobs/worker.py`. The web app polls `GET /jobs/{id}` with `web/lib/jobs.ts`.
- **Errors:** `NotFound` and `InvalidInput` from `app/errors.py`.
- **Seed:** the fixed Alpha/Beta ids in `app/auth/seed.py`.
- **Tests:** the `alpha`/`beta` org and user fixtures and the `login` helper in `api/tests/conftest.py`.

The flow:
- **Counterparts** (`app/counterparts/`, shared with Documentation):
  - The table follows Table 4.23 (id, org_id, created_by, name).
  - `GET /counterparts` lists the org's counterparts; `POST /counterparts` adds one by name (unique per org).
  - The seed adds "Beta Manufacturing" as Alpha's counterpart and "Alpha Systems" as Beta's (synthetic).
- **One common form.** `CommonTranscript` (title, held_at, participants, segments: speaker label, start/end ms, text) is the only thing the save step accepts. Fireflies and upload each have a small converter into it, so everything after conversion is written once.
- **Fireflies client** (`app/meetings/fireflies.py`):
  - A `FirefliesClient` with two functions: `list_recent(limit)` (id, title, date, participants) and `get_transcript(id)` (`title`, `date`, `speakers`, `sentences {speaker_name, start_time, end_time, text}`, `summary {overview, action_items}`).
  - It POSTs GraphQL to `https://api.fireflies.ai/graphql` with `Authorization: Bearer <key>` using httpx2, with a 60 s timeout and at most 2 retries on timeouts and 5xx responses.
  - `FakeFirefliesClient` returns saved fixture transcripts. `get_fireflies_client()` picks the fake when `USE_FAKES=true`.
  - The key is a `SecretStr` in `Settings` and is never logged. A missing key gives the code `fireflies_not_configured`.
- **Checks before saving** (`app/meetings/checks.py`):
  - Over 200,000 characters: refused with the code `too_long`, and the screen states the limit.
  - Not English: refused with the code `not_english`, shown as "not processed: English only". The check is a small function: the share of common English words among the transcript's words. No new dependency.
- **Save** (`app/meetings/service.py`):
  - `import_transcript(db, user, counterpart_id, source, external_id, transcript, reference_notes)` checks that the counterpart belongs to the user's org (`NotFound` if not). It then writes the meeting (state `Imported`, owner = the user who imported), its participants, transcript version 1 and the segments in one transaction.
  - Idempotent: the unique key (org_id, source, external_id) means an already-imported meeting is never saved twice. Fireflies uses its transcript id as `external_id`; an upload uses the SHA-256 of the file.
- **"Sync now" = list, then import:**
  - `GET /meetings/fireflies` makes one Fireflies call (up to 50 recent meetings, the most one call returns) and returns the ones not yet imported: id, title, date, participants.
    - It runs in the request: one external call with a 60 s timeout, and nothing is saved.
    - A Fireflies failure returns `502` with a reason, and the user can press "Sync now" again.
  - `POST /meetings/import` with `{fireflies_id, counterpart_id}` checks the counterpart, enqueues a `meeting_import` Job and returns `202` with `JobOut`.
  - The Job fetches the transcript, converts it, checks it and saves it. It returns ids only (`{"meeting_id": …}`).
  - A Fireflies outage raises `JobError`, so the Job retries up to 3 attempts. `too_long`, `not_english` and `fireflies_not_configured` fail at once with no retry.
  - A failed Job shows its `error_code`, and the user can press "Import" again.
- **Upload is not a Job.** `POST /meetings/upload` takes one transcript file plus a `counterpart_id`, parses the file (`app/meetings/upload.py`), checks it and saves it in the request. It's one parse and one database write, with no external or model calls, so it's quick. It returns the meeting, or `422` with the reason.
- **Web:**
  - A `/meetings` page lists meetings (title, date, counterpart, source, state), with loading, empty and error states.
  - "Sync now" shows the new Fireflies meetings, each with a counterpart dropdown and an "Import" button that polls its Job.
  - An upload form, with a required counterpart dropdown.
  - A small "Add counterpart" form, so a missing counterpart can be added on the spot.
  - Types are regenerated with `npm run api-types`.

## Files
| File | New / changed | What |
|---|---|---|
| `contracts/src/quorum_contracts/counterparts.py` | new | `Counterpart` |
| `contracts/src/quorum_contracts/meetings.py` | new | `CommonTranscript`, `TranscriptSegment`, `MeetingState`, `MeetingSummary`, `MeetingDetail`, `FirefliesMeeting` |
| `api/app/config.py` | changed | `fireflies_api_key: SecretStr \| None`, `fireflies_api_url` |
| `api/app/counterparts/models.py`, `schemas.py`, `service.py`, `routes.py`, `seed.py` | new | Counterpart table, list/add routes, seed |
| `api/app/meetings/models.py` | new | meeting tables below |
| `api/app/meetings/fireflies.py` | new | real and fake Fireflies clients, Fireflies → common form |
| `api/app/meetings/upload.py` | new | transcript file parser → common form |
| `api/app/meetings/checks.py` | new | length limit and English check |
| `api/app/meetings/service.py` | new | `import_transcript`, `list_new_fireflies_meetings`, `run_import_job`, `list_meetings`, `get_meeting` |
| `api/app/meetings/schemas.py` | new | request and response models (built from the contracts) |
| `api/app/meetings/routes.py` | new | `GET /meetings/fireflies`, `POST /meetings/import`, `POST /meetings/upload`, `GET /meetings`, `GET /meetings/{id}` |
| `api/app/main.py`, `api/app/jobs/worker.py`, `api/migrations/env.py` | changed | register both routers; add `meeting_import` to `HANDLERS`; import the models |
| `api/app/auth/seed.py` | changed | also run the counterpart seed |
| `api/migrations/versions/0009_counterparts.py`, `0010_meetings.py`, `0011_meetings_content_hash.py` | new | migrations (after the team's `0008`) |
| `api/tests/counterparts/test_*.py` | new | counterpart tests |
| `api/tests/meetings/test_*.py`, `api/tests/meetings/fixtures/` | new | tests and synthetic Alpha/Beta transcripts (Fireflies JSON + one upload file) |
| `web/app/meetings/page.tsx`, `web/app/meetings/*.tsx` | new | Meetings list, Sync now and import, upload, add counterpart |
| `web/lib/api-types.ts` | changed | regenerated |
| `.env.example` | changed | `FIREFLIES_API_KEY=` (empty). Edited by hand: agents can't open `.env*` files. |
| `docs/context/codemap.md`, `glossary.md` | changed | `api/app/counterparts/`, `api/app/meetings/`, `web/app/meetings/`; the "common transcript" and "counterpart" terms |
| `docs/plans/modules/meeting.md` | changed | Issue numbers in the Phases table |

## Contracts and migrations
Both need the whole team's approval in this PR. The Counterpart table is shared with Documentation, so tell its owner.
- **Contracts:** the new `quorum_contracts/counterparts.py` and `quorum_contracts/meetings.py` types listed above.
- **Migration `0009`:** `counterparts`: id, org_id (FK `organizations`), created_by (FK `users`, empty for seeded rows), name, created_at. Unique (org_id, name); the index starts with `org_id`.
- **Migration `0010`:** these tables, each with `org_id` (FK `organizations`) and an index that starts with it:
  - `meetings`: id, org_id, counterpart_id (**not null**, FK `counterparts`), owner_id (FK `users`), title, held_at, state, source (`fireflies` / `upload`), external_id, created_at. Unique (org_id, source, external_id).
  - `meeting_participants`: id, org_id, meeting_id, name, email (nullable), user_id (nullable FK `users`), side (nullable until Phase 2).
  - `transcript_versions`: id, org_id, meeting_id, version_no, based_on_id (nullable), source, created_by (FK `users`), char_count, created_at. Rows are never updated.
  - `transcript_segments`: id, org_id, transcript_version_id, position, speaker_label, start_ms, end_ms, text.
  - `meeting_reference_notes`: id, org_id, meeting_id, overview, action_items. Reference only, never evidence.

## Report rules check
| Rule | How this plan respects it |
|---|---|
| 1 org_id from session | Every table has `org_id`, and every query filters on `user.org_id` from `CurrentUser`. A counterpart from another org is refused (`404`). Each route has an Alpha/Beta test. |
| 2 submitted versions never change | A transcript version is written once and never updated. Corrections (Phase 2) add a new version. |
| 3 claim states, max 2 regenerations | n/a (no claims in Phase 1) |
| 4 missing input | n/a |
| 5 drafts are never evidence | Transcripts and Fireflies notes are not sent to Memory or indexed (Sec 5.4.4). |
| 6 document text is data | Transcript text is stored and shown only. Nothing in it is executed or sent to a model in this phase. |
| 7 timeouts, retries, Jobs | Fireflies calls have a 60 s timeout and at most 2 retries. Import is a Job with at most 3 attempts (`app/jobs`). Listing new meetings is one call that saves nothing, and upload has no external calls, so both run in the request. |
| 8 logs: ids, states, times | Logs and Job results hold ids, codes, counts and durations only. Never transcript text, titles or the API key. A test checks this. |
| 9 humans decide | A person chooses which Fireflies meetings to import, and with which counterpart. Nothing is imported automatically. |

## Libraries
None new.
- **Python:** httpx2 (installed) for Fireflies calls. The English check and the transcript file parser are small functions.
  - Considered: `lingua` or `langdetect` for language detection (heavier, and not needed for an English-or-not check), and `webvtt-py` for parsing (a short parser is enough and easier to read).
- **Web:** uses what is already set up (openapi-typescript, Vitest, `lib/jobs.ts`).

## Tasks
- [x] 1. Settings: Fireflies key and URL (test: `test_fireflies_key_is_never_in_settings_repr`).
- [x] 2. Contracts: `counterparts.py` and `meetings.py` (test: `test_common_transcript_rejects_segment_ending_before_it_starts`).
- [x] 3. Checks: 200,000-character limit and English check (tests: `test_transcript_over_limit_is_refused`, `test_non_english_transcript_is_flagged`, `test_english_transcript_passes`).
- [x] 4. Counterparts: table, migration `0009`, list/add routes, seed (tests: `test_add_and_list_counterparts`, `test_counterpart_name_is_unique_per_org`, `test_beta_cannot_see_alpha_counterparts`; `alembic upgrade head` and `alembic check`).
- [x] 5. Meeting tables and migration `0010` (test: `alembic upgrade head` and `alembic check`).
- [x] 6. `import_transcript` service (tests: `test_import_saves_meeting_with_transcript_version_1`, `test_same_external_id_is_not_imported_twice`, `test_counterpart_from_other_org_is_refused`, `test_refused_transcript_saves_nothing`, `test_other_org_can_import_the_same_meeting`).
- [x] 7. Fireflies client, fake client and converter, with synthetic Fireflies-shaped fixtures (tests: `test_fireflies_sentences_become_segments_in_ms`, `test_summary_is_kept_as_reference_notes`, `test_fireflies_call_retries_at_most_twice`. The real client is tested with httpx2's mock transport, with no network).
- [x] 8. `GET /meetings/fireflies` (tests: `test_lists_only_meetings_not_yet_imported`, `test_fireflies_failure_returns_502_with_reason`, `test_fireflies_list_cross_org`).
- [x] 9. `meeting_import` Job and `POST /meetings/import` (tests: `test_import_queues_a_job`, `test_import_job_saves_meeting`, `test_refused_transcript_fails_without_retry`, `test_missing_key_fails_without_retry`, `test_import_cross_org`).
- [x] 10. Upload parser and `POST /meetings/upload` (tests: `test_upload_gives_same_meeting_as_fireflies_fixture`, `test_upload_requires_counterpart`, `test_upload_over_limit_refused`, `test_duplicate_upload_skipped`, `test_upload_cross_org`).
- [x] 11. `GET /meetings` and `GET /meetings/{id}` (tests: `test_list_shows_counterpart_and_state`, `test_get_meeting_cross_org_returns_404`, `test_beta_cannot_see_alpha_meeting`).
- [x] 12. Logs and Job results carry no transcript text, titles or key (test: `test_import_logs_and_result_contain_no_transcript_text`).
- [x] 13. Web: `/meetings` page with Sync now and import (polling the Job), upload, add counterpart, and their states (test: Vitest for the list's loading/empty/error states and the import flow).
- [ ] 14. *(Deferred, see Changes during build.)* Real check: record one scripted Alpha/Beta test call, sync and import it, compare speakers and times by hand, and save its transcript as a test fixture (after checking it holds only synthetic content).
- [x] 15. Docs: codemap, glossary, `.env.example` (by hand), module plan.

## Test plan
- **Automated:**
  - pytest covers every "done when" except the live call. That includes the cross-org tests and the no-text-in-logs test.
  - Vitest covers the page states.
  - Then run `verify`.
- **Manual:**
  1. Seed (`cd api && uv run python -m app.auth.seed`), then run the API (`DEV_LOGIN=true`), the worker (`cd api && uv run python -m app.jobs.worker`) and the web app, with `USE_FAKES=false` and your key in `.env`.
  2. After a scripted test call, press "Sync now", pick "Beta Manufacturing" and press "Import". Check that the meeting appears with correct speakers and times.
  3. Press "Sync now" again and check that the meeting is no longer listed.
  4. Upload a `.vtt` file written from the same call's transcript (with a different counterpart or org) and check that you get the same speakers, times and text.

## Risks and open questions
- **Upload file format (to confirm in task 10):**
  - Decided in task 10: **WebVTT (`.vtt`) and SRT (`.srt`)**, standard layouts, speaker as `Name: text` or Teams' `<v Name>`.
  - A real Fireflies export couldn't be checked: downloads need the Fireflies Pro plan. Fireflies' SRT layout may differ slightly; check it if the team gets Pro.
- **Tests and the database.**
  - The tests (and the conftest's `db` fixture) need a migrated PostgreSQL in `DATABASE_URL`. They roll back their changes, but the migrations themselves create tables.
  - Use a database only you or the tests use (your own Supabase project or a local PostgreSQL), never the team's shared one, until this PR is approved. CI uses its own PostgreSQL.
- **Shared Counterpart table:** Documentation may later want more fields (e.g. for document counterparts). Keep the table minimal now (Table 4.23), and agree any additions with its owner.
- **English check:** a simple word-share check could misjudge very short or mixed-language transcripts. Tests pin the behaviour; the threshold is tuned on our fixtures.
- **One Fireflies key for the whole app:** every organization's "Sync now" lists the same team account's meetings (filtered by what that org imported). Fine for the demo; a real multi-company product needs a Fireflies key per organization (owner: later). Likely approach, to be planned in its own Issue with an ADR: an `org_integrations` table (org_id, provider, encrypted key, last 4 characters), the key encrypted at rest with an app secret kept only in the environment (Sec 5.7.3), set by an org Administrator on a write-only settings screen, and `get_fireflies_client()` loading the logged-in org's key (the import Job uses the Job's org).
- **Fireflies limits:** the API has rate limits, so "Sync now" makes one call for at most 50 recent meetings, not the whole history. A meeting older than the last 50 can't be imported from the list (add "Load older" paging if that is ever needed).

## Changes during build
- 2026-12-10 · Migrations renumbered to `0007` (counterparts) and `0008` (meetings), because the team merged its own `0006` (render outputs) into `dev`.
- 2026-12-10 · `counterparts.created_by` is nullable: seeded counterparts have no user who created them.
- 2026-12-10 · Fireflies action items are stored as a PostgreSQL `text[]` column (`meeting_reference_notes.action_items`): reference only, never queried item by item.
- 2026-12-10 · `test_beta_cannot_see_alpha_meeting` moved from task 6 to task 11: viewing meetings only exists from `GET /meetings`. Task 6 tests the isolation that exists there instead (`test_other_org_can_import_the_same_meeting`).
- 2026-12-10 · httpx2 moved from a test-only dependency to an `api/` runtime dependency: the Fireflies client calls the API with it. Same package and version, already in `uv.lock`.
- 2026-12-10 · The Fireflies fixtures live in `seed/meetings/fireflies/` (not under `api/tests/`): the fake client in the running app (`USE_FAKES=true`) uses them too.
- 2026-12-10 · `fireflies.py` imports `ReferenceNotes` from `service.py`, so the import Job (task 9) goes in its own module, `app/meetings/jobs.py`, to avoid a circular import.
- 2026-12-10 · "Sync now" lists up to 50 recent Fireflies meetings, not 10 (agreed with the owner): with 10, once the newest 10 were imported, older un-imported meetings could never be reached. 50 is still one call.
- 2026-12-10 · `FirefliesError` moved to `app/meetings/errors.py` (no imports), so the central `app/errors.py` maps it (503 no key, 502 otherwise) without an import loop.
- 2026-12-10 · Importing a meeting the org already has returns a Job that is already finished (`jobs.done`, as the export does for a cached render) instead of queueing a second one. The request body type `MeetingImportRequest` was added to the contracts. Its error codes (Fireflies, transcript checks, `counterpart_not_found`) got messages in `web/lib/jobs.ts`, and `test_export_contract.py` now also finds codes passed to `FirefliesError` and `TranscriptRefused`.
- 2026-12-10 · Upload reads **WebVTT and SRT**, not WebVTT only: Fireflies exports need the Pro plan, so uploads will mostly come from other tools (Zoom and Teams export VTT; Otter and Fireflies SRT). The two formats differ by a header line and `.` vs `,`, so one parser reads both (`app/meetings/upload.py`). A caption with no speaker name becomes "Unknown speaker" instead of being refused.
- 2026-12-10 · A caption file has no title or date, so the title is the file name and `held_at` is an optional form field that defaults to the upload time. The file limit is 1 MB (`upload_too_large`), checked before parsing; the 200,000-character limit still applies after.
- 2026-12-10 · Upload answers with a new contract, `MeetingImported` (`meeting_id`, `already_imported`): `201` for a new meeting, `200` for a file this org already uploaded. A `TranscriptRefused` (bad file, too long, not English) is mapped to `422` with its `code` in `app/errors.py`. `test_export_contract.py` reads `TranscriptRefused` codes only from `checks.py`, because upload's own codes never reach a Job.
- 2026-12-10 · Upload fixtures are `seed/meetings/upload/alpha-beta-onboarding.vtt` and `.srt`, the same synthetic call as the Fireflies onboarding fixture.
- 2026-12-10 · Same call imported from Fireflies **and** uploaded (or the other way round) is caught (agreed with the owner): `meetings.content_hash` is a SHA-256 of the spoken words only (lowercase, no punctuation, times, line breaks or speaker names), set in `import_transcript` for every source. A new meeting whose words match one the org already has is treated as already imported. New migration `0011`. Only identical words match: an edited file, or another tool's transcript of the same call, still makes a second meeting. A "looks similar" warning for that case is a possible follow-up Issue. Known side effect: a call uploaded first still shows in "Sync now" (the list only knows Fireflies ids); importing it returns the uploaded meeting instead of a copy. A metadata match (date, counterpart, title) was considered and dropped: an upload has no real date or title, and two calls with one counterpart on the same day would collide.
- 2026-12-10 · Task 13 adds a page for one meeting (`/meetings/[id]`: header, participants, transcript, Fireflies notes labelled "reference only"), agreed with the owner: the manual check in task 14 compares speakers and times on screen, and later phases build on this page. It uses `GET /meetings/{id}` from task 11.
- 2026-12-10 · Task 13 tests with Vitest on functions in `web/lib/meetings.ts` (import flow, upload answer, labels, times), as `lib/jobs.test.ts` does, not component tests: Testing Library isn't installed, and setting it up changes shared web tooling, so it is suggested to the team as its own PR. The pages are checked with `npm run build` and by hand in the browser.
- 2026-12-10 · The Meetings pages are styled in this PR (the team asked for it): a clean B2B look (light grey page, white cards, indigo accent, state badges that always show their name in text). Meetings pages only: the app-wide layout and the Documents screens are unchanged, so the small styling pieces live in `web/app/meetings/ui.tsx`, not `components/ui`. Moving them to shared components is for whoever styles the rest of the app.
- 2026-12-11 · Task 14 (live check with a real scripted Fireflies call) is deferred, agreed with the owner: no test call has been recorded yet. Phase 1 was checked by hand on all screens with the fake Fireflies client (task 13); the real client is covered by tests against a fake server. Run task 14 once a test call exists.
- 2026-12-11 · Migrations renumbered again, to `0009` (counterparts), `0010` (meetings) and `0011` (content hash): `dev` merged its own `0007` (generation runs) and `0008` (suggestions). A development database that ran the old numbers must drop the meeting and counterpart tables and upgrade again.
- 2026-12-11 · After merging `dev`, the Meetings pages use the team's shared design system (`web/components/ui`: `AppHeader`, `Card`, buttons, fields, `Badge`, `initials`, the brand colour and font) instead of their own indigo style, agreed with the owner, so the app has one look. `AppHeader` gets a **Meetings** tab (and an `active` prop, default Projects): `dev` replaced the home page with a redirect to `/projects`, which removed the only link to Meetings. `web/app/meetings/ui.tsx` keeps only meeting-specific pieces.
<!-- Only after approval: date, what changed, why. -->

## Handoff
- **State:** tasks 1–13 and 15 done; task 14 deferred (Fireflies settings, contracts, checks, counterparts `0009`, meeting tables `0010`, `import_transcript`, Fireflies client and fake, `GET /meetings/fireflies`, `meeting_import` Job and `POST /meetings/import`, upload parser and `POST /meetings/upload` with same-call detection `0011`, `GET /meetings` and `GET /meetings/{id}`, no-private-data-in-logs tests, web `/meetings` and `/meetings/[meetingId]` pages).
- **Next steps:** run `verify` and `self-review`, then `open-pr`. Task 14 (real scripted Fireflies call, compare speakers and times on `/meetings/[meetingId]`) once a test call is recorded.
- **Watch out for:**
  - The worker must be running for "Import" to finish.
