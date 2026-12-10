@AGENTS.md

## Claude Code specifics
Everything above applies. This part only covers what is different in Claude Code.

- **Skills** (`/make-plan`, `/implement-plan`, `/tdd`, `/verify`, `/self-review`, `/open-pr`, `/handoff`, `/update-context`, `/adr`, `/fix-build`, `/engine-eval`): the files in `.claude/skills/` point to the real instructions in `.agents/skills/`, which Codex reads too. Edit the `.agents/` file, not the pointer.
- **Subagents** (`.claude/agents/`): `planner` drafts a plan in a fresh context for big modules; `code-reviewer` and `security-reviewer` review the branch before a PR. They read and report; they never edit.
- **Hooks** (`.claude/hooks/`): at session start you get the branch, its plan and its Handoff notes. Shell commands that push to `main`/`dev`, force-push, skip hooks, merge PRs, delete work or read `.env` are blocked. Python and web files are formatted after each edit, and ruff errors are shown to you to fix.
- **Skill packs** (plugins from Matt Pocock, gstack, pstack and the Karpathy guidelines, pinned in `.claude/settings.json`): helpers inside the workflow above, never a second process. `docs/context/agent-setup.md` says which pack skill fits which step. When a pack skill disagrees with this file, this file wins: plans stay in `docs/plans/`, and nothing merges, deploys, bumps versions or skips hooks.
- **Plan mode** is fine for thinking, but the plan of record is the file in `docs/plans/`.
- **MCP**: `context7` (in `.mcp.json`) gives current library docs. Use `gh` for GitHub, not an MCP server.
- **Commits and PRs**: attribution is turned off in `.claude/settings.json`. Do not add `Co-Authored-By` or "Generated with" lines by hand.
