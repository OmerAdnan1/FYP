---
name: fix-build
description: Get a failing lint, type check, test run, migration or build green with the smallest safe changes and no refactoring. Use when ruff, pytest, alembic, ESLint, tsc, next build or CI fails.
---

# Fix the build

Goal: green, with the smallest diff that fixes the real cause. No redesigns, no unrelated clean-up.

1. Reproduce locally with the exact failing command (see `verify` for the list, or copy it from the CI log: `gh pr checks`, `gh run view <id> --log-failed`).
2. Read the **first** error carefully; later errors often follow from it.
3. Find the cause in the code, then fix that cause. Typical ones:
   - Python: import path, missing dependency in `pyproject.toml` (`uv add <pkg>` only if the plan allows it), type or signature mismatch, fixture missing, migration out of step (`uv run alembic check`).
   - Web: wrong import, missing type, server and client component mismatch (`"use client"`), env var missing at build time.
4. Re-run the same command. Repeat until green, then run the full `verify`.

## Don't
- Silence errors: no `# noqa`, `# type: ignore`, `any`, `@ts-ignore`, `eslint-disable`, skipped or deleted tests, unless there's a written reason and the user agrees.
- Change `contracts/` or migrations to make an error go away (both developers decide those).
- Keep trying the same fix. After three failed attempts on the same error, stop and report what you tried and what you think is happening.
