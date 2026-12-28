# Quorum

English-only B2B meeting and document intelligence platform. FYP F26-064 (FAST-NU). Supervisor: Ms. Aqsa Khalid.

Team: [@OmerAdnan1](https://github.com/OmerAdnan1) · [@SyedSaadAsif](https://github.com/SyedSaadAsif) · [@KhazinAwan](https://github.com/KhazinAwan)

---

## 1. Install the tools (once per machine)

| Tool | Why | Get it |
|---|---|---|
| Git | version control (on Windows it also gives Git Bash, which Claude Code needs) | https://git-scm.com |
| Docker Desktop | runs PostgreSQL and Qdrant locally | https://www.docker.com/products/docker-desktop |
| uv | Python and its packages (installs Python 3.12 for you) | https://docs.astral.sh/uv/getting-started/installation/ |
| Node.js (version in `.nvmrc`) | the web app | https://nodejs.org, or `nvm install` in the repo |
| Quarto 1.11.9 (bundles Pandoc and Typst) | renders documents to Word and PDF ([ADR-0004](docs/adr/0004-document-format-and-rendering.md)) | `winget install --id Posit.Quarto --version 1.11.9`, or https://quarto.org/docs/download/ |
| GitHub CLI `gh` | Issues and PRs from the terminal (agents use it too) | https://cli.github.com, then `gh auth login` |
| pre-commit | formats, lints and scans for secrets before each commit | `uv tool install pre-commit` |
| Quarto 1.11.9 | Word and PDF exports, and the Pandoc that checks every save | `winget install --id Posit.Quarto --version 1.11.9`, or https://quarto.org/docs/download/ |

## 2. Get the project running

```bash
git clone https://github.com/OmerAdnan1/FYP.git && cd FYP   # you land on dev
cp .env.example .env              # add your own keys; keep USE_FAKES=true (no paid model calls)
pre-commit install                # once per clone
docker compose up -d              # PostgreSQL + Qdrant (Docker Desktop must be running)
                                  # or Supabase: DATABASE_URL = the session pooler, port 5432 (docs/contract.md section 11)
uv sync                           # Python for api, engine, contracts

# terminal 1: API → http://localhost:8000/docs
cd api && uv run alembic upgrade head && uv run uvicorn app.main:app --reload

# terminal 2: web → http://localhost:3000
cd web && npm install && npm run dev
```

Stop the services with `docker compose down` (your data is kept).

## 3. How we work

`main` gets releases only. Everything else goes through **`dev`**, which is protected: changes arrive only by PR, approved by a teammate, with green checks.

1. **Pick an Issue** on GitHub and assign it to yourself.
2. **Branch from `dev`:**
   ```bash
   git switch dev && git pull
   git switch -c feat/12-version-history      # feat|fix|docs|chore / <issue>-<short-name>
   ```
3. **Plan before code.** Write `docs/plans/12-version-history.md` from the template (or ask your AI agent to run `make-plan`). Commit it, push, and open a **Draft PR** so a teammate can check the plan. Code starts once the plan says `Status: Approved`. Small fixes, docs and chores skip the plan: add the `no-plan` label to the PR.
4. **Build** in small commits with tests: `feat: add version compare route` ([Conventional Commits](https://www.conventionalcommits.org)).
5. **Check** before pushing (the same checks CI runs):
   ```bash
   uv run ruff check . && uv run ruff format --check . && uv run pytest     # repo root
   cd web && npm run lint && npm run typecheck && npm run build
   ```
6. **PR into `dev`**: fill the template, link the Issue (`Closes #12`) and the plan (`Plan: docs/plans/12-version-history.md`). One approval plus green checks, then **squash merge**.

The full rules are in [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/ENGINEERING-PROCESS.md](docs/ENGINEERING-PROCESS.md). The report rules that code must never break are in [AGENTS.md](AGENTS.md).

### Useful commands

| Task | Command |
|---|---|
| Run Python tests | `uv run pytest` (repo root) |
| Format Python | `uv run ruff format . && uv run ruff check . --fix` |
| Add a Python package | `uv add --package quorum-api <pkg>` (or `quorum-engine`, `quorum-contracts`) |
| New DB migration | `cd api && uv run alembic revision --autogenerate -m "add versions table"` then `uv run alembic upgrade head` |
| Format web code | `cd web && npm run format` |
| Add a web package | `cd web && npm install <pkg>` |

A new library needs a reason in the plan; check [ADR-0003](docs/adr/0003-library-defaults.md) first.

## 4. Using Claude Code (or Codex) with this repo

The AI setup lives in the repo, so you get it just by cloning. Nothing to copy.

**Claude Code**
1. Install it: https://docs.claude.com/en/docs/claude-code (CLI, or the VS Code extension). On Windows, install Git first.
2. Open a terminal in the `FYP` folder and run `claude`. Trust the folder when asked, and **approve the `context7` MCP server** (it gives Claude current library docs).
3. That's it. Claude reads `CLAUDE.md` → `AGENTS.md` and loads the project's settings automatically:
   - **Skill packs**: four plugins (Matt Pocock, pstack, Karpathy, gstack) do most steps. Install them once with [skill-packs-setup.md](docs/context/skill-packs-setup.md); [skill-workflow.md](docs/context/skill-workflow.md) says which skill runs when.
   - **Our own skills** (type them as commands). Claude starts `/verify`, `/update-context` and `/engine-eval` by itself; the others are for Codex, or for you if the packs aren't installed:

     | Command | What it does |
     |---|---|
     | `/make-plan` | writes the plan for an Issue or module, asks questions, stops for approval |
     | `/implement-plan` | builds an approved plan task by task, tests first |
     | `/verify` | runs every check CI runs |
     | `/self-review` | reviews your branch against the plan and the report rules |
     | `/open-pr` | opens the PR with the plan link |
     | `/handoff` | saves where you stopped into the plan, so you (or another agent) can continue |
     | `/tdd`, `/fix-build`, `/adr`, `/update-context`, `/engine-eval` | as named |

   - **Hooks**: each session starts with a briefing on your branch's plan. Dangerous commands are blocked (push to `main`/`dev`, force-push, reading `.env`…), and files are formatted after edits.
   - **Subagents**: `code-reviewer`, `security-reviewer`, `planner`.
   - Commits and PRs get **no** Claude co-author line (switched off in `.claude/settings.json`).
4. A typical session: *"Start Issue #12"* → a few questions → Claude writes the plan → you approve → *"build the approved plan"* (tests first, then one review) → `/verify` → draft PR. End with `/mattpocock-skills:handoff`.
5. Personal settings go in `.claude/settings.local.json` (git ignores it). Don't change the shared `.claude/settings.json` without a PR.

**Codex** reads `AGENTS.md` and the skills in `.agents/skills/` on its own. Install it (`npm i -g @openai/codex`), run `codex` in the folder and trust the project. Ask it to "use the make-plan skill for #12". Switching tools mid-feature? Run `handoff` first.

More detail, and optional add-ons: [docs/context/agent-setup.md](docs/context/agent-setup.md). Rules for AI use (what never goes into a prompt, how to disclose it in PRs): [docs/AI-USAGE-POLICY.md](docs/AI-USAGE-POLICY.md).

## 5. Troubleshooting

| Problem | Fix |
|---|---|
| `docker compose up` fails / can't connect | Start Docker Desktop and wait until it says "running" |
| Port 5432 already in use | Another PostgreSQL is running: stop it, or change the port in `docker-compose.yml` and `.env` |
| A commit is rejected because "files were modified by this hook" | pre-commit fixed the formatting: `git add` the files and commit again |
| CI says `uv.lock` is out of date | Run `uv lock`, then commit `uv.lock` |
| The **Plan check** fails on your PR | Add `Plan: docs/plans/<file>.md` to the PR body (plan must be Approved), or the `no-plan` label for small fixes |
| Claude Code doesn't show the skills | Start `claude` from the repo folder, not a parent folder |
| WSL: `docker` says it can't connect to `/var/run/docker.sock` | In Docker Desktop turn on Settings → Resources → WSL Integration for your distro, then restart Docker Desktop **while Ubuntu is running** (whale icon → Restart). Needed again if Ubuntu restarts and the error comes back |
| WSL: `npm`/`node` is the Windows one (path starts with `/mnt/c/`) | Install Node inside WSL with [nvm](https://github.com/nvm-sh/nvm), then `nvm install` in the repo (reads `.nvmrc`) |

## Repo map

`api/` FastAPI backend · `engine/` AI workflows · `contracts/` shared types · `web/` Next.js frontend · `kb/` knowledge base · `seed/` synthetic demo data · `docs/` process, policies, ADRs · `docs/plans/` plans · `docs/context/` project context for AI agents. Details: [docs/context/codemap.md](docs/context/codemap.md).

Policies: [AI usage](docs/AI-USAGE-POLICY.md) · [Data and privacy](docs/DATA-AND-PRIVACY-POLICY.md) · [Security](SECURITY.md) · Decisions: [docs/adr](docs/adr) · Team setup: [docs/SETUP-CHECKLIST.md](docs/SETUP-CHECKLIST.md)
