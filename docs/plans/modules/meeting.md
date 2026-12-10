# Module plan: Meeting

- **Status:** Approved
- **Owners:** Khazin
- **Report refs:** FR-11, FR-15, FR-16, FR-17, FR-19, FR-20, FR-24, FR-25, FR-26, FR-27, FR-28 (plan only) / UC-10, UC-11, UC-12, UC-13 (step 1) / F9–F13 / NFR Background processing, Input limits, Outcome quality, Fault handling, Isolation, Data protection, Language support / AT-08, AT-09, AT-10, AT-12 / Sec 4.1.6, 5.2.3, 5.4.1, 5.4.4, 5.7.1, 5.7.2, 5.7.3 / Tables 4.3, 4.5, 4.23, 4.24 / Fig 4.7 / A2, A7, A9, A10, A11 (changed, see ADR-0002), D-08
- **Last updated:** 2026-12-07

<!-- Status: Draft → Approved (whole team) → In progress → Done -->

## Goal
After an online meeting, Quorum imports its transcript from Fireflies.ai (or from an uploaded transcript file) and turns it into a meeting record. The record holds minute notes, decisions, action items, commitments and open questions, each linked to the transcript lines it came from. Commitments, and decisions with a material value, are compared with company evidence. The meeting owner checks the transcript, confirms the outcomes and resolves conflicts. A Reviewer approves the exact version, and the approved outcomes become organizational memory and follow-up items.

Done at the demo: a scripted Alpha/Beta call is synced with "Sync now", and its speakers are matched. Outcomes are extracted with line links and "not stated" where nothing was said. The four-weeks onboarding conflict is flagged and resolved, and the record is approved. Asking Memory "What did we agree with Beta?" then returns the approved decision with a link to the meeting line.

Every meeting source (Fireflies, uploaded file, and later a room recording) is first turned into one **common transcript form** (speakers, times, text). Everything after that point is built once.

## Out of scope
- Fireflies webhooks. They need a public HTTPS backend, so they come once the app is hosted. Automatic timed polling also comes later; for now an import happens only when someone presses "Sync now".
- Showing Fireflies' own summary and action items as Quorum outcomes. They are kept as reference notes only.
- Building the physical (in-room) meeting pipeline. This phase only writes its architecture document (Phase 7).
- The live helper during a meeting (F16, UC-15, G08, D-09).
- Automatic speaker identification by voice (D-08).
- Meeting tools other than Fireflies.
- Preparation briefs that reuse follow-up items (FR-12, FR-23, UC-07).

## Components
| Component | Folder | Owner | Talks to |
|---|---|---|---|
| Fireflies client (real + fake) | `api/app/meetings/fireflies.py` | Khazin | Fireflies GraphQL API (httpx2) |
| Meetings, transcripts, speakers | `api/app/meetings/` | Khazin | PostgreSQL, Job table |
| Outcome extraction workflow | `engine/src/quorum_engine/meeting_outcomes/` | Khazin | model provider wrapper (shared) |
| Comparison with evidence | `api/app/meetings/` calling the shared Claim checker | Khazin | Claim checker, Memory API |
| Meeting record versions, review, approval | shared Output / OutputVersion / review | shared (with Documentation) | PostgreSQL |
| Follow-up items, promotion to memory | `api/app/meetings/` | Khazin | Memory API |
| Screens: Meetings list, Meeting material, Meeting record | `web/app/meetings/` | Khazin | API |
| Review queue screen | shared (Fig 4.6) | shared | API |

Documentation and Meeting reach knowledge only through the Memory API.

## Contracts
New types in `contracts/src/quorum_contracts/meetings.py` (exact fields in each phase's feature plan; the whole team approves):
- `CommonTranscript`, `TranscriptSegment`: the common transcript form that every source is turned into.
- `MeetingSummary`, `MeetingDetail`, `MeetingState`: Imported, TranscriptChecked, Extracted, Draft, InReview, Approved, Rejected.
- `SpeakerAssignment`.
- `Outcome` with `OutcomeType` (minute note, decision, action item, commitment, open question; Table 4.5) and `OutcomeSpan`. Owner and due date are empty when they were "not stated".
- `ComparisonResult`: consistent, in conflict, or without evidence. `ConflictResolution`: correct the record, keep and flag, follow-up, or dismiss with a reason.
- `FollowUpItem`.

Uses shared types once they exist: support states (Table 4.3, plus Uncertain), Job, OutputVersion, ReviewDecision, ApprovedAssertion.

## Data
Every table has `org_id` (from the session) and an index that starts with it. Names follow Table 4.23.

| Table | Key columns | Rules |
|---|---|---|
| `counterparts` | org_id, name, created_by | Shared with Documentation. Unique (org_id, name) |
| `meetings` | org_id, counterpart_id, owner_id, title, held_at, state, source (fireflies / upload), external_id, content_hash | Unique (org_id, source, external_id), so a meeting is never imported twice (Sec 5.7.2); `content_hash` catches the same call from another source |
| `meeting_participants` | org_id, meeting_id, user_id (empty for external), name, side | |
| `transcript_versions` | org_id, meeting_id, version_no, based_on_id, source (fireflies / upload / correction), created_by, char_count, language | Immutable. A correction creates a new version (G-8) |
| `transcript_segments` | org_id, transcript_version_id, position, speaker_label, start_ms, end_ms, text | Belongs to exactly one version |
| `speaker_assignments` | org_id, transcript_version_id, speaker_label, participant_id (empty = unknown), assigned_by | Made by the meeting owner only |
| `meeting_reference_notes` | org_id, meeting_id, fireflies summary and action items | Reference only, never outcomes or evidence |
| `outcomes` | org_id, output_version_id, transcript_version_id, type, fields per type (Table 4.5), owner_participant_id, due_date, uncertain, comparison_state | Owner and due date empty unless stated (G-2) |
| `outcome_spans` | org_id, outcome_id, segment_id | At least one per outcome (G-1) |
| `follow_up_items` | org_id, counterpart_id, origin_outcome_id, owner_participant_id, resolved_by_outcome_id, status | Created on approval (G-11) |

Shared tables this module needs (not owned here): organizations / memberships / sessions (S1), counterparts, jobs, outputs / output_versions (meeting record = kind "meeting record"), review_decisions, findings / evidence_references (conflicts), approved_assertions.

Migrations: one per phase that adds tables (Phases 1, 2, 3 and 5). Each is reviewed by the whole team.

## API surface
Indicative; each feature plan fixes the exact paths. All routes take the org from the session.

| Method | Path | Purpose |
|---|---|---|
| GET | `/counterparts`, POST `/counterparts` | List and add counterparts (built in Phase 1) |
| GET | `/meetings/fireflies` | "Sync now": recent Fireflies meetings not yet imported (one call, saves nothing) |
| POST | `/meetings/import` | Import one Fireflies meeting with its counterpart: queues a Job, returns it |
| POST | `/meetings/upload` | Upload a `.vtt`/`.srt` transcript with its counterpart (fallback); saved in the request, no Job |
| GET | `/meetings` | Meetings list with state (Fig 4.7) |
| GET | `/meetings/{id}` | Meeting, participants, reference notes and the latest transcript version |
| GET | `/meetings/{id}/transcript` | A transcript version with segments (latest by default) |
| PUT | `/meetings/{id}/speakers` | Match speaker labels to participants (owner only) |
| POST | `/meetings/{id}/transcript/corrections` | Correct text or speaker; creates a new version |
| POST | `/meetings/{id}/extract` | Queue outcome extraction |
| GET | `/meetings/{id}/record` | Current meeting record version with outcomes and comparisons |
| POST | `/meetings/{id}/record/edits` | Confirm, edit, reclassify, delete or add outcomes; creates a new version |
| POST | `/meetings/{id}/conflicts/{finding_id}/resolve` | Owner resolves one conflict |
| POST | `/meetings/{id}/record/submit` | Submit; refused while conflicts or Uncertain items are open |
| GET | `/jobs/{id}` | Job progress (shared) |

Review, approve, return and reject go through the shared review API (UC-12).

## Background jobs
All run in the Job table: at most 3 attempts, each model or Fireflies call 60 s timeout and at most 2 retries, safe to repeat.
- `meeting_import`: triggered by "Sync now". It fetches finished Fireflies meetings, skips ones already imported, and turns each into the common form. It saves the meeting and transcript version 1, checks limits and language, and stores reference notes.
- `transcript_upload`: triggered by an upload. It parses the file into the common form and then follows the same path as the import.
- `outcome_extraction`: triggered by "Extract outcomes". It writes meeting record version 1 and names the transcript version used.
- `evidence_comparison`: runs after extraction. It sends commitments and material decisions to the Claim checker and stores the results.

A failed job shows its reason and can be retried. Partial output is never shown as complete (G-14).

## Report rules
1. **org_id:** every table and query carries `org_id` from the session. Every route gets a cross-organization test.
2. **Immutable versions:** transcript versions and submitted record versions never change. Edits create a new version (`based_on`), and approval covers one exact record version.
3. **Claim states:** comparisons use the shared Claim checker's states. Outcomes can also be Uncertain (tentative wording, unknown speaker, incomplete agreement). "Without evidence" is never shown as a conflict.
4. **Missing input:** an owner or due date that was not said is "not stated". The meeting owner's own entry is recorded as the owner's edit (UC-11 A1).
5. **Never evidence:** raw transcripts, Fireflies notes and unapproved outcomes are never indexed in Memory or used as evidence. Only Reviewer-approved outcomes that are promoted to memory are (Sec 5.4.4).
6. **Transcript text is data:** transcripts go into a delimited block in the prompt, output is parsed by schema, and nothing in a transcript triggers an action (Sec 5.7.1). There is a test with hidden instructions in a transcript.
7. **Limits:** 60 s timeout and 2 retries on Fireflies and model calls; jobs get at most 3 attempts. Import, extraction and comparison run as Jobs.
8. **Logs:** ids, states and times only. No transcript text. The Fireflies key is never in code or logs (it lives in `.env`, read by `Settings`).
9. **Humans decide:** the owner matches speakers, confirms outcomes and resolves conflicts. The Reviewer approves and chooses what is promoted. Quorum resolves nothing by itself.

Also from the report:
- Five outcome types exactly (Table 4.5), and every outcome links to at least one transcript line (G-1).
- English only: other languages are flagged and not processed (A9, UC-10 E4).
- Transcripts over 200,000 characters are refused, with the limit stated.
- Each record version stores the model and prompt used (Sec 5.7.1).

## Phases and Issues
| Phase | Issue | Outcome | Depends on | Done when |
|---|---|---|---|---|
| 1. Fireflies connection and meeting import | #22 | Finished Fireflies meetings appear in Quorum as meetings with transcript version 1; an uploaded transcript file gives the same result | Fireflies account (ready); S1 org/session; Job table and worker; Counterpart | A new scripted test call appears after "Sync now" with correct speakers and times; the uploaded-file fallback gives the same meeting; a second sync does not duplicate it; an over-limit or non-English transcript is refused with a reason (AT-08) |
| 2. Transcript check | TBD | The owner can trust the transcript: speakers matched, errors corrected, old versions kept | Phase 1 | In a test meeting every speaker is matched (one marked unknown on purpose), one correction creates version 2, and version 1 is still viewable (AT-08) |
| 3. Outcome extraction | TBD | A meeting record with all five outcome types, each linked to its lines, grouped by agenda item | Phase 2; model provider wrapper | On the scripted meeting every expected decision, action and commitment appears with its line link; the action with no date shows "not stated"; the tentative remark shows Uncertain; a one-hour meeting extracts within 5 minutes |
| 4. Compare with evidence | TBD | Commitments and material decisions are checked against company evidence, and conflicts are resolved by the owner | Phase 3; shared Claim checker; Memory API | Every seeded conflict in the scripted meetings is flagged (AT-10), and the four-weeks onboarding conflict is resolved on screen |
| 5. Confirm, review, memory | TBD | Record confirmed, submitted, approved, follow-ups created, approved outcomes in memory | Phase 4; shared Output/OutputVersion and review; Memory API | Submit is refused while a conflict or Uncertain item is open; after approval, Memory returns the approved decision with a link to the meeting line, and the open action shows as a follow-up item (AT-12) |
| 6. Measure and demo | TBD | Honest results written down, demo rehearsed | Phase 5 | On 2–3 scripted meetings: share of decisions, actions and commitments found (target ≥ 80%, AT-09); no invented owner or date; every seeded conflict flagged; a saved meeting ready as backup; two rehearsals pass with no manual fixes |
| 7. Physical meeting architecture | TBD | A short architecture document and one demo slide for in-room meetings (not built) | none; due before the demo | The document answers P-1 to P-9 from the Meeting plan PDF (capture, consent, limits, transcription, speakers, failure, retention, privacy, join point), each with a recommendation |

Each row becomes a GitHub Issue (labels `module:meeting`, `type:feature`, priority) and later gets its own feature plan.

## Risks and open questions
- **Shared pieces don't exist yet.** S1 auth/org/session, the Job table and worker, Counterpart, the Claim checker, shared versioning and review, and the Memory API are all unbuilt. When a phase needs one, the team decides who builds it or agrees on a stub. Phases 1–3 can start with a fixed test org and a simple job runner if S1 isn't ready.
- **Fireflies:**
  - Its transcript fields (speakers, times, summary, action items) and which call platform works on our plan need to be confirmed by a test call in Phase 1.
  - API limits may slow imports.
  - The bot must join a real call.
- **One Fireflies key for the whole app (Phase 1).** Every organization's "Sync now" lists the same team account's meetings. Before Quorum serves more than one real company, each organization needs its own encrypted Fireflies key (own Issue, plan and ADR; approach sketched in [22-fireflies-import.md](../22-fireflies-import.md)).
- **Demo risk:** internet or Fireflies may fail during the demo. Keep a saved meeting ready (Phase 6).
- **Report risks (Table 4.24):**
  - invented content: no owner or date unless stated, every outcome has a span
  - wrong speakers: the owner matches them
  - hidden instructions: transcript text is data
  - unapproved content in memory: nothing is indexed before approval
- **Open (asked of the team):** whether transcripts may be stored in Memory before approval, labelled "unreviewed", as the Meeting plan PDF suggested. This plan follows the report (Sec 5.4.4: raw transcripts are never indexed) until the team decides otherwise.

## Decisions
- **ADR-0002 (Fireflies scope change):** the team has agreed on it, but the file still says "Proposed". Mark it Accepted in a small PR, and state the change in the FYP-2 report and at the demo.
- **Fireflies notes:** kept as reference only; Quorum's own extraction gives the outcomes.
- **Import trigger:** "Sync now" only for now. Timed polling and webhooks come later.
- **Phases:** one Issue per stage, plus the physical-meeting document.
- Corrections to the Meeting plan PDF's citations:

  | PDF says | Should be |
  |---|---|
  | Sec 5.6.1 | Sec 5.7.1 |
  | Sec 5.6.2 | Sec 5.7.2 |
  | Risks Table 4.23 | Table 4.24 |
  | Entities Table 4.22 | Table 4.23 |

## Changes during build
- **2026-12-09 · Shared pieces from PR #17.** The session (`app/auth`, `CurrentUser`), the organizations and users tables, and the Job table and worker (`app/jobs`) now exist. Meeting uses them directly; no stand-ins are needed for these.
- **2026-12-11 · Phase 1 built (Issue #22).** What changed from this plan, with reasons, is in [22-fireflies-import.md](../22-fireflies-import.md) under "Changes during build". In short: "Sync now" lists new meetings (a GET) and "Import" queues one Job per meeting; upload reads WebVTT and SRT and runs in the request; the same call from two sources is saved once; the Meetings pages are styled. The live check with a real scripted call (Phase 1 "Done when": a new scripted test call appears with correct speakers and times) is deferred until a test call is recorded.
- **2026-12-09 · Counterpart is built in Phase 1, not stubbed (agreed with the owner).** Every meeting has a counterpart (FR-11), so Phase 1 adds the shared `counterparts` table. Fireflies doesn't know the counterpart, so "Sync now" lists new Fireflies meetings and the user picks the counterpart for each before importing. Details are in [22-fireflies-import.md](../22-fireflies-import.md).

## Handoff
- **State:** plan approved. Phase 1 (Issue #22) built on `feat/22-fireflies-import`, except its live check with a real scripted call (task 14 there).
- **Next steps:** open the Phase 1 PR; record a scripted test call and run task 14; then create the Issue for Phase 2 (transcript check) and write its feature plan.
- **Watch out for:** PR #19 (this plan) must merge before or with the Phase 1 PR. The single Fireflies key is shared by all organizations (see Risks).
