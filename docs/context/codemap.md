# Code map

Where things live. Update it in the same PR that adds or moves a folder, entry point or major module (`update-context` skill).

_Last checked: 2026-12-10 (Documentation module through D2-2; guided-flow UI #42). Full module contract: `docs/contract.md`._

| Path | What | Entry point |
|---|---|---|
| `pyproject.toml`, `uv.lock` | uv workspace for all Python code; ruff and pytest config | run Python commands from the repo root |
| `api/app/` | FastAPI app, one folder per feature | `api/app/main.py` (`uv run uvicorn app.main:app`) |
| `api/app/auth/` | Organizations, users, session cookie, dev login, `CurrentUser` | `uv run python -m app.auth.seed` (seed users) |
| `api/app/documents/git_store.py` | The only code that opens document Git repos (draft branch, `vN` tags, `main` = approved) | |
| `api/app/documents/`, `api/app/versions/` | Documents, versions, state machine, sections, pictures, routes | `versions/service.py` |
| `api/app/compare/` | Compare two versions: sections added, removed, moved, renamed, edited | `sections.py` (`compare()`), `GET /versions/{a}/compare/{b}` |
| `api/app/review/` | Review comments anchored to exact words; the version a reviewer last decided on | `GET/POST /versions/{id}/comments`, `GET /versions/{id}/last-reviewed` |
| `api/app/maintenance/` | Nightly reconcile (failed submits, orphan repos, tag check) and `git bundle` backups | `uv run python -m app.maintenance.reconcile` (from `api/`) |
| `api/app/jobs/` | Background Jobs table and worker | `uv run python -m app.jobs.worker` (from `api/`) |
| `api/app/export/` | Quarto render (Word, PDF, DRAFT stamp), templates, render Job, cache, download | `quarto.py` (also a CLI), `templates.py` |
| `engine/src/quorum_engine/format_check.py` | Pandoc AST check of the allowed Markdown | `check()`, `to_ast()` |
| `engine/src/quorum_engine/tables.py`, `sequences.py` | Tables from Pandoc's tree and their cell-by-cell compare; longest common subsequence | `tables_in()`, `compare_tables()`, `common_pairs()` |
| `engine/src/quorum_engine/drafting/` | M7 AI section writer: outline from requirement groups, writer prompts, plain-code validator with the number guard, regenerate-then-gap loop (no DB, Git or API) | `build_outline()`, `pick_outline()`, `validate()`, `find_numbers()`, `draft_section()`; M10 rewrites: `rewrite.rewrite_text()`, `splice.py` |
| `engine/src/quorum_engine/llm.py` | The one model interface (`LLM.complete_json`), `OpenAICompatibleLLM` (Puter by default, OpenAI, Ollama), model errors | `make_client()`; `api/app/llm.py` `get_llm()` picks it or `drafting/fake.py` `FakeLLM` from settings |
| `api/app/generation/` | Generate (M7): `POST /documents/{id}/generate` (Job `generate`), `GET /documents/{id}/coverage`, `generation_runs` table; `sources.py` holds the M4/M5/M6 fakes | `service.run_generate_job()` |
| `api/app/suggestions/` | Suggestions (M10): `POST/GET /versions/{id}/suggestions` (Job `suggest`), `POST /suggestions/{id}/accept` (one `suggestion` commit) and `/reject`; `suggestions` table | `service.run_suggest_job()`, `service.accept()`; web: `suggest-panel.tsx`, `lib/suggestions.ts` |
| `seed/requirements/` | Synthetic RFP requirements for the M7 fakes (provisional until M6) | `beta-rfp-2026-21.json` |
| `templates/_outlines/<name>/v<N>/` | Document outlines (structure, not look): `alpha-tender@v1`, `starter-tender@v1`, `starter-proposal@v1` | `outline.json` |
| `templates/_extensions/quorum/` | Quarto extension: `gap`/`input` shortcodes, stamp filter | copied in at render time |
| `templates/<name>/v<N>/` | Company templates (`alpha-tender@v1`, `starter@v1`): template.json, built `_brand.yml` + `reference.docx`, optional `page.typ` + logo | `uv run python -m app.export.template_build <folder>` (from `api/`) |
| `seed/documents/alpha-tender/` | Hand-written example document | |
| `web/app/projects/` | The guided flow (#42): projects list, project overview, and the steps Brief (`new/`), Template, Requirements, Evidence, Checklist; `step-frame.tsx` (stepper + footer), `use-project.ts` | `page.tsx` (`/projects`, where `/` redirects) |
| `web/app/documents/` | The documents form (still how a real project starts), the version editor (the Draft step: `editor-header.tsx`, `side-panels.tsx`, CodeMirror, preview, history, export) and the compare screen | `versions/[versionId]/page.tsx` |
| `web/components/ui/` | Shared look: Button, Badge (claim states), Card, Stepper, StageBar, AppHeader, Field, DemoNotice; their logic in `steps.ts`, `badge-tones.ts`, `initials.ts` | |
| `web/lib/projects/` | Guided-flow data and rules: `source.ts` (the one data seam: real API where it exists, demo fixtures behind `NEXT_PUBLIC_DEMO_DATA`), `demo-data.ts`, `stages.ts`, `requirements.ts`, `evidence.ts`, `checklist.ts`, `brief.ts`, `templates.ts` (mirrors `templates/`) | `source.ts` |
| `web/e2e/`, `web/playwright.config.ts` | Playwright end-to-end tests: review, generate, suggest, projects list, project overview, guided flow on demo data (starts API, worker and web with demo data on) | `npm run e2e` |
| `web/lib/` | API client, generated API types, preview, table paste, Job polling, word diff | `api.ts` |
| `api/app/config.py` | Settings from env vars / `.env` | `get_settings()` |
| `api/app/db.py` | SQLAlchemy engine, `Base`, `DbSession` dependency | |
| `api/migrations/` | Alembic migrations (whole team approves) | `cd api && uv run alembic upgrade head` |
| `api/tests/` | API tests (pytest, `TestClient`) | `uv run pytest` |
| `engine/src/quorum_engine/` | Format check (built); drafting and suggestions (built); requirement extraction, claim checker (to come) | |
| `contracts/src/quorum_contracts/` | Shared Pydantic types (whole team approves changes; empty so far) | |
| `web/app/` | Next.js App Router pages | `web/app/page.tsx`, `web/app/layout.tsx` |
| `kb/` | Existing Agentic-RAG knowledge base (to be imported), reached only through the Memory API | |
| `seed/` | Synthetic Alpha/Beta demo data | |
| `docker-compose.yml` | Local PostgreSQL 17 and Qdrant | `docker compose up -d` |
| `docs/plans/` | Module and feature plans | `docs/plans/README.md` |
| `.agents/skills/` | Agent workflows (plan, build, verify, review, PR, handoff…) | one `SKILL.md` per folder |
| `.claude/` | Claude Code settings, hooks, subagents, skill pointers | `.claude/settings.json` |
