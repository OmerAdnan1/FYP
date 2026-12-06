# Contributing

Full process: [docs/ENGINEERING-PROCESS.md](docs/ENGINEERING-PROCESS.md). The short version:

1. **Issue first.** No code without an Issue that says what and "done when".
2. **Branch** from `dev`: `feat/<issue>-<short-name>` (or `fix/`, `docs/`, `chore/`).
3. **Plan before code.** Modules and features get a plan in [`docs/plans/`](docs/plans/README.md), approved by a person before building. Commit it first and open a Draft PR so the other developer can review it.
4. **Commit** with Conventional Commits: `feat: add version compare`. No AI co-author trailers.
5. **Install pre-commit once:** `pip install pre-commit && pre-commit install`. It formats, lints and scans for secrets before each commit.
6. **Open a PR into `dev`**, fill the template, link the Issue (`Closes #12`) and the plan (`Plan: docs/plans/12-....md`).
7. **Merge** only with green CI and one approval from the other developer. Squash-merge.
8. **Done** means the Definition of Done in the process doc is met.

Shared files (`contracts/`, `api/migrations/`, `.github/`, `AGENTS.md`, `CLAUDE.md`, `.agents/`, `.claude/`) need both developers' approval.

Using Claude Code, Codex or another AI tool? Follow [docs/AI-USAGE-POLICY.md](docs/AI-USAGE-POLICY.md); agents read [AGENTS.md](AGENTS.md). Setup notes: [docs/context/agent-setup.md](docs/context/agent-setup.md).
