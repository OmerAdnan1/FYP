# Plan: Meeting Phase 1: Fireflies connection and meeting import (#22)

- **Status:** Draft
- **Issue:** #22 · **Module plan:** [docs/plans/modules/meeting.md](modules/meeting.md) (Phase 1)
- **Branch:** `feat/22-fireflies-import`
- **Report refs:** FR-11, FR-15 / UC-10 steps 1-2, E4 / NFR Input limits, Language support, Fault handling, Isolation / AT-08 / Sec 5.7.1, 5.7.2 / Fig 4.7 / A9, A10, A11 (ADR-0002)
- **Owner:** Khazin

<!-- Status: Draft → Approved (a person sets this) → In progress → Done. Keep the plan as short as the work allows. -->

## Goal and done when
A user presses "Sync now" on the Meetings screen, and finished Fireflies meetings appear in Quorum as meetings with transcript version 1. Uploading an exported transcript file gives the same result. Both sources are turned into the common transcript form (speakers, times, text) that later phases use.

Done when (Issue #22):
- [ ] A new scripted test call appears after "Sync now" with correct speakers and times.
- [ ] The uploaded-file fallback gives the same meeting.
- [ ] A second sync does not import the same meeting twice.
- [ ] Transcripts over 200,000 characters, and non-English ones, are refused with a reason.
- [ ] Fireflies' summary and action items are kept as reference notes only.
- [ ] A failed import shows its reason and can be retried (press "Sync now" again).
- [ ] The Meetings list shows each meeting and its state.
- [ ] Tests use a fake Fireflies client and saved synthetic Alpha/Beta transcripts; every route has a cross-org test.

## Out of scope
- Speaker matching and corrections (Phase 2), outcome extraction (Phase 3).
- Webhooks and timed polling (module plan: later).
- The real login, Job table and Counterpart. Phase 1 uses the stand-ins below.

## Stand-ins to replace later
Agreed with the owner on 2026-12-09, because these shared pieces don't exist yet. Each one is marked in the code with a `# STAND-IN:` comment so `grep -rn "STAND-IN"` finds them all. The table is copied into the module plan's "Changes during build", so it isn't lost when this branch merges.

| Stand-in | What Phase 1 does | Replace with | Replace when |
|---|---|---|---|
| **Session / org** (S1) | `CurrentOrg` dependency in `api/app/session.py` returns a fixed dev org and dev user from settings (`DEV_ORG_ID`, `DEV_USER_ID`). Routes already use it the way the real one will be used. Tests override it to act as org A or org B. | The real S1 session: org and user from the signed-in session | When S1 auth lands (only `session.py` changes) |
| **No Job table** | "Sync now" and upload run directly inside the request. Fireflies calls still have a 60 s timeout and at most 2 retries. A sync imports at most 10 meetings, to keep the request short. **This breaks rule 7 until replaced.** | A `meeting_import` / `transcript_upload` Job: the route returns a job id, and the screen shows progress | When the shared Job table and worker exist; before Phase 3 at the latest (extraction must be a Job) |
| **Counterpart optional** | `meetings.counterpart_id` is nullable, with no foreign key. Meetings are saved without a counterpart. | A foreign key to the shared `counterparts` table, set when importing or by the owner | When the Counterpart table exists |
| **No org/user tables** | `org_id`, `owner_id` and `created_by` are plain UUID columns, with no foreign keys. | Foreign keys to `organizations` / `users` | With S1 |

## Approach
- **One common form.** `CommonTranscript` (title, held_at, participants, segments: speaker label, start/end ms, text) is the only thing the save step accepts. Fireflies and upload each have a small converter into it, so everything after conversion is written once.
- **Fireflies client** (`api/app/meetings/fireflies.py`):
  - A `FirefliesClient` with two functions: `list_recent(limit)` (id, title, date) and `get_transcript(id)` (`title`, `date`, `speakers`, `sentences {speaker_name, start_time, end_time, text}`, `summary {overview, action_items}`).
  - It POSTs GraphQL to `https://api.fireflies.ai/graphql` with `Authorization: Bearer <key>` using httpx2, with a 60 s timeout and at most 2 retries on timeouts and 5xx responses.
  - `FakeFirefliesClient` returns saved fixture transcripts. `get_fireflies_client()` picks the fake when `USE_FAKES=true`. The key is a `SecretStr` in `Settings` and is never logged.
- **Checks before saving** (`checks.py`):
  - Over 200,000 characters: refused, with the limit stated.
  - Not English: refused, flagged "not processed: English only". The check is a small function: the share of common English words among the transcript's words. No new dependency.
- **Save** (`service.py`):
  - `import_transcript(db, org_id, user_id, source, external_id, transcript, reference_notes)` writes the meeting (state `Imported`), its participants, transcript version 1 and the segments in one transaction.
  - Idempotent: the unique key (org_id, source, external_id) means an existing meeting is skipped. Fireflies uses its transcript id as `external_id`; an upload uses the SHA-256 of the file.
- **Sync result:** `POST /meetings/sync` returns lists of imported, already imported (skipped) and refused meetings, each refusal with its reason. Retry is simply pressing "Sync now" again.
- **Upload:** `POST /meetings/upload` accepts one transcript file (format: see Risks, WebVTT recommended), parses it with a small parser in `upload.py`, then follows the same checks and save path.
- **Web:** a `/meetings` page listing meetings (title, date, source, state). It has a "Sync now" button that shows the result, and an upload form, with loading, empty and error states. The API client is in `lib/api.ts`, with types generated by openapi-typescript (ADR-0003).

## Files
| File | New / changed | What |
|---|---|---|
| `contracts/src/quorum_contracts/meetings.py` | new | `CommonTranscript`, `TranscriptSegment`, `MeetingState`, `MeetingSummary`, `MeetingDetail`, `SyncResult` |
| `api/app/config.py` | changed | `fireflies_api_key` (SecretStr, optional), `fireflies_api_url`, `dev_org_id`, `dev_user_id` |
| `api/app/session.py` | new | `CurrentOrg` stand-in dependency |
| `api/app/meetings/models.py` | new | tables below |
| `api/app/meetings/fireflies.py` | new | real and fake Fireflies clients, Fireflies → common form |
| `api/app/meetings/upload.py` | new | transcript file parser → common form |
| `api/app/meetings/checks.py` | new | length limit and English check |
| `api/app/meetings/service.py` | new | `import_transcript`, `sync_from_fireflies`, `list_meetings`, `get_meeting` |
| `api/app/meetings/routes.py` | new | the four routes below |
| `api/app/main.py`, `api/migrations/env.py` | changed | register the router; import the models |
| `api/migrations/versions/<rev>_meetings_phase1.py` | new | migration for the tables |
| `api/tests/meetings/test_*.py`, `api/tests/meetings/fixtures/` | new | tests and synthetic Alpha/Beta transcripts (Fireflies JSON + one upload file) |
| `web/app/meetings/page.tsx`, `web/app/meetings/*.tsx` | new | Meetings list, Sync now, upload form |
| `web/lib/api.ts`, `web/lib/api-types.ts` | new | API client, generated types |
| `web/package.json` | changed | openapi-typescript, Vitest, Testing Library (ADR-0003 defaults, first use) |
| `.env.example` | changed | `FIREFLIES_API_KEY=` (empty), `DEV_ORG_ID`, `DEV_USER_ID` (edited by hand: agents can't open `.env*` files) |
| `docs/context/codemap.md`, `glossary.md` | changed | `api/app/meetings/`, `web/app/meetings/`; the "common transcript" term |
| `docs/plans/modules/meeting.md` | changed | stand-ins table under "Changes during build"; Issue numbers in the Phases table |

## Contracts and migrations
Both need the whole team's approval in this PR.
- **Contracts:** the new `quorum_contracts/meetings.py` types listed above.
- **Migration:** these tables, each with `org_id` and an index that starts with it:
  - `meetings`: id, org_id, counterpart_id (nullable, stand-in), owner_id, title, held_at, state, source (`fireflies` / `upload`), external_id, created_at. Unique (org_id, source, external_id).
  - `meeting_participants`: id, org_id, meeting_id, name, email (nullable), user_id (nullable), side (nullable until Phase 2).
  - `transcript_versions`: id, org_id, meeting_id, version_no, based_on_id (nullable), source, created_by, char_count, created_at. Rows are never updated.
  - `transcript_segments`: id, org_id, transcript_version_id, position, speaker_label, start_ms, end_ms, text.
  - `meeting_reference_notes`: id, org_id, meeting_id, overview, action_items. Reference only, never evidence.

## Report rules check
| Rule | How this plan respects it |
|---|---|
| 1 org_id from session | Every table has `org_id`, and every query filters on it. The org comes from `CurrentOrg` (a stand-in, but used exactly like the real session). Each route has an org A / org B test. |
| 2 submitted versions never change | A transcript version is written once and never updated. Corrections (Phase 2) add a new version. |
| 3 claim states, max 2 regenerations | n/a (no claims in Phase 1) |
| 4 missing input | n/a |
| 5 drafts are never evidence | Transcripts and Fireflies notes are not sent to Memory or indexed (Sec 5.4.4). |
| 6 document text is data | Transcript text is stored and shown only. Nothing in it is executed or sent to a model in this phase. |
| 7 timeouts, retries, Jobs | 60 s timeout and at most 2 retries on Fireflies calls. **Jobs: not met yet.** Import runs in the request (stand-in above, capped at 10 meetings per sync). |
| 8 logs: ids, states, times | Logs record meeting ids, external ids, states, counts and durations only. Never transcript text or the API key. A test checks this. |
| 9 humans decide | Import happens only when a person presses "Sync now" or uploads a file. |

## Libraries
- **Python:** none new. httpx2 (already installed) for Fireflies calls. The English check and the transcript file parser are small functions, not libraries.
  - Considered: `lingua` or `langdetect` for language detection (heavier, and not needed for an English-or-not check), and `webvtt-py` for parsing (a short parser is enough and easier to read).
- **Web:** openapi-typescript, Vitest, @testing-library/react. These are all ADR-0003 defaults, but this is their first use in `web/`.

## Tasks
- [ ] 1. Settings and the `CurrentOrg` stand-in (test: `test_current_org_can_be_overridden_per_test`).
- [ ] 2. Contracts in `quorum_contracts/meetings.py` (test: `test_common_transcript_rejects_segment_ending_before_it_starts`).
- [ ] 3. Checks: 200,000-character limit and English check (tests: `test_transcript_over_limit_is_refused_with_limit_stated`, `test_non_english_transcript_is_flagged`, `test_english_transcript_passes`).
- [ ] 4. Tables and migration (test: `alembic upgrade head` and `alembic check` against PostgreSQL; **needs the team's Supabase setup merged**).
- [ ] 5. `import_transcript` service (tests: `test_import_saves_meeting_with_transcript_version_1`, `test_same_external_id_is_not_imported_twice`, `test_org_b_cannot_see_org_a_meeting`).
- [ ] 6. Fireflies client, fake client and converter, with synthetic Fireflies-shaped fixtures (tests: `test_fireflies_sentences_become_segments_in_ms`, `test_summary_is_kept_as_reference_notes`, `test_fireflies_call_retries_at_most_twice`. The real client is tested with httpx2's mock transport, with no network).
- [ ] 7. `POST /meetings/sync` (tests: `test_sync_imports_new_meetings`, `test_second_sync_skips_imported`, `test_refused_meeting_reported_with_reason`, `test_sync_cross_org`).
- [ ] 8. Upload parser and `POST /meetings/upload` (tests: `test_upload_gives_same_meeting_as_fireflies_fixture`, `test_upload_over_limit_refused`, `test_duplicate_upload_skipped`, `test_upload_cross_org`).
- [ ] 9. `GET /meetings` and `GET /meetings/{id}` (tests: `test_list_shows_state`, `test_get_meeting_cross_org_returns_404`).
- [ ] 10. Logs carry no transcript text or key (test: `test_import_logs_contain_no_transcript_text`).
- [ ] 11. Web: API client and generated types, the `/meetings` page with Sync now and upload, and its states (test: Vitest for the list's loading/empty/error states and the Sync now result).
- [ ] 12. Real check: record one scripted Alpha/Beta test call, sync it, compare speakers and times by hand, and save its transcript as a test fixture (after checking it holds only synthetic content).
- [ ] 13. Docs: stand-ins table copied into the module plan, codemap, glossary, `.env.example` (by hand).

## Test plan
- **Automated:**
  - pytest covers every "done when" except the live call. That includes the cross-org tests and the no-text-in-logs test.
  - Vitest covers the page states.
  - Then run `verify`.
- **Manual:**
  1. Start the API with `USE_FAKES=false` and your key in `.env`, then run the web app.
  2. Press "Sync now" after a scripted test call, and check that the meeting appears with correct speakers and times.
  3. Press it again and check that nothing is duplicated.
  4. Upload the exported file of the same call and check that you get the same transcript.

## Risks and open questions
- **Upload file format (to confirm in task 8):**
  - Recommended: **WebVTT (`.vtt`)**, the standard caption format with times and speaker names. Most meeting tools can export it.
  - Before building the parser, check what a real Fireflies export from our account contains. If it has no speaker names, use the Fireflies JSON export instead.
- **A database is needed from task 4 onwards.** The team is moving from Docker to Supabase (PostgreSQL), and a teammate's setup is waiting to merge. Tasks 1–3 need no database. Until the setup is merged, the database tests run only in CI, which has its own PostgreSQL.
- **Tests must not run against the shared Supabase database.** Tests create and delete rows. Use a separate test database (a second Supabase project or a local PostgreSQL) through a test-only `DATABASE_URL`. Agree on this with the teammate doing the setup.
- **English check:** a simple word-share check could misjudge very short or mixed-language transcripts. Tests pin the behaviour; the threshold is tuned on our fixtures.
- **Synchronous import (stand-in):** a slow Fireflies response holds the request open for up to about 60 s × 3 attempts. That's acceptable for the dev demo only, and the cap of 10 meetings per sync limits it.
- **Fireflies limits:** the API has rate limits. "Sync now" asks for a small number of recent meetings, not the whole history.

## Changes during build
<!-- Only after approval: date, what changed, why. -->

## Handoff
- **State:** plan drafted, not yet approved.
- **Next steps:** the owner reviews and approves this plan, then build task 1.
- **Watch out for:** the plan PR (#19) isn't merged yet, so this branch is based on `feat/19-meeting-module-plan`. When #19 merges, point this PR at `dev`. Stand-ins are marked `# STAND-IN:` in the code.
