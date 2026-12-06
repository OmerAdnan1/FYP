---
name: make-plan
description: Write the plan for a module or a GitHub Issue before any code is written, then stop for approval. Use when starting a module (Memory, Documentation, Meeting), starting a type:feature Issue, before any change over ~50 lines or to contracts/ or migrations, or when the user asks to plan.
---

# Make a plan

No module or feature code is written until its plan file exists and a person has approved it. The plan is what the PR links to, so write it for the reviewer.

## 1. Pick the kind
- **Module plan**: `docs/plans/modules/<module>.md` from `docs/plans/_module-template.md`. For a whole module or any area that spans several Issues.
- **Feature plan**: `docs/plans/<issue>-<short-name>.md` from `docs/plans/_feature-template.md`. One per Issue; link its module plan.

No Issue number yet? Ask for it, or offer to draft the Issue text (Outcome, Done when, Report refs, Depends on).

## 2. Gather before writing
1. Read the Issue: `gh issue view <n>`. Note the report refs (FR, UC, NFR).
2. Read `AGENTS.md` rules, `docs/context/lessons.md`, `docs/context/glossary.md`, the module plan, related ADRs and the `contracts/` types involved.
3. Read the code you'll touch (`docs/context/codemap.md` says where). Look for code to reuse.
4. Check current library docs (Context7 if available) instead of relying on memory.

## 3. Settle the open questions
Ask the user only the questions whose answers would change the plan. Ask **one at a time**, each with your recommended answer and why. Don't ask what the code, docs or report already answer. Stop when the remaining unknowns wouldn't change the design; list them under "Risks and open questions".

## 4. Write the plan
Fill every section of the template:
- **Tasks** are small and ordered; each leaves the code working and names its test. Roughly one commit each.
- **Files**: name every file you expect to create or change.
- **Report rules check**: one line per rule, or "n/a".
- **Libraries**: prefer ADR-0003 defaults and what's installed. A new dependency needs a reason and the alternative considered.
- **Module plans**: the "Phases and Issues" table should be ready to turn into GitHub Issues.
- Keep it as short as the work allows. A two-day Issue fits on one screen.
- Leave `Status: Draft`.

## 5. Stop for approval
Show the file path and a five-line summary. **Do not write code.**
- Set `Status: Approved` only when the user says so (or they edit it themselves).
- Module plans, and any plan that touches `contracts/` or migrations, need both developers: suggest committing the plan (`docs: plan for #<n> <name>`) and opening a Draft PR with only the plan so the other developer can review it.
- For a module plan, offer to create the Issues from the table (`gh issue create`) after approval. Show the list first; create them only when the user agrees.
