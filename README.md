# Quorum

English-only B2B meeting and document intelligence platform. FYP F26-064 (FAST-NU). Supervisor: Ms. Aqsa Khalid.

## Run it locally
Needs Git, Docker Desktop, Python 3.12 + uv, Node.js LTS.

```bash
git clone https://github.com/OmerAdnan1/FYP.git && cd FYP
cp .env.example .env              # fill in your own keys, keep USE_FAKES=true at first
docker compose up -d              # PostgreSQL + Qdrant
uv sync                           # Python for api, engine, contracts (one workspace)
pre-commit install                # format, lint and secret scan before each commit

# terminal 1: API
cd api && uv run alembic upgrade head && uv run uvicorn app.main:app --reload

# terminal 2: web
cd web && npm install && npm run dev
```
API docs: http://localhost:8000/docs · Web: http://localhost:3000

## Repo map
`api/` backend · `engine/` AI workflows · `contracts/` shared types · `web/` frontend · `kb/` knowledge base · `seed/` demo data · `docs/` process and decisions · `docs/plans/` module and feature plans · `docs/context/` project context for AI agents

## Working here
Read [CONTRIBUTING.md](CONTRIBUTING.md) first. Day-to-day work happens on `dev`; `main` only gets releases. Policies: [AI usage](docs/AI-USAGE-POLICY.md) · [Data and privacy](docs/DATA-AND-PRIVACY-POLICY.md) · [Security](SECURITY.md). Decisions: [docs/adr](docs/adr). AI agents: [AGENTS.md](AGENTS.md). First-week setup: [docs/SETUP-CHECKLIST.md](docs/SETUP-CHECKLIST.md).
