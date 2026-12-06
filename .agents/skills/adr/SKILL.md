---
name: adr
description: Write an Architecture Decision Record in docs/adr for a significant choice (stack, library, approach, scope change). Use when a plan makes a decision others need to know about, when changing an existing decision, or when the user asks for an ADR.
---

# Write an ADR

1. Next number: look at `docs/adr/` (files `NNNN-<short-title>.md`). Copy `docs/adr/0000-template.md`.
2. Fill it in briefly:
   - **Status:** `Proposed`. Only the team changes it to `Accepted`. Superseding an old ADR: set the old one to `Superseded by ADR-NNNN` in the same PR.
   - **Report impact:** `none`, or the report section that must change. If the report's design changes, the PR gets the `report-impact` label (it goes into the FYP-2 report).
   - **Context**, **Decision** (one or two sentences), **Options considered** (table with real pros and cons), **Consequences** (what gets easier, harder, what we must now do).
3. Link it from the plan's "Decisions" section and, if it changes how agents should work, from `AGENTS.md` or `docs/context/`.
4. Keep it to one screen. An ADR records why; the plan records how.
