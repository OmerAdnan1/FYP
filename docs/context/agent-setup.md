# Agent setup

How the AI tooling in this repo is put together, how to use it from Claude Code or Codex, and which outside add-ons are worth installing. Changes to this setup need the whole team (CODEOWNERS).

## How it fits together

| Piece | Where | Read by |
|---|---|---|
| Rules, workflow, commands | `AGENTS.md` | Codex, Cursor, Copilot and others directly; Claude Code through `CLAUDE.md` (`@AGENTS.md` import) |
| Claude-only notes | `CLAUDE.md` (below the import) | Claude Code |
| Workflows ("skills") | `.agents/skills/<name>/SKILL.md` (the one real copy) | Codex natively; Claude Code via pointers in `.claude/skills/` |
| Subagents | `.claude/agents/` (planner, code-reviewer, security-reviewer) | Claude Code |
| Hooks | `.claude/hooks/` + `.claude/settings.json` | Claude Code |
| Permissions, attribution off | `.claude/settings.json` | Claude Code |
| MCP servers | `.mcp.json` (context7) | Claude Code |
| Project memory | `docs/context/`, `docs/plans/` (Handoff sections), `docs/adr/` | Everyone |
| Safety net for every tool | pre-commit (format, lint, gitleaks, setup check) and CI (+ Plan check) | Git and GitHub |

`scripts/check_agent_setup.py` (run by pre-commit) fails if a skill is missing its pointer, a pointer has no skill, or `AGENTS.md` grows past Codex's 32 KiB limit.

### Skills

| Skill | Use it to |
|---|---|
| `make-plan` | Write a module or feature plan, ask the open questions, stop for approval |
| `implement-plan` | Build an approved plan task by task, test first |
| `tdd` | Red, green, refactor with pytest, Vitest, Playwright |
| `verify` | Run everything CI runs, plus debug leftovers, report rules and plan checks |
| `self-review` | Review the branch by severity (with `security.md` checklist) |
| `open-pr` | Draft PR into `dev` with plan link and real test results (user-started only in Claude Code) |
| `handoff` | Save state into the plan's Handoff section before stopping or switching agents |
| `update-context` | Keep code map, glossary, lessons and architecture true |
| `adr` | Record a decision |
| `fix-build` | Get lint, tests or build green with minimal changes |
| `engine-eval` | Measure the AI engine on synthetic cases, honestly, for the report |

**Adding a skill:** create `.agents/skills/<name>/SKILL.md` with `name` and `description` frontmatter, then a pointer `.claude/skills/<name>/SKILL.md` with the same frontmatter and one line: "Read `.agents/skills/<name>/SKILL.md` and follow it exactly."

### Claude Code hooks

| Hook | What it does |
|---|---|
| `session-context.mjs` (SessionStart) | Tells Claude the branch, its plan, the plan's status and Handoff notes, and uncommitted files |
| `guard-bash.mjs` (before Bash or PowerShell) | Blocks force-push, pushing to `main` or `dev`, `--no-verify`, merging or approving PRs, `reset --hard`, `clean -f`, discarding all changes, deleting top-level paths, `docker compose down -v`, touching `.env`, printing env vars |
| `format-after-edit.mjs` (after Edit/Write) | Python: `ruff format` and `ruff check --fix` with the project's ruff; leftover errors go back to Claude. `web/`: prettier. Does nothing until those tools exist |

Hooks need Node.js (already required for `web/`). On Windows, Claude Code runs them in Git Bash.

## Team skill packs (Claude Code plugins)

Four outside skill packs are switched on for everyone in `.claude/settings.json` (`extraKnownMarketplaces` + `enabledPlugins`). Each one is pinned to a commit that was read before it was added, and `autoUpdate` is off, so the packs only change through a PR that moves the pin.

| Pack | Plugin | Pinned commit |
|---|---|---|
| Matt Pocock's skills ([mattpocock/skills](https://github.com/mattpocock/skills)) | `mattpocock-skills@mattpocock` | `de544d8` |
| gstack by Garry Tan ([garrytan/gstack](https://github.com/garrytan/gstack)) | `gstack@gstack` | `beea6d4` |
| pstack, Claude Code port of Lauren Tan's stack ([michael-denyer/pstack-claude](https://github.com/michael-denyer/pstack-claude)) | `pstack@pstack-claude` | `9f54600` |
| Karpathy guidelines ([forrestchang/andrej-karpathy-skills](https://github.com/forrestchang/andrej-karpathy-skills)) | `andrej-karpathy-skills@karpathy-skills` | `2c60614` |

**First time:** open the repo in Claude Code and accept the trust prompt. Claude Code then offers to add the marketplaces and install the plugins at the start of the session. Needs Claude Code v2.1.324 or later (pins by commit).

**gstack needs one more step.** Its plugin is only an installer. The real skills are built on your machine: run `/gstack:gstack-setup` once. It clones gstack into `~/.claude/skills/gstack` and runs `./setup`, which needs [Bun](https://bun.sh) 1.4.2+ and, on Windows, Node.js and Git Bash. Until then the gstack skills are missing, and the rest still works.

### Our workflow wins

The packs are helpers inside the steps in `AGENTS.md`, not a second process. When a pack skill and this repo disagree, `AGENTS.md` and our skills win:

- The plan of record is always `docs/plans/` (`make-plan`, then a person sets `Status: Approved`). Pack skills that write specs, tickets or design docs somewhere else (`to-spec`, `to-tickets`, gstack `office-hours`/`autoplan`) feed into that plan; they don't replace it.
- Never merge, push to `main`/`dev`, force-push or skip hooks, whatever a skill says. The hooks and deny rules block these anyway.
- No version bumps, CHANGELOG edits or co-author lines (gstack `ship` does the first two).
- Don't run the setup skills that rewrite repo files: `setup-matt-pocock-skills` (rewrites `CLAUDE.md`/`AGENTS.md`, adds `docs/agents/`) and pstack's `setup-pstack` with a project-level sheet. Personal settings only.

### Which skill at which step

| Step (`AGENTS.md`) | Our skill | Pack skills that help |
|---|---|---|
| Think before planning | | `grill-with-docs` (Matt: interview that also updates glossary and ADRs), `office-hours` (gstack: is this worth building) |
| Plan | `make-plan` | `architect` (pstack: types, signatures and module layout first), `plan-eng-review` (gstack: data flow, edge cases, tests), `domain-modeling` (Matt) |
| Build | `implement-plan`, `tdd` | `karpathy-guidelines` (always on: think first, simplest code, surgical changes), `prototype` (Matt: throwaway spike for a design question) |
| Debug | `fix-build` | `diagnosing-bugs` (Matt), `fix-ci` (pstack) |
| Verify and review | `verify`, `self-review`, `code-reviewer` | `blast-radius` (pstack: what else this can break), `interrogate` (pstack: adversarial review), `review` (gstack), `qa` (gstack, for `web/`), `deslop` (pstack) |
| PR | `open-pr` | `make-pr-easy-to-review` (pstack: PR description and reviewer guide) |
| Hand off | `handoff` | |

Not used here: gstack `ship`, `land-and-deploy`, `canary`, `setup-deploy` (they merge, deploy or bump versions); Matt's `to-tickets`/`triage` (we use GitHub Issues as they are).

## Using Codex
- Codex reads `AGENTS.md` and `.agents/skills/` on its own. Trust the project when Codex asks, or it ignores project config.
- Start a skill by name (for example "use the make-plan skill for #12"), or let Codex pick it from the description.
- Codex doesn't run the Claude hooks. Pre-commit and CI still catch formatting, secrets and missing plans, and `AGENTS.md` carries the git rules. Run `verify` yourself before a PR.
- Library docs: `codex mcp add context7 -- npx -y @upstash/context7-mcp`.
- Switching mid-feature: in the old tool run `handoff`; in the new one say "continue the plan for this branch".

## Recommended add-ons (personal, not committed)

Researched December 2026. Install them on your own machine if you want them. Keep them out of the repo so the team setup stays the same for everyone. The four team packs above are the exception, added through a whole-team PR.

| Add-on | Verdict | Why |
|---|---|---|
| **Context7** (MCP) | **Use** (already in `.mcp.json`) | Current docs for FastAPI, Pydantic, SQLAlchemy, Next.js and others, so agents don't code against old APIs. Free tier works without a key |
| **GitHub CLI `gh`** | **Use** | Issues, PRs and CI logs from the terminal. Cheaper on context than a GitHub MCP server, and both Claude and Codex can use it |
| **Matt Pocock's skills** ([mattpocock/skills](https://github.com/mattpocock/skills)) | **Team pack now** | Switched on for everyone; see "Team skill packs" above |
| **Ponytail** ([DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail)) | **Optional, try it** | Always-on "write only what the task needs" mode, plus `/ponytail-review`. Its core idea, the "ladder", is already in `AGENTS.md` under "Writing code". The big gains in its README are the author's own benchmark; an independent JetBrains test reported smaller ones (about 15% less code, 10% lower cost). It writes `shortcut:` comments into code, so check them in review. Claude: `/plugin marketplace add DietrichGebert/ponytail`, then `/plugin install ponytail@ponytail` |
| **Superpowers** (obra/superpowers) | **Skip** | A complete brainstorm → plan → execute process of its own. It would compete with `docs/plans/` and confuse which plan is the record |
| **Playwright** | **Use once `web/` exists** | Playwright Test for demo-flow tests (ADR-0003). For an agent clicking through the app, Playwright's agent CLI generally costs fewer tokens than the Playwright MCP server. Claude Code's built-in `webapp-testing` skill also works |
| **Database / Qdrant MCP servers** | **Skip** | The official Qdrant MCP server is a memory store, not a way to inspect our collections. For the dev database, `docker compose exec` with `psql` is enough |
| **Built-in Claude Code commands** (`/code-review`, `/security-review`, `/simplify`) | **Skip by default** | They overlap with our reviewers and cost usage for repeated findings. Before a PR run the `code-reviewer` subagent, plus `security-reviewer` when the change touches login, org data, uploads, model prompts, webhooks or external calls |

## What came from "everything-claude-code"

This setup started from a review of [affaan-m/everything-claude-code](https://github.com/affaan-m/everything-claude-code) (a fork from around January 2026). Every part was checked; the useful ideas were rewritten for this stack (FastAPI, Next.js, Windows and macOS, Claude Code and Codex). The rest was left out because it didn't work or didn't fit.

| From the framework | What happened here |
|---|---|
| `agents/planner`, `architect` | Merged into the `planner` subagent and the `make-plan` skill (plans are files in `docs/plans/`, not chat) |
| `agents/code-reviewer`, `security-reviewer` + `skills/security-review` | Rewritten as `code-reviewer` / `security-reviewer` subagents on top of `self-review` and its Quorum `security.md` (org isolation, prompt injection, uploads, webhooks) |
| `agents/tdd-guide`, `skills/tdd-workflow`, `commands/tdd`, `test-coverage`, `rules/testing` | `tdd` skill: pytest/Vitest/Playwright, report-rule tests, no fixed 80% coverage target |
| `agents/e2e-runner`, `commands/e2e` | Playwright section of `tdd` and `docs/context/web.md` |
| `agents/build-error-resolver`, `commands/build-fix` | `fix-build` skill (Python and web, no silencing errors) |
| `agents/refactor-cleaner`, `commands/refactor-clean` | Dead-code check in `self-review` (ruff F401/F841, ESLint) |
| `agents/doc-updater`, `commands/update-docs`, `update-codemaps` | `update-context` skill and `docs/context/codemap.md` |
| `commands/plan` | `make-plan` (named to avoid clashing with Claude Code's own plan mode) |
| `commands/verify`, `skills/verification-loop`, `commands/checkpoint` | `verify` skill, mirroring CI exactly |
| `commands/code-review` | `self-review` (Claude Code already has a built-in `/code-review`) |
| `commands/eval`, `skills/eval-harness` | `engine-eval` skill, aimed at the claim checker and extraction for the FYP report |
| `commands/learn`, `skills/continuous-learning`, memory-persistence hooks | Replaced by `docs/context/lessons.md`, plan Handoff sections and the SessionStart briefing. The original hooks only wrote empty templates and read an environment variable Claude Code doesn't set |
| `commands/orchestrate`, `rules/agents` | Left out. "Always launch agents in parallel" burns usage limits; agents are used where fresh context helps (review, big plans) |
| `rules/coding-style`, `patterns`, `skills/coding-standards`, `backend-patterns`, `frontend-patterns` | Rewritten for this stack as `docs/context/python.md` and `web.md` (their examples were Express, Supabase and Redis) |
| `rules/security`, `git-workflow` | `AGENTS.md` "Git and safety", the guard hook and `security.md` |
| `rules/performance` (model choice) | Reviewers use `sonnet`, the planner inherits your model. The original model list was out of date |
| `rules/hooks`, `hooks/hooks.json` | Rewritten. The original matchers used a syntax Claude Code doesn't support and "blocked" with exit code 1 (only 2 blocks), so they never worked. Kept the ideas: guard dangerous commands, format after edits |
| tmux hooks, `.md` file blocker, strategic-compact | Left out: tmux doesn't exist on Windows, the blocker would stop ADRs and plans, compaction prompts were noise |
| `skills/clickhouse-io`, `project-guidelines-example`, package-manager scripts, `/setup-pm` | Left out: different stack (we use uv and npm) |
| `contexts/` (dev, review, research modes) | Left out: the skills carry the mode for each task |
| `mcp-configs/` (GitHub, Supabase, Vercel, Railway…) | Only Context7 kept. Each MCP server costs context on every request; `gh` covers GitHub |
| `examples/`, `WORLDFLOWAI.md` | Left out: another company's notes and sample sessions |
