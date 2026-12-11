# Lessons

Corrections and gotchas learned while working, so the next session (any agent, any person) doesn't repeat them. One line each: the rule, then why. Newest first.

When the same lesson shows up twice, move it into `AGENTS.md` in a PR and delete it here.

<!-- Format:
- YYYY-MM-DD · <rule to follow>. Why: <what went wrong or what is non-obvious>.
-->

- 2026-12-11 · Give made-up keys in tests an obviously fake, low-randomness value such as `"test-key-not-real"`. Why: gitleaks in pre-commit flagged `"ff-key-must-never-be-logged-7f3a"` as a real secret and blocked the commit; don't silence it with `gitleaks:allow`.
- 2026-12-11 · Regenerate `web/lib/api-types.ts` without a running API: dump `app.openapi()` to a JSON file (with `DEV_LOGIN=true` set for that command), run `npx openapi-typescript <file> -o lib/api-types.ts`, then `npx prettier --write lib/api-types.ts`. Why: the API needs `.env` and a database to start, and the committed file is prettier-formatted, so skipping prettier gives a 3,000-line diff.
- 2026-12-10 · A dynamic route's `page.tsx` stays a server component that wraps the client part in `<Suspense>` and passes `params` on as a promise. Why: `cacheComponents` is on, so a `"use client"` page that reads `params` fails `next build` ("uncached or runtime data during prerendering"), though typecheck and lint pass.
- 2026-12-10 · In API tests, query rows by this test's ids, never "any row". Why: e2e runs commit real rows to the dev database, so `select(GenerationRun).first()` failed only in the full suite.
- 2026-12-10 · Run the whole `uv run pytest` (or at least `api/tests/export/test_export_contract.py`) before committing a new Job error code. Why: that test checks every code has a message in `web/lib/jobs.ts`; M7 phase 6 was committed with it failing.
- 2026-12-10 · After writing a test first, run `uv run ruff check --fix <test file>` once the module it imports exists. Why: the format hook sorts the test's imports while the module is still missing, files it with the third-party imports, and `ruff check` then fails on the import order.
- 2026-12-09 · Use Quarto's bundled Pandoc, never a system one (`find_pandoc` order: configured, Quarto's, PATH). Why: a system Pandoc 3.1.3 on PATH made the format check reject valid documents that Quarto renders (ADR-0006).
- 2026-12-07 · Add an import in the same edit as its first use (or after it). Why: the format hook runs `ruff --fix` after every edit and deletes an import that isn't used yet.
- 2026-12-07 · Don't use Quarto's brand `logo` for Typst; put logos in the template's `page.typ` header. Why: the brand logo sets the page background, which replaces the DRAFT watermark.
- 2026-12-07 · Write picture paths as `assets/<name>`, never `../assets/`. Why: Quarto's include pastes sections into `document.qmd`, and Typst refuses paths outside the project.
- 2026-12-07 · For Python or Lua strings with `\n` or backslashes, use the Edit tool or a script file, not a shell heredoc. Why: heredoc edits repeatedly mangled escapes and broke the code.
- 2026-12-07 · Run `uv run ruff check --fix .` from the repo root before committing Python. Why: the edit hook's ruff sorts `quorum_engine` imports as third-party, the root config as first-party, so CI's ruff can still fail after the hook passed.
- 2026-12-07 · After `winget install` of Quarto, an already-open Git Bash doesn't see it: run `export PATH="/c/Program Files/Quarto/bin:$PATH"` or open a new terminal. Render tests skip silently when Quarto isn't found.
- 2026-12-07 · When testing rendered text, replace ` ` with a space. Why: Quarto joins "Figure"/"Table" and the number with a non-breaking space.
- 2026-12-11 · Every migration that creates a table must also run `ALTER TABLE <name> ENABLE ROW LEVEL SECURITY` (no policies), as `0001` does. Why: the shared database is Supabase, which serves `public` over its REST API; M6's `0012`/`0013` missed it and `0014` had to fix them. Check with `select relname from pg_class where relkind='r' and not relrowsecurity and relnamespace='public'::regnamespace`.
- 2026-12-11 · Worktree checkouts have no `.env` (it lives only in the main checkout and agents may not copy it), so API tests there cannot reach Supabase. Run API tests in a checkout where the person has put `.env`.
