---
name: handoff
description: Save where the work stands into the plan's Handoff section so another agent (Claude, Codex) or person can continue with no other context. Use at the end of a session, before switching agents or machines, before compacting a long conversation, or when the user says "handoff" or "save progress".
---

# Hand off

The next reader has no access to this conversation. Write only what they need to continue, in the repo, not in chat.

1. Find the plan for the branch (`docs/plans/<issue>-*.md`). No plan (a `no-plan` change)? Put the same notes in the PR description or give them to the user to keep, and stop here.
2. Check the facts: `git status --short`, `git log --oneline -5`, which plan tasks are ticked, what the last test run showed.
3. **Replace** the plan's `## Handoff` section (don't append) with at most about 15 lines:
   ```
   ## Handoff
   _Updated YYYY-MM-DD by <agent or person>._
   - **State:** tasks 1–3 done and committed; task 4 half done (route written, test failing on 404 vs 403).
   - **Next steps:** 1) make test_cross_org_read pass in api/versions/test_versions.py  2) task 5 ...
   - **Watch out for:** migrations need `docker compose up -d` first; don't touch contracts/ (needs the whole team).
   - **Uncommitted:** api/versions/service.py (work in progress)
   ```
4. If you learned something non-obvious, also run `update-context` (lessons, glossary, codemap).
5. Tell the user what you wrote and whether anything is uncommitted.
