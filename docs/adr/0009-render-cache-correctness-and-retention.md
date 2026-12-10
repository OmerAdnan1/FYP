# ADR-0009: Render cache correctness and retention

- **Status:** Proposed
- **Date:** 2026-12-09
- **Deciders:** team
- **Report impact:** none

## Context
The render cache key is `(org_id, commit_sha, template_ref, format, state)` and a hit is decided from the database row alone. Found on 2026-12-09: if the file is gone, the API keeps answering "succeeded, cached" and the download returns 404 for good. Also: the key ignores changes to Quorum's own render code and Lua extension, so old looks are served after a change; two workers can race on one key and leave an orphan file; and nothing ever deletes export files.

## Decision
1. Add `renderer_version` (Quarto version + hash of the `quorum` extension + a manual code constant) to the key.
2. A hit needs the row **and** the file; a row without a file is deleted and the render queued again.
3. On a unique-key conflict at insert, the late worker deletes its own file and returns the existing row.
4. Nightly reconcile removes draft exports that are not the draft's current head and are older than `RENDER_KEEP_DRAFT_DAYS` (7), rows without files, and files without rows; exports of submitted, returned, approved and superseded versions are kept.
5. Record `duration_ms` and `last_served_at` for measurement and future retention rules.

## Options considered
| Option | Pros | Cons |
|---|---|---|
| Key + self-heal + sweep (chosen) | Small changes in existing files; fixes all four problems | One migration on a shared table |
| Content-address files by hash of output | Natural dedupe | Output bytes aren't deterministic (timestamps), so no dedupe gain |
| Lock the key while rendering (advisory lock) | No duplicate renders | More code for a rare case at demo volume |
| No retention | Nothing to build | Disk grows with every exported draft save |

## Consequences
Migration `0006` (whole team approves). Existing rows get `renderer_version = 'legacy'` and are re-rendered once on next request. Any edit under `templates/_extensions/quorum/` automatically invalidates the cache; render-code changes need the constant bumped (a review checklist line).
