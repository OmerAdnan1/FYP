# Plan: Repo setup: app skeleton, green CI, team docs (#6)

- **Status:** Done
- **Issue:** #6 · **Module plan:** none (repo-wide setup)
- **Branch:** `chore/6-app-skeleton`
- **Report refs:** Sec 4.7.2 (stack), Ch5 (components)
- **Owner:** Omer Adnan

<!-- Approved by Omer in the Claude Code session on 2026-12-06 ("make it ... complete everything"). -->

## Goal and done when
A clean checkout has the agreed folder structure, runs locally with the README steps, and every CI check passes, so feature work can start. Done when the Issue's checks are true: folders exist, `docker compose up -d` and `alembic upgrade head` work, CI (python, web, secrets, plan) is green on the PR, Dependabot PRs are labelled `no-plan`, and the docs describe the three-person team.

## Out of scope
- Any domain code (versions, claims, documents, auth). The skeleton only proves the wiring.
- Importing the existing knowledge base into `kb/`. That gets its own Issue.
- Choosing hosting (needs its own ADR).

## Approach
- **Python: one uv workspace** at the repo root with three members: `api/` (FastAPI app), `engine/` and `contracts/` (libraries, `src/` layout). One `uv.lock` and one `.venv` for everything; ruff and pytest configured once in the root `pyproject.toml`. This is uv's standard layout for several Python packages in one repo.
- **API** follows FastAPI's "bigger applications" layout: `api/app/main.py` creates the app, `config.py` reads settings, `db.py` sets up SQLAlchemy, and each feature gets its own folder (`app/health/` for now). Alembic lives in `api/migrations/` (already named in CODEOWNERS).
- **Web**: `create-next-app` (TypeScript, Tailwind, ESLint, App Router, no `src/`), trimmed to a placeholder page, plus prettier, as the format hook expects.
- **Docker Compose**: PostgreSQL 17 (same as CI) and Qdrant, with named volumes.
- **CI**: one `python` job at the repo root (lint, format check, migrations, `alembic check`, pytest) instead of `api` only, so `engine/` and `contracts/` are checked too.
- **Dependabot**: `uv` at the root instead of `pip` in `/api`, grouped weekly PRs, and the `no-plan` label so the Plan check passes.
- **Pre-commit**: ruff pinned to the same version as `uv.lock`, so the hook and CI never disagree on formatting.
- **Dockerfiles** for `api/` and `web/` (CD builds them on `main`), only if they can be built and tested locally.

## Files
| File | New / changed | What |
|---|---|---|
| `pyproject.toml`, `uv.lock`, `.python-version` | new | uv workspace, ruff and pytest config |
| `api/pyproject.toml`, `api/app/**`, `api/tests/test_health.py` | new | FastAPI app, settings, database session, `/health` |
| `api/alembic.ini`, `api/migrations/**` | new | Alembic set up for `Base.metadata` and `DATABASE_URL` |
| `engine/**`, `contracts/**` | new | empty libraries with READMEs |
| `web/**` | new | Next.js app |
| `kb/README.md`, `seed/README.md` | new | what goes there and the rules |
| `docker-compose.yml` | new | PostgreSQL + Qdrant |
| `api/Dockerfile`, `web/Dockerfile`, `.dockerignore` | new (if testable) | images for CD |
| `.github/workflows/ci.yml`, `cd.yml`, `.github/dependabot.yml`, `.pre-commit-config.yaml` | changed | as in Approach |
| `.claude/hooks/format-after-edit.mjs` | changed | use the workspace root's ruff |
| `AGENTS.md`, `README.md`, `docs/**` | changed | commands, layout, three-person team |

## Contracts and migrations
`contracts/` is created empty (no types). No migrations, only the Alembic setup. Both are shared files, so the PR needs the whole team.

## Report rules check
| Rule | How this plan respects it |
|---|---|
| 1 org_id from session | n/a (no tables yet); `Base` docstring states the rule |
| 2 submitted versions never change | n/a |
| 3 claim states, max 2 regenerations | n/a |
| 4 missing input | n/a |
| 5 drafts are never evidence | n/a |
| 6 document text is data | n/a |
| 7 timeouts, retries, Jobs | n/a |
| 8 logs: ids, states, times | no logging added |
| 9 humans decide | n/a |

## Libraries
All from ADR-0003: FastAPI, uvicorn, pydantic-settings, SQLAlchemy, psycopg, Alembic, pytest, httpx2, ruff; Next.js, Tailwind, ESLint. New: prettier (web formatting, used by the format hook). httpx2 replaces httpx because Starlette deprecated httpx for its test client. Both added to ADR-0003.

## Tasks
- [x] 1. uv workspace with `api`, `engine`, `contracts` (test: `uv sync --locked` works, ruff passes)
- [x] 2. FastAPI app with settings, database session and `/health` (test: `test_health_returns_ok`)
- [x] 3. Alembic in `api/migrations` (test: `alembic upgrade head` and `alembic check` against Docker PostgreSQL)
- [x] 4. `docker-compose.yml` (test: both services start and are reachable)
- [x] 5. Next.js app in `web/` (test: `npm run lint`, `npx tsc --noEmit`, `npm run build`)
- [x] 6. `kb/` and `seed/` READMEs
- [x] 7. CI, Dependabot and pre-commit updates (test: CI green on the PR)
- [ ] ~~8. Dockerfiles~~ moved to the hosting Issue (see Changes during build)
- [x] 9. Docs: commands, code map, three-person team

## Test plan
- Automated: the full `verify` locally, then CI on the PR.
- Manual: `docker compose up -d`, run the API, open http://localhost:8000/health and http://localhost:3000.

## Risks and open questions
- `kb/` will be linted once its code is imported. It is excluded from ruff until then, so old code doesn't block CI.

## Changes during build
- 2026-12-06 · Dockerfiles moved out of this Issue. CD only builds them on `main`, which doesn't exist until the first release, and how they're built depends on the hosting choice (its own ADR). Building them now would be guesswork.
- 2026-12-06 · httpx2 replaces httpx as the test client's HTTP library: Starlette deprecated httpx for its test client.
- 2026-12-06 · `npm run typecheck` (`next typegen && tsc --noEmit`) replaces `npx tsc --noEmit`: Next.js 16 generates route types such as `LayoutProps` that a fresh checkout doesn't have.

## Handoff
_Updated 2026-12-06 by Claude Code._
- **State:** all tasks done except 8 (Dockerfiles, moved to the hosting Issue). Local checks pass: uv sync --locked, ruff, pytest, Alembic upgrade/check against Docker PostgreSQL, web lint/prettier/typecheck/build, pre-commit on all files.
- **Next steps:** 1) a teammate reviews and approves the PR; 2) after merge, add `python` and `web` to the required checks on `dev`; 3) let Dependabot recreate its PRs on the new config.
- **Watch out for:** keep the pre-commit ruff rev equal to the ruff in `uv.lock`; run Python commands from the repo root.
