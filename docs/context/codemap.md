# Code map

Where things live. Update it in the same PR that adds or moves a folder, entry point or major module (`update-context` skill).

_Last checked: 2026-12-07 (document templates, Issue #15)._

| Path | What | Entry point |
|---|---|---|
| `pyproject.toml`, `uv.lock` | uv workspace for all Python code; ruff and pytest config | run Python commands from the repo root |
| `api/app/` | FastAPI app, one folder per feature (`health/` so far) | `api/app/main.py` (`uv run uvicorn app.main:app`) |
| `api/app/config.py` | Settings from env vars / `.env` | `get_settings()` |
| `api/app/db.py` | SQLAlchemy engine, `Base`, `DbSession` dependency | |
| `api/migrations/` | Alembic migrations (whole team approves) | `cd api && uv run alembic upgrade head` |
| `api/tests/` | API tests (pytest, `TestClient`) | `uv run pytest` |
| `engine/src/quorum_engine/` | AI and document logic with no web code: requirement extraction, drafting, claim checker, suggestions (to come) | |
| `engine/src/quorum_engine/templates.py` | Find company templates by ref (`alpha-tender@v1`) and copy one into a render folder | `get_template()`, `install_template()` |
| `engine/src/quorum_engine/rendering.py` | Render a document folder to DOCX or PDF with Quarto, in a temporary copy; draft watermark | `render_document()` |
| `templates/` | Company templates, one folder per version (`<name>/v<N>/`, never edited once published), and the shared `quorum` Quarto extension (`gap`, `input` shortcodes and render filters) in `templates/_extensions/quorum/` | ADR-0004 |
| `scripts/render_document.py` | Render a document folder by hand | `uv run python scripts/render_document.py seed/documents/alpha-tender --to pdf` |
| `scripts/build_reference_docs.py` | Build a template's Word `reference.docx` and `reference-draft.docx` from its `template.toml` | `uv run python scripts/build_reference_docs.py templates/alpha-tender/v1` |
| `contracts/src/quorum_contracts/` | Shared Pydantic types (whole team approves changes; empty so far) | |
| `web/app/` | Next.js App Router pages | `web/app/page.tsx`, `web/app/layout.tsx` |
| `kb/` | Existing Agentic-RAG knowledge base (to be imported), reached only through the Memory API | |
| `seed/` | Synthetic Alpha/Beta demo data | |
| `seed/documents/` | Sample documents in the document layout (Alpha tender, Alpha proposal); test input for rendering and other modules | |
| `docker-compose.yml` | Local PostgreSQL 17 and Qdrant | `docker compose up -d` |
| `docs/plans/` | Module and feature plans | `docs/plans/README.md` |
| `.agents/skills/` | Agent workflows (plan, build, verify, review, PR, handoff…) | one `SKILL.md` per folder |
| `.claude/` | Claude Code settings, hooks, subagents, skill pointers | `.claude/settings.json` |
