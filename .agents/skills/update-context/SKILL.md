---
name: update-context
description: Keep the project context in docs/context (code map, glossary, lessons) and the architecture doc true after a change, so any agent can work without re-discovering the project. Use after adding or moving folders or entry points, after the user corrects you, after finding a non-obvious gotcha, or when the user says "remember this" about the project.
---

# Update the project context

Context lives in the repo so every agent and teammate shares it. Write only facts that are true now and that someone couldn't quickly get from the code. Delete lines that stopped being true.

| What happened | Update |
|---|---|
| New or moved folder, entry point, module, worker | `docs/context/codemap.md` (path, what, entry point; update "Last checked") |
| New domain term, or a term used two ways | `docs/context/glossary.md` |
| The user corrected you, or you hit a gotcha (setup step, flaky tool, surprising behaviour) | `docs/context/lessons.md`: one line, newest first: `- YYYY-MM-DD · <rule>. Why: <reason>.` |
| Components or data flow changed | `docs/architecture.md` (its own rule says same PR) |
| Setup or run steps changed | `README.md` |
| A significant choice was made (library, approach, scope) | an ADR (`adr` skill) |
| A new outside service receives data | `docs/processors.md` |

## Rules
- The same lesson twice: propose moving it into `AGENTS.md` (a shared file, so both developers approve in a PR) and delete it from `lessons.md`.
- Don't write plans or hopes as facts; plans live in `docs/plans/`.
- Keep `AGENTS.md` under about 200 lines; Codex truncates it beyond 32 KiB.
- Never put secrets, real client data or document text in context files.
- Make the change in the same branch as the work it describes.
