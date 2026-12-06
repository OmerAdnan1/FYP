# ADR-0003: Library defaults

- **Status:** Proposed
- **Date:** 2026-12-06
- **Deciders:** team
- **Report impact:** none (within report Sec 4.7.2 stack)

## Context
Three developers and several AI agents will write code. Without an agreed list, each adds its own libraries and the code gets harder to read and maintain. The report fixes the stack (ADR-0001) but not the libraries inside it.

## Decision
Use the libraries below by default. Anything else needs a line in the plan's "Libraries" section (why, and what was considered instead) and, if significant, its own ADR.

| Area | Use | Not by default (why) |
|---|---|---|
| API | FastAPI, Pydantic v2, pydantic-settings | |
| Database | SQLAlchemy 2.0 (sync, `select()` style), psycopg 3, Alembic | async SQLAlchemy (harder to debug; FastAPI runs sync routes in a thread pool) |
| Vector store | qdrant-client, only behind the Memory API | |
| Model calls | the chosen provider's official SDK, with its own `timeout` and `max_retries` | LangChain or LlamaIndex in new modules (extra layers; `kb/` keeps what it already uses), tenacity (SDKs retry already) |
| Jobs | Job table in PostgreSQL, polled with `SELECT … FOR UPDATE SKIP LOCKED` | Celery, Redis, any broker (ADR-0001) |
| HTTP client | httpx2 (successor of httpx from the Pydantic team; also what FastAPI's test client uses) | requests, httpx (Starlette deprecated it for tests) |
| Logging | standard `logging` | structlog (not needed for ids/states/times) |
| Python tooling | uv workspace (one lockfile for api, engine, contracts), ruff (lint and format), pytest | black, isort, flake8 (ruff covers them) |
| Web | Next.js App Router, TypeScript (strict), Tailwind, shadcn/ui components copied into `components/ui` | other UI kits, Redux or Zustand (React state and URL params are enough for the demo) |
| Web ↔ API types | openapi-typescript (types generated from FastAPI's OpenAPI) | hand-written duplicate types |
| Web tests | Vitest and Testing Library for logic, Playwright for the demo flows | Jest, Cypress |
| Web formatting | prettier (default settings) | |
| Add only when a plan needs it | zod and react-hook-form (complex forms), TanStack Query (heavy client-side fetching) | |

## Options considered
| Option | Pros | Cons |
|---|---|---|
| A short default list (this ADR) | Readable code, fewer surprises, agents have a clear rule | Occasionally a plan has to justify a library |
| No list | No up-front decision | Every agent picks differently, more dependencies to learn |

## Consequences
`AGENTS.md`, `docs/context/python.md` and `docs/context/web.md` point here. Change this ADR in a PR when the team agrees on a different default.
