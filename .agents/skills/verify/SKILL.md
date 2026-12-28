---
name: verify
description: Run the same checks CI runs (ruff, pytest, migrations, ESLint, tsc, build, secret scan) plus repo-specific checks on the current changes, and report a pass/fail table. Use before saying work is done, before a commit you're unsure about, and before opening a PR.
---

# Verify

Never report a check as passing unless you ran it in this session. If you couldn't run it, say "not run" and why.

## 1. What changed
`git diff --name-only origin/dev...HEAD` plus `git status --short`. Run the sections for the areas touched (all of them if unsure).

After `uv sync`, run the checks at the same time (one tool call, each with its own output and exit code) and report every result. Two exceptions run in order: migrations before pytest, and web `typecheck` before `build` (both write to `.next`).

## 2. Python (api/, engine/, contracts/), from the repo root
```bash
uv sync --locked --all-packages
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
```
If models or migrations changed: `docker compose up -d`, then `cd api && uv run alembic upgrade head && uv run alembic check` (no model changes without a migration). If you started the services for this check, stop them afterwards with `docker compose down`; leave them running if they were already up.

## 3. Web (web/)
```bash
cd web
npm run lint
npm run format:check
npm run typecheck
npm run build
npm test --if-present
```

## 4. Repo checks
- **Pre-commit on the changes** (formatting, private keys, gitleaks): `pre-commit run --from-ref origin/dev --to-ref HEAD`, and `pre-commit run --files <uncommitted files>`.
- **Debug leftovers** in the diff: `print(`, `breakpoint()`, `pdb`, `console.log`, `debugger`, commented-out code, `TODO` without an Issue number.
- **Report rules** (read the diff): new queries filter by `org_id` from the session; no update to submitted versions; only allowed claim states; logs don't include text; no auto-accepting suggestions.
- **Real data**: no real names, companies, emails or documents in code, tests or fixtures.
- **Plan**: every task ticked, "Changes during build" filled in if the approach changed, Status correct.

## 5. Report
```
| Check            | Result | Notes |
|------------------|--------|-------|
| ruff             | PASS   |       |
| pytest           | FAIL   | 2 failed: test_x, test_y |
| web build        | not run | web/ not touched |
...
Overall: READY / NOT READY (what blocks it)
```
If something fails, fix it (or use `fix-build`) and run the check again before reporting READY.
