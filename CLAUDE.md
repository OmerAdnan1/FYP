@AGENTS.md

## Claude Code specifics
Everything above applies. This part only covers what is different in Claude Code.

- **Our skills** (`/make-plan`, `/implement-plan`, `/tdd`, `/verify`, `/self-review`, `/open-pr`, `/handoff`, `/update-context`, `/adr`, `/fix-build`, `/engine-eval`): the files in `.claude/skills/` point to the real instructions in `.agents/skills/`, which Codex reads too. Edit the `.agents/` file, not the pointer. In Claude Code, only `verify`, `update-context` and `engine-eval` still run by default (see Skill packs).
- **Subagents** (`.claude/agents/`): `planner`, `code-reviewer`, `security-reviewer`. Kept for Codex parity; in Claude Code, Matt's `code-review` (with our security checklist) replaces the two reviewers.
- **Hooks** (`.claude/hooks/`): at session start you get the branch, its plan and its Handoff notes. Shell commands that push to `main`/`dev`, force-push, skip hooks, merge PRs, delete work or read `.env` are blocked. Python and web files are formatted after each edit, and ruff errors are shown to you to fix.
- **Skill packs come first.** Four plugins (Matt Pocock, gstack, pstack, Karpathy guidelines) are pinned in `.claude/settings.json`. When a pack skill covers a step, use it instead of ours, and run one skill per job (no duplicate reviews or security passes). `docs/context/skill-workflow.md` says which skill runs at each step and which pack skills we don't use. The team rules still apply to every skill: plans in `docs/plans/` approved by a person, handoffs copied into the plan, no merging, force-pushing, skipping hooks, co-author lines, VERSION or CHANGELOG.
- **Plan mode** is fine for thinking, but the plan of record is the file in `docs/plans/`.
- **MCP**: `context7` (in `.mcp.json`) gives current library docs. Use `gh` for GitHub, not an MCP server.
- **Commits and PRs**: attribution is turned off in `.claude/settings.json`. Do not add `Co-Authored-By` or "Generated with" lines by hand.

## Agent skills

### Issue tracker

GitHub Issues in `OmerAdnan1/FYP` via `gh`; plans stay in `docs/plans/`, linked from the issue. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default roles (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: glossary at `docs/context/glossary.md`, decisions in `docs/adr/`. See `docs/agents/domain.md`.

### Coding standards (for `code-review`)

`AGENTS.md`, `docs/context/python.md`, `docs/context/web.md` and the security checklist `.agents/skills/self-review/security.md`.

@.claude/pstack-models.md
