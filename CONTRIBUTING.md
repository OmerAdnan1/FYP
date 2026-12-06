# Contributing

Full process: [docs/ENGINEERING-PROCESS.md](docs/ENGINEERING-PROCESS.md). The short version:

1. **Issue first.** No code without an Issue that says what and "done when".
2. **Branch** from `main`: `feat/<issue>-<short-name>` (or `fix/`, `docs/`, `chore/`).
3. **Commit** with Conventional Commits: `feat: add version compare`.
4. **Install pre-commit once:** `pip install pre-commit && pre-commit install`. It formats, lints and scans for secrets before each commit.
5. **Open a PR**, fill the template, link the Issue (`Closes #12`).
6. **Merge** only with green CI and one approval from the other developer. Squash-merge.
7. **Done** means the Definition of Done in the process doc is met.

Shared files (`contracts/`, `api/migrations/`, `.github/`, `CLAUDE.md`) need both developers' approval.

Using Claude or another AI tool? Follow [docs/AI-USAGE-POLICY.md](docs/AI-USAGE-POLICY.md) and fill in the "AI use" line in the PR.
