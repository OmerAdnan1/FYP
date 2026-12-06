# Code map

Where things live. Update it in the same PR that adds or moves a folder, entry point or major module (`update-context` skill).

_Last checked: 2026-12-06 (app skeleton, Issue #6)._

| Path | What | Entry point |
|---|---|---|
| `pyproject.toml`, `uv.lock` | uv workspace for all Python code; ruff and pytest config | run Python commands from the repo root |
| `api/app/` | FastAPI app, one folder per feature (`health/` so far) | `api/app/main.py` (`uv run uvicorn app.main:app`) |
| `api/app/config.py` | Settings from env vars / `.env` | `get_settings()` |
| `api/app/db.py` | SQLAlchemy engine, `Base`, `DbSession` dependency | |
| `api/migrations/` | Alembic migrations (whole team approves) | `cd api && uv run alembic upgrade head` |
| `api/tests/` | API tests (pytest, `TestClient`) | `uv run pytest` |
| `engine/src/quorum_engine/` | Requirement extraction, drafting workflow, claim checker, suggestions (empty so far) | |
| `contracts/src/quorum_contracts/` | Shared Pydantic types (whole team approves changes; empty so far) | |
| `web/app/` | Next.js App Router pages | `web/app/page.tsx`, `web/app/layout.tsx` |
| `kb/` | Existing Agentic-RAG knowledge base (to be imported), reached only through the Memory API | |
| `seed/` | Synthetic Alpha/Beta demo data | |
| `docker-compose.yml` | Local PostgreSQL 17 and Qdrant | `docker compose up -d` |
| `docs/plans/` | Module and feature plans | `docs/plans/README.md` |
| `.agents/skills/` | Agent workflows (plan, build, verify, review, PR, handoff…) | one `SKILL.md` per folder |
| `.claude/` | Claude Code settings, hooks, subagents, skill pointers | `.claude/settings.json` |
