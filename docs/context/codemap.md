# Code map

Where things live. Update it in the same PR that adds or moves a folder, entry point or major module (`update-context` skill).

_Last checked: 2026-12-06. No application code yet: the folders below are planned (see AGENTS.md "Layout")._

| Path | What | Entry point |
|---|---|---|
| `api/` | FastAPI app: routes, version service, review, export | `api/main.py` (planned) |
| `engine/` | Requirement extraction, drafting workflow, claim checker, suggestions | |
| `contracts/` | Shared Pydantic types (both developers approve changes) | |
| `web/` | Next.js App Router frontend | `web/app/` (planned) |
| `kb/` | Existing Agentic-RAG knowledge base, reached only through the Memory API | |
| `seed/` | Synthetic Alpha/Beta demo data | |
| `docs/plans/` | Module and feature plans | `docs/plans/README.md` |
| `.agents/skills/` | Agent workflows (plan, build, verify, review, PR, handoff…) | one `SKILL.md` per folder |
| `.claude/` | Claude Code settings, hooks, subagents, skill pointers | `.claude/settings.json` |
